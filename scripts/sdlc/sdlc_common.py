"""Shared helpers for the deterministic SDLC checks (no model involved anywhere in this package)."""

from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import PurePosixPath

PLAN_SECTIONS = ("Files that change", "Order of work", "Risks", "Proof")
SPEC_SECTIONS = ("Requirements", "Design", "Areas of concern")
INTENT_SECTIONS = ("Problem", "Proposed outcome", "Affected users and systems", "Constraints", "Open questions")

_PATH_TOKEN = re.compile(r"`([^`]+)`|((?:[\w.*-]+/)+[\w.*-]*|[\w*-]+\.[A-Za-z0-9*]+)")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def file_at(rev: str, path: str) -> str | None:
    """Return the file content at a revision, or None when it does not exist there."""
    try:
        return git("show", f"{rev}:{path}")
    except subprocess.CalledProcessError:
        return None


def merge_base(base: str, head: str) -> str:
    return git("merge-base", base, head).strip()


def sections(markdown: str) -> dict[str, str]:
    """Map each level-2 heading (lower-cased, without trailing qualifiers) to its body text."""
    result: dict[str, str] = {}
    current: str | None = None
    lines: list[str] = []
    for line in markdown.splitlines():
        match = re.match(r"^##\s+(.+?)\s*$", line)
        if match and not line.startswith("###"):
            if current is not None:
                result[current] = "\n".join(lines).strip()
            current = re.sub(r"\s*\(.*\)\s*$", "", match.group(1)).strip().lower()
            lines = []
        elif current is not None:
            lines.append(line)
    if current is not None:
        result[current] = "\n".join(lines).strip()
    return result


def missing_sections(markdown: str, required: tuple[str, ...]) -> list[str]:
    found = sections(markdown)
    missing = []
    for name in required:
        body = found.get(name.lower())
        if body is None or not re.sub(r"<!--.*?-->", "", body, flags=re.S).strip():
            missing.append(name)
    return missing


def planned_paths(plan_markdown: str) -> list[str]:
    """Extract the file paths (or globs) listed under '## Files that change' in a plan."""
    body = sections(plan_markdown).get("files that change", "")
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    paths: list[str] = []
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        for match in _PATH_TOKEN.finditer(line):
            token = (match.group(1) or match.group(2) or "").strip().strip(",;:()")
            if not token or " " in token or token.startswith("http"):
                continue
            if "/" not in token and "." not in token:
                continue
            token = token.removeprefix("./")
            if token not in paths:
                paths.append(token)
    return paths


def path_matches(path: str, pattern: str) -> bool:
    """True when a changed path is covered by a planned path, directory or glob."""
    pattern = pattern.removeprefix("./")
    if pattern.endswith("/"):
        return path.startswith(pattern)
    if any(ch in pattern for ch in "*?["):
        return fnmatch.fnmatch(path, pattern) or PurePosixPath(path).match(pattern)
    return path == pattern


def write_summary(markdown: str) -> None:
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(markdown + "\n")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(markdown)


def gh_graphql(query: str, **variables: object) -> dict:
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        flag = "-F" if isinstance(value, int) else "-f"
        args += [flag, f"{key}={value}"]
    out = subprocess.run(args, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    return json.loads(out)
