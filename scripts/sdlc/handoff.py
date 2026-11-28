"""Gate 2 -> Build handoff: when an approved plan.md lands on main, open one build task for it.

The task is a locked sub-issue of the intent, written by the workflow (not by an agent), that names the approved
plan and the definition of done. A tech lead then assigns it to Copilot with the `implementer` custom agent. The
assignment click is the human delegation decision. Deduplicated by a marker, so plan.md edits made during the
build (recorded deviations) never create a second task.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

REPO = os.environ.get("GITHUB_REPOSITORY", "")
FOLDER = re.compile(r"^docs/changes/((\d+)-[A-Za-z0-9._-]+)/plan\.md$")


def run(*args: str) -> str:
    return subprocess.run(list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout


def gh_json(*args: str) -> object:
    out = run("gh", *args)
    return json.loads(out) if out.strip() else None


def changed_plans(before: str, after: str) -> list[str]:
    if not before or set(before) == {"0"}:
        before = f"{after}~1"
    names = run("git", "diff", "--name-only", before, after).splitlines()
    return [m.group(1) for n in names if (m := FOLDER.match(n))]


def autonomy_note(level: int, risk: str) -> str:
    if level <= 1:
        return "Autonomy **L1 (draft)**: agents draft the artifacts; a developer implements this plan."
    if level == 2 and risk != "risk:low":
        return "Autonomy **L2 (delegate low risk)**: this change isn't `risk:low`, so a developer implements it."
    return "Assign this issue to **Copilot** and select the **implementer** custom agent."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", default="")
    parser.add_argument("--after", default="HEAD")
    parser.add_argument("--change", default="", help="docs/changes folder name to hand off explicitly")
    args = parser.parse_args(argv)
    level = int(os.environ.get("SDLC_AUTONOMY") or 4)

    folders = [args.change] if args.change else changed_plans(args.before, args.after)
    existing = gh_json("issue", "list", "--repo", REPO, "--label", "sdlc:build-task", "--state", "all",
                       "--limit", "200", "--json", "number,body") or []
    for folder in folders:
        if any(f"<!-- sdlc-change: {folder} -->" in (i.get("body") or "") for i in existing):
            print(f"{folder}: build task already exists; nothing to do")
            continue
        intent_number = int(folder.split("-", 1)[0])
        intent = gh_json("issue", "view", str(intent_number), "--repo", REPO, "--json", "title,labels,body,id") or {}
        title = re.sub(r"^\[(Intent|Incident)\]\s*", "", intent.get("title") or folder)
        risk = next((l["name"] for l in intent.get("labels", []) if l["name"].startswith("risk:")), "risk:medium")
        intent_md = run("git", "show", f"{args.after}:docs/changes/{folder}/intent.md")
        header = re.search(r"External ID:\s*([^·\n]+)", intent_md)
        externals = [e.strip("`*") for e in re.split(r"[,\s]+", header.group(1).strip()) if e] if header else []
        externals = [e for e in externals if e.lower() not in ("none", "n/a", "-", "")]
        externals += [e for e in re.findall(r"\bAB#\d+\b", intent_md) if e not in externals]
        design_prs = gh_json("api", f"repos/{REPO}/commits/{args.after}/pulls") or []
        design = f" (approved at Gate 2 in #{design_prs[0]['number']})" if design_prs else ""
        fixes = " ".join(f"`Fixes {e}`" for e in externals if e.startswith("AB#"))
        body = "\n".join([
            f"Implement the approved plan for intent #{intent_number}.",
            "",
            f"- **Plan:** `docs/changes/{folder}/plan.md`{design}",
            f"- **Spec:** `docs/changes/{folder}/spec.md`",
            f"- **Intent:** #{intent_number}",
            f"- **External reference:** {', '.join(externals) if externals else 'none'}",
            "",
            "## Definition of done",
            "- Change exactly the files under **Files that change**. If you must deviate, update `plan.md` in the same PR with a `Deviation:` note.",
            "- Write the tests named under **Proof** first; `dotnet build`, `dotnet test` and `dotnet format --verify-no-changes` are green, with the output pasted in the PR.",
            f"- The PR description includes `Plan: docs/changes/{folder}/plan.md`, `Intent: #{intent_number}` and `Fixes #<this issue>`"
            + (f", plus {fixes} so Azure Boards follows the change." if fixes else "."),
            "",
            "## How to start (tech lead)",
            autonomy_note(level, risk),
            "",
            f"<!-- sdlc-intent: #{intent_number} -->",
            f"<!-- sdlc-change: {folder} -->",
        ])
        url = run("gh", "issue", "create", "--repo", REPO, "--title", f"[Build] {title} (#{intent_number})",
                  "--body", body, "--label", "sdlc:build-task", "--label", risk).strip()
        number = url.rstrip("/").rsplit("/", 1)[-1]
        task_id = gh_json("api", f"repos/{REPO}/issues/{number}")["id"]
        try:
            run("gh", "api", "-X", "POST", f"repos/{REPO}/issues/{intent_number}/sub_issues", "-F", f"sub_issue_id={task_id}")
        except subprocess.CalledProcessError as exc:
            print(f"::warning::Could not link #{number} as a sub-issue of #{intent_number}: {exc.stderr}")
        # Locked: only collaborators can add comments the build agent will read (limits prompt injection).
        run("gh", "api", "-X", "PUT", f"repos/{REPO}/issues/{number}/lock", "-f", "lock_reason=resolved")
        run("gh", "issue", "comment", str(intent_number), "--repo", REPO, "--body",
            f"Gate 2 passed{design}. Build task {url} is ready. {autonomy_note(level, risk)}")
        print(f"{folder}: created build task {url}")
    return 0


if __name__ == "__main__":
    if not REPO:
        print("GITHUB_REPOSITORY is not set", file=sys.stderr)
        sys.exit(2)
    sys.exit(main())
