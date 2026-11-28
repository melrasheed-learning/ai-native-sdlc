"""plan-conformance: does the change match the approved artifact chain?

* Design PRs (anything under docs/changes/<n>-<slug>/): intent.md, spec.md and plan.md must exist and carry
  every required section, so Gate 2 reviewers always see a complete chain.
* Code PRs: the changed files must be covered by '## Files that change' in the linked plan.md. A deviation is
  allowed only when plan.md is updated in the same PR (playbook: "update plan.md in the same commit").
  The plan is found from docs/changes folders touched by the PR, from plan paths in the PR body, or through
  the issues the PR closes (the build task created at Gate 2 names its plan).
* No plan found: a warning (fast lanes and maintenance PRs bypass design), or an error when the repository
  variable SDLC_REQUIRE_PLAN is 'true'.
"""

from __future__ import annotations

import argparse
import os
import re
import sys

from sdlc_common import (
    INTENT_SECTIONS,
    PLAN_SECTIONS,
    SPEC_SECTIONS,
    file_at,
    gh_graphql,
    git,
    merge_base,
    missing_sections,
    path_matches,
    planned_paths,
    write_summary,
)

_CHANGE_DIR = re.compile(r"^docs/changes/([^/]+)/")
_PLAN_REF = re.compile(r"docs/changes/([0-9]+-[A-Za-z0-9._-]+)/plan\.md")
_IGNORED_FOR_CODE = ("docs/",)

_LINKED_QUERY = """
query($owner: String!, $repo: String!, $number: Int!) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $number) {
      body
      closingIssuesReferences(first: 10) { nodes { number body } }
    }
  }
}"""


def change_dirs(paths: list[str]) -> list[str]:
    dirs: list[str] = []
    for path in paths:
        match = _CHANGE_DIR.match(path)
        if match and match.group(1) not in dirs:
            dirs.append(match.group(1))
    return dirs


def referenced_dirs(texts: list[str], issue_numbers: list[int], available: list[str]) -> list[str]:
    dirs: list[str] = []
    for text in texts:
        for match in _PLAN_REF.finditer(text or ""):
            if match.group(1) not in dirs:
                dirs.append(match.group(1))
    for number in issue_numbers:
        for candidate in available:
            if candidate.startswith(f"{number}-") and candidate not in dirs:
                dirs.append(candidate)
    return dirs


def evaluate_code(changed: list[str], plans: dict[str, str], plan_updated: bool) -> tuple[list[str], list[str], list[str]]:
    """Return (unplanned files, planned-but-untouched entries, errors)."""
    code = [p for p in changed if not p.startswith(_IGNORED_FOR_CODE)]
    planned: list[str] = []
    for text in plans.values():
        planned += [p for p in planned_paths(text) if p not in planned]
    unplanned = [p for p in code if not any(path_matches(p, pattern) for pattern in planned)]
    untouched = [pattern for pattern in planned if not any(path_matches(p, pattern) for p in changed)]
    errors = []
    if unplanned and not plan_updated:
        errors.append("Changed files are not listed in plan.md. Update plan.md in this PR to record the deviation "
                      "(or split the change).")
    return unplanned, untouched, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--pr", type=int, default=0)
    parser.add_argument("--require-plan", default=os.environ.get("SDLC_REQUIRE_PLAN", "false"))
    args = parser.parse_args(argv)

    base_rev = merge_base(args.base, args.head)
    changed = [p for p in git("diff", "--name-only", base_rev, args.head).splitlines() if p]
    errors: list[str] = []
    warnings: list[str] = []
    report = ["### plan-conformance", ""]

    # 1. Design artifacts touched by this PR must be complete.
    touched_dirs = change_dirs(changed)
    for folder in touched_dirs:
        for name, required in (("intent.md", INTENT_SECTIONS), ("spec.md", SPEC_SECTIONS), ("plan.md", PLAN_SECTIONS)):
            text = file_at(args.head, f"docs/changes/{folder}/{name}")
            if text is None:
                errors.append(f"`docs/changes/{folder}/{name}` is missing.")
            elif missing := missing_sections(text, required):
                errors.append(f"`docs/changes/{folder}/{name}` is missing sections: {', '.join(missing)}.")
        if not any(e.startswith(f"`docs/changes/{folder}/") for e in errors):
            report.append(f"- Artifact chain `docs/changes/{folder}/` is complete (intent, spec, plan).")

    # 2. Code changes must follow a plan.
    code_changed = [p for p in changed if not p.startswith(_IGNORED_FOR_CODE)]
    if code_changed:
        texts: list[str] = []
        issues: list[int] = []
        if args.pr and args.repo:
            owner, repo = args.repo.split("/", 1)
            try:
                pr = gh_graphql(_LINKED_QUERY, owner=owner, repo=repo, number=args.pr)["data"]["repository"]["pullRequest"]
                texts.append(pr.get("body") or "")
                for node in pr["closingIssuesReferences"]["nodes"]:
                    texts.append(node.get("body") or "")
                    issues.append(node["number"])
            except Exception as exc:  # noqa: BLE001 - lookups are best effort; the check still runs
                warnings.append(f"Could not read linked issues: {exc}")
        available = [d for d in git("ls-tree", "--name-only", f"{args.head}:docs/changes").splitlines()
                     if d != "README.md"] if file_at(args.head, "docs/changes/README.md") is not None else []
        dirs = touched_dirs or referenced_dirs(texts, issues, available)
        plans = {d: text for d in dirs if (text := file_at(args.head, f"docs/changes/{d}/plan.md"))}
        if not plans:
            message = ("No approved plan.md is linked to this change. It bypassed the design stage "
                       "(fast lane or maintenance). Link the plan in the PR body or the issue it closes.")
            (errors if args.require_plan.lower() == "true" else warnings).append(message)
        else:
            plan_updated = any(p.endswith("/plan.md") and p.startswith("docs/changes/") for p in changed)
            unplanned, untouched, plan_errors = evaluate_code(changed, plans, plan_updated)
            errors += plan_errors
            report.append(f"- Plan(s): {', '.join(f'`docs/changes/{d}/plan.md`' for d in plans)}")
            report.append(f"- Code files changed: {len(code_changed)}; not in plan: {len(unplanned)}")
            if unplanned:
                report += ["", "Not in `Files that change`:"] + [f"  - `{p}`" for p in unplanned]
                if plan_updated:
                    warnings.append("Deviation from the plan is recorded: plan.md was updated in this PR.")
            if untouched:
                warnings.append("Planned but not changed: " + ", ".join(f"`{p}`" for p in untouched))

    if not code_changed and not touched_dirs:
        report.append("- No code or design artifacts changed; nothing to check.")
    report += [""] + [f"- ⚠️ {w}" for w in warnings] + [f"- ❌ {e}" for e in errors]
    report.append("" if errors else "\nResult: **pass**")
    write_summary("\n".join(report))
    for message in errors:
        print(f"::error::{message}")
    for message in warnings:
        print(f"::warning::{message}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
