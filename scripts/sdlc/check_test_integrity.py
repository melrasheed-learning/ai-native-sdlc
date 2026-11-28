"""test-integrity: an agent fixing code must not be able to weaken the checks on that code.

Fails a pull request that deletes test files, reduces the number of tests, or adds skips, unless a code
owner applied the `tests:change-approved` label (the label event is recorded in the PR timeline).
Playbook Stage 4: "the loop itself needs protecting". Server-side, so it cannot be switched off by an agent.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass

from sdlc_common import file_at, git, merge_base, write_summary

APPROVAL_LABEL = "tests:change-approved"

_TEST_PATH = re.compile(r"(^|/)tests?/|Tests?\.cs$|(^|/)test_[^/]*\.py$|_test\.py$")
_CS_TEST = re.compile(r"\[\s*(?:Fact|Theory)\b")
_CS_SKIP = re.compile(r"\[\s*(?:Fact|Theory)\s*\([^\]]*\bSkip\s*=")
_PY_TEST = re.compile(r"^\s*(?:async\s+)?def\s+test_\w+", re.M)
_PY_SKIP = re.compile(r"@pytest\.mark\.(?:skip|xfail)\b|pytest\.skip\(")
_ASSERT = re.compile(r"\bAssert\.\w+|^\s*assert\b", re.M)


@dataclass(frozen=True)
class Finding:
    severity: str  # "error" | "warning"
    path: str
    message: str


def is_test_file(path: str) -> bool:
    return path.endswith((".cs", ".py")) and bool(_TEST_PATH.search(path))


def measure(text: str | None, path: str) -> tuple[int, int, int]:
    """Return (tests, skips, assertions) for a source file."""
    if text is None:
        return (0, 0, 0)
    if path.endswith(".cs"):
        return (len(_CS_TEST.findall(text)), len(_CS_SKIP.findall(text)), len(_ASSERT.findall(text)))
    if path.endswith(".py"):
        return (len(_PY_TEST.findall(text)), len(_PY_SKIP.findall(text)), len(_ASSERT.findall(text)))
    return (0, 0, 0)


def evaluate(changes: list[tuple[str, str, str | None, str | None]]) -> list[Finding]:
    """changes: (git status letter, path, text before, text after)."""
    findings: list[Finding] = []
    for status, path, before, after in changes:
        if not is_test_file(path):
            continue
        tests_before, skips_before, asserts_before = measure(before, path)
        tests_after, skips_after, asserts_after = measure(after, path)
        if status.startswith("D"):
            findings.append(Finding("error", path, f"test file deleted ({tests_before} tests)"))
            continue
        if tests_after < tests_before:
            findings.append(Finding("error", path, f"tests removed: {tests_before} -> {tests_after}"))
        if skips_after > skips_before:
            findings.append(Finding("error", path, f"skip added: {skips_before} -> {skips_after}"))
        if asserts_after < asserts_before and tests_after >= tests_before:
            findings.append(Finding("warning", path, f"fewer assertions: {asserts_before} -> {asserts_after}"))
    return findings


def collect_changes(base: str, head: str) -> list[tuple[str, str, str | None, str | None]]:
    base_rev = merge_base(base, head)
    changes = []
    for line in git("diff", "--name-status", "-M", base_rev, head).splitlines():
        parts = line.split("\t")
        status = parts[0]
        if status.startswith("R") and len(parts) == 3:
            old, new = parts[1], parts[2]
            changes.append((status, new, file_at(base_rev, old), file_at(head, new)))
        else:
            path = parts[1]
            changes.append((status, path, file_at(base_rev, path), file_at(head, path)))
    return changes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--labels", default="[]", help="JSON array of PR label names")
    args = parser.parse_args(argv)

    labels = set(json.loads(args.labels or "[]"))
    findings = evaluate(collect_changes(args.base, args.head))
    errors = [f for f in findings if f.severity == "error"]
    approved = APPROVAL_LABEL in labels

    lines = ["### test-integrity", ""]
    if not findings:
        lines.append("No test files were deleted, reduced or skipped.")
    else:
        lines += ["| Severity | File | Finding |", "|---|---|---|"]
        lines += [f"| {f.severity} | `{f.path}` | {f.message} |" for f in findings]
    if errors and approved:
        lines += ["", f"Allowed: a code owner applied `{APPROVAL_LABEL}` (audited in the PR timeline)."]
    elif errors:
        lines += ["", f"Blocked. Fix the code, not the test. A code owner can apply `{APPROVAL_LABEL}` "
                      "when removing a test is genuinely intended."]
    write_summary("\n".join(lines))

    for finding in findings:
        level = "warning" if finding.severity == "warning" or approved else "error"
        print(f"::{level} file={finding.path}::{finding.message}")
    return 1 if errors and not approved else 0


if __name__ == "__main__":
    sys.exit(main())
