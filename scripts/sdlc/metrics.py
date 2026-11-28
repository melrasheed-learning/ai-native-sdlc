"""SDLC scorecard: the playbook's leading and lagging indicators plus DORA metrics, computed from GitHub alone.

Upserts one issue titled "SDLC scorecard" and writes the same table to the job summary. Every number is
derived from issues, labels, pull requests, reviews and deployments, so it is reproducible and auditable.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
from datetime import datetime, timedelta, timezone

REPO = os.environ.get("GITHUB_REPOSITORY", "")
TITLE = "SDLC scorecard"
MARKER = "<!-- sdlc-scorecard -->"


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout


def graphql(query: str, **variables) -> dict:
    owner, name = REPO.split("/", 1)
    args = ["api", "graphql", "-f", f"query={query}", "-f", f"owner={owner}", "-f", f"name={name}"]
    for key, value in variables.items():
        args += ["-F" if isinstance(value, int) else "-f", f"{key}={value}"]
    return json.loads(gh(*args))["data"]["repository"]


def ts(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def hours(start: datetime | None, end: datetime | None) -> float | None:
    return (end - start).total_seconds() / 3600 if start and end and end >= start else None


def median(values: list[float | None]) -> str:
    clean = [v for v in values if v is not None]
    if not clean:
        return "n/a"
    value = statistics.median(clean)
    return f"{value * 60:.0f} min" if value < 1 else (f"{value:.1f} h" if value < 48 else f"{value / 24:.1f} d")


def pct(part: int, whole: int) -> str:
    return f"{part / whole:.0%} ({part}/{whole})" if whole else "n/a"


ISSUES = """
query($owner: String!, $name: String!, $since: DateTime!) {
  repository(owner: $owner, name: $name) {
    issues(first: 100, filterBy: {since: $since}, orderBy: {field: CREATED_AT, direction: DESC}) {
      nodes {
        number createdAt closedAt state stateReason
        labels(first: 20) { nodes { name } }
        timelineItems(first: 50, itemTypes: [LABELED_EVENT]) { nodes { ... on LabeledEvent { createdAt label { name } } } }
      }
    }
  }
}"""

PULLS = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    pullRequests(first: 100, orderBy: {field: CREATED_AT, direction: DESC}) {
      nodes {
        number createdAt mergedAt state author { login }
        labels(first: 20) { nodes { name } }
        reviews(first: 20) { nodes { submittedAt author { login } state } }
        commits(first: 1) { nodes { commit { checkSuites(first: 20) { nodes { conclusion app { slug } } } } } }
      }
    }
  }
}"""


def labelled_at(issue: dict, label: str) -> datetime | None:
    for event in issue["timelineItems"]["nodes"]:
        if event.get("label", {}).get("name") == label:
            return ts(event["createdAt"])
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--no-issue", action="store_true")
    args = parser.parse_args()
    since = datetime.now(timezone.utc) - timedelta(days=args.days)

    issues = graphql(ISSUES, since=since.strftime("%Y-%m-%dT%H:%M:%SZ"))["issues"]["nodes"]
    pulls = [p for p in graphql(PULLS)["pullRequests"]["nodes"] if ts(p["createdAt"]) >= since]
    deployments = json.loads(gh("api", f"repos/{REPO}/deployments?environment=production&per_page=100") or "[]")
    deployments = [d for d in deployments if ts(d["created_at"]) >= since]

    names = lambda node: {l["name"] for l in node["labels"]["nodes"]}  # noqa: E731
    intents = [i for i in issues if "intent" in names(i) and "incident" not in names(i)]
    accepted = [i for i in intents if labelled_at(i, "intent:accepted")]
    closed_not_planned = [i for i in intents if i["stateReason"] == "NOT_PLANNED"]
    design = [p for p in pulls if "sdlc:design" in names(p)]
    builds = [p for p in pulls if "sdlc:design" not in names(p) and (p["author"] or {}).get("login", "").lower()
              in ("copilot", "copilot-swe-agent")]
    incidents = [i for i in issues if "incident" in names(i)]

    def first_pass(pr: dict) -> bool | None:
        suites = [s for c in pr["commits"]["nodes"] for s in c["commit"]["checkSuites"]["nodes"]
                  if (s.get("app") or {}).get("slug") == "github-actions" and s.get("conclusion")]
        return all(s["conclusion"] == "SUCCESS" for s in suites) if suites else None

    first = [first_pass(p) for p in builds]
    weeks = max(args.days / 7, 1)
    rows = [
        ("Plan", "Time from intent to Gate 1 acceptance (median)", median([hours(ts(i["createdAt"]), labelled_at(i, "intent:accepted")) for i in accepted])),
        ("Plan", "Intent survival rate (accepted ÷ decided)", pct(len(accepted), len(accepted) + len(closed_not_planned))),
        ("Plan", "Intents by source", ", ".join(f"{s.removeprefix('src:')} {sum(s in names(i) for i in intents)}"
                                                 for s in sorted({n for i in intents for n in names(i) if n.startswith('src:')})) or "n/a"),
        ("Design", "Design PR time to Gate 2 merge (median)", median([hours(ts(p["createdAt"]), ts(p["mergedAt"])) for p in design])),
        ("Build", "Copilot build PRs merged", f"{sum(1 for p in builds if p['mergedAt'])} of {len(builds)}"),
        ("Test", "First-pass CI success on agent PRs", pct(sum(1 for f in first if f), sum(1 for f in first if f is not None))),
        ("Review", "Time to first review (median)", median([hours(ts(p["createdAt"]), min((ts(r["submittedAt"]) for r in p["reviews"]["nodes"] if r.get("submittedAt")), default=None)) for p in pulls])),
        ("Review", "Build PR open to merge, Gate 3 (median)", median([hours(ts(p["createdAt"]), ts(p["mergedAt"])) for p in builds])),
        ("Deploy", "Deployment frequency (production)", f"{len(deployments) / weeks:.1f} per week"),
        ("Maintain", "Incidents opened by the monitor", str(len(incidents))),
        ("Maintain", "Change failure rate (incidents ÷ releases)", pct(len(incidents), len(deployments))),
        ("Maintain", "Time to restore: incident open to close (median)", median([hours(ts(i["createdAt"]), ts(i["closedAt"])) for i in incidents if i["closedAt"]])),
    ]
    table = "\n".join([f"{MARKER}", f"## {TITLE}: last {args.days} days",
                       f"_Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by `scripts/sdlc/metrics.py`_", "",
                       "| Stage | Indicator | Value |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in rows] +
                      ["", "Baseline these before the pilot, then compare. Treat them as associations, not proof (see docs/faq.md)."])
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write(table + "\n")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(table)
    if not args.no_issue:
        found = json.loads(gh("issue", "list", "--repo", REPO, "--state", "open", "--search", f'"{TITLE}" in:title',
                              "--json", "number,title") or "[]")
        match = next((i for i in found if i["title"] == TITLE), None)
        if match:
            gh("issue", "edit", str(match["number"]), "--repo", REPO, "--body", table)
        else:
            gh("issue", "create", "--repo", REPO, "--title", TITLE, "--body", table)
    return 0


if __name__ == "__main__":
    sys.exit(main())
