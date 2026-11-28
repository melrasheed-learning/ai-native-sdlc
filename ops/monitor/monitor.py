"""Production control-band monitor (playbook Stage 6, "Closing the loop").

Deterministic: queries Application Insights (Log Analytics) through the monitor identity's OIDC login, evaluates
ops/bands.yaml with detector.py, and acts by tier:
  tier 1 (1σ)  log to the job summary
  tier 2 (2σ)  open or update an incident issue; at autonomy L4 dispatch the read-only diagnosis agent
  tier 3 (3σ)  same, labelled as an intent; at L4 also dispatch the pre-approved rollback when a production
               release inside the deploy window broke requests that an earlier release served cleanly
One open incident per fingerprint (metric, tier, release): repeats become comments, rate-limited by a cooldown.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from detector import Bin, Verdict, evaluate, fingerprint

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_WINDOW = "30m"
ROLLBACK_MIN_REQUESTS = 5


# ---------------------------------------------------------------- data access
def run(args: list[str]) -> str:
    executable = shutil.which(args[0]) or args[0]  # resolves az.cmd on Windows
    result = subprocess.run([executable, *args[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:3])} failed: {result.stderr.strip()[:500]}")
    return result.stdout


def kql(workspace: str, query: str) -> list[dict]:
    """Run a query through the Log Analytics REST API (works with any az login, no CLI extension needed)."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
        json.dump({"query": query}, handle)
        body_file = handle.name
    try:
        out = run(["az", "rest", "--method", "post", "--only-show-errors",
                   "--uri", f"https://api.loganalytics.io/v1/workspaces/{workspace}/query",
                   "--resource", "https://api.loganalytics.io", "--headers", "Content-Type=application/json",
                   "--body", f"@{body_file}"])
    finally:
        os.unlink(body_file)
    table = json.loads(out)["tables"][0]
    names = [c["name"] for c in table["columns"]]
    return [dict(zip(names, row)) for row in table["rows"]]


def gh(*args: str) -> str:
    return run(["gh", *args])


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


# ---------------------------------------------------------------- evidence
def evidence(workspace: str, role: str) -> dict:
    scope = f'| where TimeGenerated > ago({EVIDENCE_WINDOW}) | where AppRoleName == "{role}"'
    queries = {
        "versions": f"AppRequests {scope} | where Name !has '/healthz' "
                    "| summarize requests = count(), failed = countif(toint(ResultCode) >= 500) by AppVersion "
                    "| order by failed desc",
        "operations": f"AppRequests {scope} | where toint(ResultCode) >= 500 "
                      "| summarize failures = count(), sample_urls = make_set(Url, 6) by Name, ResultCode "
                      "| top 5 by failures",
        "exceptions": f"AppExceptions {scope} "
                      "| summarize occurrences = count(), message = any(OuterMessage), problem = any(ProblemId), "
                      "frames = any(tostring(Details[0].parsedStack)) by ExceptionType | top 3 by occurrences",
    }
    found: dict = {}
    for key, query in queries.items():
        try:
            found[key] = kql(workspace, query)
        except (RuntimeError, KeyError, IndexError) as exc:
            found[key] = []
            found.setdefault("errors", []).append(f"{key}: {exc}")
    return found


def frames(raw: str | None, limit: int = 6) -> list[str]:
    try:
        stack = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    out = []
    for frame in stack[:limit]:
        where = f" ({frame.get('fileName', '').split('/')[-1]}:{frame.get('line')})" if frame.get("fileName") else ""
        out.append(f"{frame.get('method', '?')}{where}")
    return out


def latest_release(repo: str, window_minutes: int) -> dict | None:
    try:
        deployments = json.loads(gh("api", f"repos/{repo}/deployments?environment=production&per_page=1"))
    except RuntimeError:
        return None
    if not deployments:
        return None
    created = parse_time(deployments[0]["created_at"])
    age = datetime.now(timezone.utc) - created
    return {"sha": deployments[0]["sha"], "created_at": deployments[0]["created_at"],
            "within_window": age <= timedelta(minutes=window_minutes), "age_minutes": int(age.total_seconds() // 60)}


def rollback_decision(rows: list[dict], version: str, operation: str, limit: float,
                      min_requests: int = ROLLBACK_MIN_REQUESTS) -> tuple[bool, str]:
    """Pure part of the rollback rule. `rows` hold, per AppVersion, how the exact request paths that fail now
    were served in the last 24 hours. Comparing the same requests, not the whole route, keeps a different
    traffic mix (for example, a partner sending inputs nobody sent before) from looking like a regression."""
    earlier = [(r.get("AppVersion") or "", int(r["requests"]), int(r["failed"])) for r in rows]
    earlier = [(other, n, failed) for other, n, failed in earlier if other and other != version and n > 0]
    for other, n, failed in earlier:
        if n >= min_requests and failed / n <= limit:
            return True, (f"`{other.rsplit('--', 1)[-1]}` served the same failing `{operation}` requests cleanly "
                          f"({n} requests): the latest release introduced the failure")
    if any(failed / n > limit for _, n, failed in earlier):
        return False, (f"earlier releases failed the same `{operation}` requests too, so the defect predates the "
                       "latest release and a rollback would not help: fix forward through the loop")
    return False, (f"no earlier release served the failing `{operation}` requests, so nothing shows the latest "
                   "release caused the failure and a rollback might not help: fix forward through the loop")


def rollback_route(workspace: str, role: str, ev: dict, version: str, release: dict | None,
                   limit: float) -> tuple[bool, str]:
    """Deterministic rule: roll back only when a release in the window broke requests that an earlier
    release served cleanly. If the defect predates the release, rolling back cannot help: fix forward."""
    if not release or not release["within_window"]:
        return False, "no production release inside the rollback window: fix forward through the loop"
    operations = [row["Name"] for row in ev.get("operations") or []]
    if not operations or not version:
        return False, "no failing operation identified: fix forward through the loop"
    operation = operations[0].replace('"', "")
    failing = (f'AppRequests | where TimeGenerated > ago({EVIDENCE_WINDOW}) | where AppRoleName == "{role}" '
               f'| where AppVersion == "{version}" and Name == "{operation}" and toint(ResultCode) >= 500 '
               '| extend path = tostring(parse_url(Url).Path) | distinct path')
    rows = kql(workspace, f'let failing = {failing}; AppRequests | where TimeGenerated > ago(24h) '
                          f'| where AppRoleName == "{role}" and Name == "{operation}" '
                          '| where tostring(parse_url(Url).Path) in (failing) | summarize requests = count(), '
                          'failed = countif(toint(ResultCode) >= 500) by AppVersion')
    return rollback_decision(rows, version, operation, limit)


# ---------------------------------------------------------------- rendering
def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def render_issue(metric: dict, verdict: Verdict, fp: str, version: str, ev: dict, release: dict | None,
                 service: str, bins: list[Bin], route: tuple[bool, str]) -> tuple[str, str]:
    tier_name = {2: "2σ, diagnose", 3: "3σ, propose"}[verdict.tier]
    title = f"[Incident] {service}: {metric['id']} at {pct(verdict.value)} breached its control band ({tier_name})"
    band = verdict.band
    lines = [
        f"# Intent: {service} {metric['id']} breached its control band ({tier_name})",
        f"Author: monitor (deterministic) · Source: monitor · External ID: `{fp}` · Status: draft",
        "<!-- sdlc-source: monitor -->",
        f"<!-- sdlc-fingerprint: {fp} -->",
        "",
        "## Problem",
        f"{metric['description']} reached **{pct(verdict.value)}** (rule {verdict.rule}). "
        f"The band is mean {pct(band.mean)}, σ {pct(band.sigma)}, 3σ limit {pct(band.upper(3))}"
        f"{' (cold-start baseline: SLO default)' if band.cold_start else f' (baseline: {band.samples} bins)'}. "
        f"Customers are getting server errors from the claim status page.",
        "",
        "## Evidence",
        "<!-- monitor-evidence:start -->",
        f"- Release serving the failures: `{version or 'unknown'}`",
    ]
    if release:
        lines.append(f"- Latest production release: `{release['sha'][:12]}`, {release['age_minutes']} min ago "
                     f"({'inside' if release['within_window'] else 'outside'} the rollback window)")
    lines.append(f"- Rollback route: **{'eligible' if route[0] else 'not eligible'}**, because {route[1]}")
    lines += ["", "| Bin (UTC) | Requests | 5xx | Rate |", "|---|---|---|---|"]
    lines += [f"| {b.start:%H:%M} | {b.total} | {b.failed} | {pct(b.rate)} |" for b in bins[-6:]]
    if ev.get("operations"):
        lines += ["", "| Failing operation | Code | Failures | Sample URLs |", "|---|---|---|---|"]
        for row in ev["operations"]:
            urls = row.get("sample_urls")
            urls = json.loads(urls) if isinstance(urls, str) else (urls or [])
            sample = ", ".join(f"`{u.split('/api/', 1)[-1]}`" for u in urls[:6])
            lines.append(f"| `{row['Name']}` | {row['ResultCode']} | {row['failures']} | {sample} |")
    if ev.get("exceptions"):
        lines += ["", "Exceptions:"]
        for row in ev["exceptions"]:
            lines.append(f"- **{row['ExceptionType']}** ×{row['occurrences']}: {row.get('message') or ''}")
            lines.append(f"  - problem id: `{row.get('problem') or 'n/a'}`")
            for frame in frames(row.get("frames")):
                lines.append(f"  - at `{frame}`")
    if ev.get("versions"):
        lines += ["", "| AppVersion | Requests | 5xx |", "|---|---|---|"]
        lines += [f"| `{(r.get('AppVersion') or '').rsplit('--', 1)[-1]}` | {r['requests']} | {r['failed']} |" for r in ev["versions"]]
    lines += [
        "<!-- monitor-evidence:end -->",
        "",
        "## Diagnosis",
        "_Pending: the read-only incident-analyst agent writes this at autonomy level 4; otherwise on-call does._",
        "",
        "## Proposed outcome",
        "Customers can check every claim's status without server errors.",
        "",
        "## Affected users and systems",
        f"Customers using the claim status page; `{service}` on Azure Container Apps.",
        "",
        "## Constraints",
        "Fix through the normal loop (Gates 1-4). Rollback is the pre-approved runbook only.",
        "",
        "## Open questions",
        "- Which customers or partners send the failing requests?",
    ]
    return title, "\n".join(lines)


def summary(markdown: str) -> None:
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(markdown + "\n")
    print(markdown)


# ---------------------------------------------------------------- actions
def find_incident(repo: str, fp: str) -> dict | None:
    issues = json.loads(gh("issue", "list", "--repo", repo, "--label", "incident", "--state", "open",
                           "--limit", "50", "--json", "number,body,updatedAt,url"))
    return next((i for i in issues if f"sdlc-fingerprint: {fp}" in (i.get("body") or "")), None)


def act(args, cfg: dict, metric: dict, verdict: Verdict, bins: list[Bin]) -> list[str]:
    actions: list[str] = []
    if verdict.tier < 2:
        return actions
    ev = evidence(args.workspace, args.role)
    versions = ev.get("versions") or []
    version = next((r.get("AppVersion") for r in versions if r.get("failed")), "") or (
        versions[0].get("AppVersion") if versions else "")
    fp = fingerprint(metric["id"], verdict.tier, version or "")
    release = latest_release(args.repo, int(cfg.get("deploy_window_minutes", 60)))
    route = rollback_route(args.workspace, args.role, ev, version, release, verdict.band.upper(3)) \
        if verdict.tier == 3 else (False, "rollback is only considered at 3σ")
    existing = find_incident(args.repo, fp)
    if existing:
        updated = parse_time(existing["updatedAt"])
        if datetime.now(timezone.utc) - updated < timedelta(minutes=int(cfg.get("cooldown_minutes", 60))):
            return [f"Incident #{existing['number']} already open for `{fp}`; within cooldown, no update."]
        gh("issue", "comment", str(existing["number"]), "--repo", args.repo, "--body",
           f"Still breaching: {pct(verdict.value)} ({verdict.rule}) at {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.")
        return [f"Commented on incident #{existing['number']} (still breaching)."]
    title, body = render_issue(metric, verdict, fp, version, ev, release, cfg["service"], bins, route)
    labels = ["incident", "src:monitor", "tier:diagnose" if verdict.tier == 2 else "tier:propose"]
    if verdict.tier == 3:
        labels.append("intent")
    url = gh("issue", "create", "--repo", args.repo, "--title", title, "--body", body,
             *sum((["--label", label] for label in labels), [])).strip()
    number = url.rstrip("/").rsplit("/", 1)[-1]
    actions.append(f"Opened incident {url}")
    if args.autonomy >= 4:
        gh("workflow", "run", "diagnose.lock.yml", "--repo", args.repo, "-f", f"issue_number={number}",
           "-f", f"tier={verdict.tier}")
        actions.append("Dispatched the read-only diagnosis agent (diagnose.lock.yml).")
        if verdict.tier == 3 and route[0] and release:
            gh("workflow", "run", "rollback.yml", "--repo", args.repo, "-f",
               f"reason=Control band {metric['id']} breached 3σ ({pct(verdict.value)}) after release {release['sha'][:7]}",
               "-f", f"incident={number}")
            actions.append("Dispatched the pre-approved rollback runbook (rollback.yml).")
        elif verdict.tier == 3:
            actions.append(f"Rollback not dispatched: {route[1]}.")
    else:
        gh("issue", "comment", number, "--repo", args.repo, "--body",
           f"Autonomy level {args.autonomy}: diagnosis and rollback are manual at this level. On-call triages this "
           "incident; run `diagnose` or `rollback` from the Actions tab if needed.")
        actions.append(f"Autonomy L{args.autonomy}: no agent dispatched.")
    return actions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bands", default=str(ROOT / "ops" / "bands.yaml"))
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--role", default=os.environ.get("MONITOR_ROLE", ""),
                        help="telemetry cloud role (AppRoleName); defaults to the service name in bands.yaml")
    parser.add_argument("--autonomy", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true", help="evaluate and report only; never open issues")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    cfg = yaml.safe_load(Path(args.bands).read_text(encoding="utf-8"))
    args.role = args.role or cfg["service"]
    now = datetime.now(timezone.utc)
    report = [f"### Control-band monitor: `{cfg['service']}` (role `{args.role}`) at {now:%Y-%m-%d %H:%M} UTC", ""]
    worst = 0
    for metric in cfg["metrics"]:
        query = (ROOT / metric["kql"]).read_text(encoding="utf-8")
        query = (query.replace("{role}", args.role).replace("{baseline_hours}", str(cfg["baseline_hours"]))
                 .replace("{bin_minutes}", str(cfg["bin_minutes"])))
        rows = kql(args.workspace, query)
        bins = [Bin(parse_time(r["TimeGenerated"]), int(r["total"]), int(r["failed"])) for r in rows]
        verdict = evaluate(bins, now, timedelta(minutes=cfg["bin_minutes"]), cfg["evaluate_last_bins"],
                           metric["min_volume"], metric["min_sigma"], metric.get("cold_start_mean", 0.0))
        worst = max(worst, verdict.tier)
        band = verdict.band
        report += [
            f"**{metric['id']}**: tier {verdict.tier} ({verdict.action}), {verdict.rule}",
            f"- latest {pct(verdict.value)} · mean {pct(band.mean)} · σ {pct(band.sigma)} · "
            f"3σ {pct(band.upper(3))} · baseline {'cold start' if band.cold_start else f'{band.samples} bins'} · "
            f"evaluated points {len(verdict.points)}",
        ]
        if not args.dry_run:
            report += [f"- {a}" for a in act(args, cfg, metric, verdict, bins)]
    summary("\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
