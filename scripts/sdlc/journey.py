"""Journey card and evidence pack: the audit trail of the AI-native SDLC loop, rebuilt from GitHub itself.

Every intent issue carries one "journey card" comment (upserted) that links the whole chain:
intent -> Gate 1 -> design PR (intent/spec/plan, Gate 2) -> build task -> build PR (checks, reviews, Gate 3)
-> production release (Gate 4 approver, revision) -> incidents. Releases also produce an evidence pack that maps
the chain to common change-management control objectives. Issue comments are the durable store (no database).

Commands:
  card --issue N | --pr N | --event          upsert the card(s) for the intents behind an issue, PR or event
  release --sha S --previous-version V ...   record a production release on the shipped intents, close them,
                                             and write the evidence pack to --out
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

REPO = os.environ.get("GITHUB_REPOSITORY", "")
SERVER = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
CARD_MARKER = "<!-- sdlc-journey-card -->"
RELEASE_MARKER = re.compile(r"<!--\s*sdlc-release:\s*(\{.*?\})\s*-->", re.S)
INTENT_MARKER = re.compile(r"<!--\s*sdlc-intent:\s*#(\d+)\s*-->")
INTENT_REF = re.compile(r"(?im)^\s*[-*]?\s*Intent:\s*#(\d+)")
CHANGE_DIR = re.compile(r"docs/changes/(\d+)-[A-Za-z0-9._-]+/")
ISSUE_LINK = re.compile(r"(?i)(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)\s+#(\d+)")

ISSUE_QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    issue(number: $number) {
      number title url state stateReason createdAt closedAt body
      author { login }
      labels(first: 30) { nodes { name } }
      timelineItems(first: 100, itemTypes: [LABELED_EVENT, CROSS_REFERENCED_EVENT, ASSIGNED_EVENT]) {
        nodes {
          __typename
          ... on LabeledEvent { createdAt actor { login } label { name } }
          ... on AssignedEvent { createdAt actor { login } assignee { __typename ... on Bot { login } ... on User { login } } }
          ... on CrossReferencedEvent { createdAt source { __typename ... on PullRequest { number } ... on Issue { number } } }
        }
      }
      comments(last: 50) { nodes { body author { login } createdAt } }
    }
  }
}"""

PR_QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      number title url state isDraft createdAt mergedAt body
      author { login }
      mergedBy { login }
      mergeCommit { oid }
      labels(first: 20) { nodes { name } }
      files(first: 100) { nodes { path } }
      reviews(first: 50) { nodes { state submittedAt author { login } } }
      closingIssuesReferences(first: 10) { nodes { number body labels(first: 10) { nodes { name } } } }
      commits(last: 1) { nodes { commit { oid statusCheckRollup { state contexts(first: 60) { nodes {
        __typename ... on CheckRun { name conclusion } ... on StatusContext { context state } } } } } } }
    }
  }
}"""


# ---------------------------------------------------------------- GitHub access
def gh(*args: str, stdin: str | None = None) -> str:
    result = subprocess.run(["gh", *args], input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {result.stderr.strip()}")
    return result.stdout


def graphql(query: str, **variables) -> dict:
    owner, name = REPO.split("/", 1)
    args = ["api", "graphql", "-f", f"query={query}", "-f", f"owner={owner}", "-f", f"name={name}"]
    for key, value in variables.items():
        args += ["-F" if isinstance(value, int) else "-f", f"{key}={value}"]
    return json.loads(gh(*args))["data"]["repository"]


def rest(path: str) -> object:
    return json.loads(gh("api", path) or "null")


def issue(number: int) -> dict | None:
    try:
        return graphql(ISSUE_QUERY, number=number)["issue"]
    except (RuntimeError, KeyError, TypeError):
        return None


def pull(number: int) -> dict | None:
    try:
        return graphql(PR_QUERY, number=number)["pullRequest"]
    except (RuntimeError, KeyError, TypeError):
        return None


def labels(node: dict) -> set[str]:
    return {label["name"] for label in (node.get("labels") or {}).get("nodes", [])}


def login(node: dict | None) -> str:
    return (node or {}).get("login") or "ghost"


def day(stamp: str | None) -> str:
    return stamp[:16].replace("T", " ") + " UTC" if stamp else "n/a"


# ---------------------------------------------------------------- resolving intents
def intents_for_issue(number: int, depth: int = 0) -> set[int]:
    node = issue(number)
    if not node:
        return set()
    if "intent" in labels(node):
        return {number}
    found = {int(n) for n in INTENT_MARKER.findall(node.get("body") or "")}
    found |= {int(n) for n in INTENT_REF.findall(node.get("body") or "")}
    return {n for n in found if depth > 0 or n != number}


def intents_for_pr(number: int) -> set[int]:
    pr = pull(number)
    if not pr:
        return set()
    found = {int(m) for f in pr["files"]["nodes"] for m in CHANGE_DIR.findall(f["path"] + "/")}
    found |= {int(n) for n in INTENT_MARKER.findall(pr.get("body") or "")}
    found |= {int(n) for n in INTENT_REF.findall(pr.get("body") or "")}
    for linked in pr["closingIssuesReferences"]["nodes"]:
        found |= intents_for_issue(linked["number"], depth=1)
    return found


def intents_for_sha(sha: str) -> set[int]:
    found: set[int] = set()
    try:
        for pr in rest(f"repos/{REPO}/commits/{sha}/pulls") or []:
            found |= intents_for_pr(pr["number"])
    except RuntimeError:
        pass
    return found


def shipped_shas(sha: str, previous: str) -> list[str]:
    if previous and re.fullmatch(r"[0-9a-f]{7,40}", previous) and previous != sha:
        try:
            compare = rest(f"repos/{REPO}/compare/{previous}...{sha}")
            shas = [c["sha"] for c in compare.get("commits", [])][-50:]
            if shas:
                return shas
        except RuntimeError:
            pass
    return [sha]


# ---------------------------------------------------------------- collecting facts
def checks_state(pr: dict) -> str:
    commit = pr["commits"]["nodes"][0]["commit"] if pr["commits"]["nodes"] else {}
    rollup = commit.get("statusCheckRollup") or {}
    return (rollup.get("state") or "none").lower()


def approvals(pr: dict) -> list[tuple[str, str]]:
    latest: dict[str, tuple[str, str]] = {}
    for review in pr["reviews"]["nodes"]:
        latest[login(review["author"])] = (review["state"], review["submittedAt"])
    return [(who, when) for who, (state, when) in latest.items() if state == "APPROVED"]


def collect(intent_number: int) -> dict | None:
    node = issue(intent_number)
    if not node:
        return None
    facts: dict = {"issue": node, "accepted": None, "design": [], "tasks": [], "builds": [], "releases": [],
                   "incidents": []}
    for event in node["timelineItems"]["nodes"]:
        if event["__typename"] == "LabeledEvent" and event["label"]["name"] == "intent:accepted":
            facts["accepted"] = (login(event["actor"]), event["createdAt"])
    referenced = {e["source"]["number"]: e["source"]["__typename"] for e in node["timelineItems"]["nodes"]
                  if e["__typename"] == "CrossReferencedEvent" and e.get("source")}
    for comment in node["comments"]["nodes"]:
        for raw in RELEASE_MARKER.findall(comment.get("body") or ""):
            try:
                facts["releases"].append(json.loads(raw))
            except json.JSONDecodeError:
                pass
    for number, kind in sorted(referenced.items()):
        if kind == "PullRequest":
            pr = pull(number)
            if not pr:
                continue
            if "sdlc:design" in labels(pr) or any(CHANGE_DIR.match(f["path"]) for f in pr["files"]["nodes"]):
                facts["design"].append(pr)
            else:
                facts["builds"].append(pr)
        else:
            other = issue(number)
            if not other:
                continue
            other_labels = labels(other)
            if "sdlc:build-task" in other_labels:
                facts["tasks"].append(other)
            elif "incident" in other_labels:
                facts["incidents"].append(other)
    # Build PRs usually reference the build task, not the intent: follow the task's cross-references.
    seen = {pr["number"] for pr in facts["builds"]}
    for task in facts["tasks"]:
        for event in task["timelineItems"]["nodes"]:
            source = event.get("source") or {}
            if event["__typename"] == "CrossReferencedEvent" and source.get("__typename") == "PullRequest":
                if source["number"] not in seen and (pr := pull(source["number"])):
                    facts["builds"].append(pr)
                    seen.add(pr["number"])
    return facts


# ---------------------------------------------------------------- rendering
def ok(flag: bool | None) -> str:
    return "✅" if flag else ("⏳" if flag is None else "❌")


def pr_row(pr: dict) -> str:
    approved = ", ".join(f"@{who}" for who, _ in approvals(pr)) or "none yet"
    state = "merged" if pr.get("mergedAt") else ("draft" if pr.get("isDraft") else pr["state"].lower())
    return f"[#{pr['number']}]({pr['url']}) {state}, checks: {checks_state(pr)}, approved by {approved}"


def render_card(facts: dict) -> str:
    node = facts["issue"]
    node_labels = labels(node)
    source = next((name for name in sorted(node_labels) if name.startswith("src:")), "src:unknown")
    rows = [("① Intent captured", True, f"{source}", f"@{login(node['author'])} · {day(node['createdAt'])}")]
    accepted = facts["accepted"]
    rows.append(("Gate 1: intent accepted", bool(accepted) or None, "label `intent:accepted`",
                 f"@{accepted[0]} · {day(accepted[1])}" if accepted else "waiting for a product owner"))
    for pr in facts["design"] or [None]:
        rows.append(("② Design PR (intent, spec, plan) · Gate 2", (bool(pr["mergedAt"]) or None) if pr else None,
                     pr_row(pr) if pr else "not opened yet", day(pr["mergedAt"]) if pr else ""))
    for task in facts["tasks"] or [None]:
        assignees = [e["assignee"].get("login") for e in (task or {}).get("timelineItems", {}).get("nodes", [])
                     if e["__typename"] == "AssignedEvent" and e.get("assignee")]
        rows.append(("③ Build task", (True if assignees else None) if task else None,
                     f"[#{task['number']}]({task['url']})" if task else "created when the design PR merges",
                     f"assigned to {', '.join(assignees)}" if assignees else ("waiting for assignment" if task else "")))
    for pr in facts["builds"] or [None]:
        rows.append(("③④ Build PR · Gate 3 (code owner)", (bool(pr["mergedAt"]) or None) if pr else None,
                     pr_row(pr) if pr else "not opened yet",
                     f"author @{login(pr['author'])} · merged by @{login(pr.get('mergedBy'))}" if pr and pr["mergedAt"] else ""))
    for release in facts["releases"] or [None]:
        rows.append(("⑤ Production release · Gate 4", True if release else None,
                     f"[run]({release['run_url']}) · revision `{release.get('revision', '?')}` · `{release['sha'][:7]}`"
                     if release else "not released yet",
                     f"approved by {release.get('approvers') or 'n/a'} · {day(release.get('at'))}" if release else ""))
    if facts["releases"]:
        rows.append(("⑥ Live and monitored", True, "control bands in `ops/bands.yaml`",
                     ", ".join(f"[#{i['number']}]({i['url']}) {i['title']}" for i in facts["incidents"]) or "no incidents"))
    lines = [CARD_MARKER, f"### Journey of intent #{node['number']}", "",
             "| Stage | | Evidence | Who / when |", "|---|---|---|---|"]
    lines += [f"| {stage} | {ok(state)} | {evidence} | {who} |" for stage, state, evidence, who in rows]
    lines += ["", f"<sub>Rebuilt from GitHub events by `scripts/sdlc/journey.py` · {day(now())}</sub>"]
    return "\n".join(lines)


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def upsert_card(intent_number: int) -> None:
    facts = collect(intent_number)
    if not facts:
        return
    body = render_card(facts)
    for comment in rest(f"repos/{REPO}/issues/{intent_number}/comments?per_page=100") or []:
        if CARD_MARKER in (comment.get("body") or ""):
            gh("api", "-X", "PATCH", f"repos/{REPO}/issues/comments/{comment['id']}", "-f", f"body={body}")
            print(f"Updated journey card on #{intent_number}")
            return
    gh("api", "-X", "POST", f"repos/{REPO}/issues/{intent_number}/comments", "-f", f"body={body}")
    print(f"Created journey card on #{intent_number}")


# ---------------------------------------------------------------- evidence pack
CONTROLS = [
    ("Change is requested and authorised before work starts", "Intent issue; Gate 1 label by a product owner",
     "ISO/IEC 27001:2022 A.8.32; DORA RTS on ICT risk management Art. 17; NCA ECC 1-6"),
    ("Requirements and design reviewed before build", "Design PR (intent.md, spec.md, plan.md) approved by code owners",
     "ISO/IEC 27001:2022 A.8.25, A.8.27"),
    ("Independent code review (reviewer is not the author)", "Build PR approvals; the requester cannot approve a Copilot PR",
     "PCI DSS v4.0.1 6.2.3.1; DORA RTS Art. 17(1)(b)"),
    ("Automated testing and security testing", "Required checks: build-test, test-integrity, plan-conformance, CodeQL, dependency review",
     "DORA RTS Art. 16(3); PCI DSS v4.0.1 6.2.4"),
    ("Authorised release by an independent approver", "Production environment approval (prevent self-review)",
     "PCI DSS v4.0.1 6.5.1; DORA RTS Art. 17"),
    ("Ability to back out", "Previous revision retained and labelled; rehearsed rollback workflow",
     "ISO/IEC 27001:2022 A.8.32; PCI DSS v4.0.1 6.5.1"),
]


def evidence_pack(release: dict, all_facts: list[dict]) -> str:
    lines = [f"# Evidence pack: release `{release['sha'][:7]}`", "",
             f"- Repository: `{REPO}`", f"- Released: {day(release['at'])} to `production`",
             f"- Workflow run: {release['run_url']}", f"- Revision: `{release.get('revision', 'n/a')}`",
             f"- Production approval (Gate 4): {release.get('approvers') or 'n/a'}", ""]
    if not all_facts:
        lines += ["No intents were linked to this release (maintenance or fast-lane change).", ""]
    for facts in all_facts:
        node = facts["issue"]
        lines += [f"## Intent #{node['number']}: {node['title']}", "", render_card(facts).replace(CARD_MARKER, ""), ""]
    lines += ["## Control mapping (indicative)", "",
              "| Control objective | Evidence in this pack | Common references |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {c} |" for a, b, c in CONTROLS]
    lines += ["", "_Indicative mapping only: your compliance function decides which evidence satisfies each control._"]
    return "\n".join(lines)


def run_approvers(run_id: str) -> str:
    try:
        reviews = rest(f"repos/{REPO}/actions/runs/{run_id}/approvals") or []
    except RuntimeError:
        return ""
    return ", ".join(sorted({f"@{r['user']['login']}" for r in reviews if r.get("state") == "approved"}))


def cmd_release(args: argparse.Namespace) -> int:
    release = {"sha": args.sha, "revision": args.revision, "run_url": args.run_url, "at": now(),
               "approvers": run_approvers(args.run_id) if args.run_id else ""}
    intents: set[int] = set()
    for sha in shipped_shas(args.sha, args.previous_version):
        intents |= intents_for_sha(sha)
    print(f"Release {args.sha[:7]} ships intents: {sorted(intents) or 'none'}")
    for number in sorted(intents):
        record = json.dumps(release, separators=(",", ":"))
        gh("api", "-X", "POST", f"repos/{REPO}/issues/{number}/comments", "-f",
           f"body=🚀 Shipped to production in `{args.sha[:7]}` ({args.run_url}).\n\n<!-- sdlc-release: {record} -->")
        gh("api", "-X", "POST", f"repos/{REPO}/issues/{number}/labels", "-f", "labels[]=sdlc:live")
        upsert_card(number)
        gh("api", "-X", "PATCH", f"repos/{REPO}/issues/{number}", "-f", "state=closed", "-f", "state_reason=completed")
    facts = [f for n in sorted(intents) if (f := collect(n))]
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write(evidence_pack(release, facts))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(evidence_pack(release, facts) + "\n")
    return 0


def cmd_card(args: argparse.Namespace) -> int:
    intents: set[int] = set()
    if args.issue:
        intents |= intents_for_issue(args.issue)
    if args.pr:
        intents |= intents_for_pr(args.pr)
    if args.event:
        event = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
        if "pull_request" in event:
            intents |= intents_for_pr(event["pull_request"]["number"])
        elif "issue" in event:
            intents |= intents_for_issue(event["issue"]["number"])
        elif event.get("inputs", {}).get("issue"):
            intents |= intents_for_issue(int(event["inputs"]["issue"]))
    for number in sorted(intents):
        upsert_card(number)
    if not intents:
        print("No intent linked to this event.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    card = sub.add_parser("card")
    card.add_argument("--issue", type=int)
    card.add_argument("--pr", type=int)
    card.add_argument("--event", action="store_true")
    release = sub.add_parser("release")
    release.add_argument("--sha", required=True)
    release.add_argument("--previous-version", default="")
    release.add_argument("--revision", default="")
    release.add_argument("--run-id", default="")
    release.add_argument("--run-url", default="")
    release.add_argument("--out", default="out/evidence-pack.md")
    args = parser.parse_args(argv)
    if not REPO:
        print("GITHUB_REPOSITORY is not set", file=sys.stderr)
        return 2
    return cmd_release(args) if args.command == "release" else cmd_card(args)


if __name__ == "__main__":
    sys.exit(main())
