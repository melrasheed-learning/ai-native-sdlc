#!/usr/bin/env bash
# Deterministic guardrails for Copilot (cloud agent and CLI): playbook "hooks as build-time guardrails".
# Reads the preToolUse payload on stdin and prints a deny decision, or nothing to allow.
# Skills make violations rare; this hook makes them close to impossible inside agent sessions, and CODEOWNERS,
# rulesets and CI back it up server-side (a hook that times out fails open).
set -u
payload="$(cat)"

py=""
for candidate in python3 python; do
  # Probe that the interpreter really runs (on Windows, `python3` can be a Microsoft Store stub).
  if "$candidate" -c "import json" >/dev/null 2>&1; then py="$candidate"; break; fi
done
if [ -z "$py" ]; then
  # No interpreter to inspect the call: allow, server-side controls still apply.
  exit 0
fi

HOOK_PAYLOAD="$payload" exec "$py" - <<'PY'
import json, os, re, sys

PROTECTED = [
    r"^\.github/(workflows|hooks|rulesets|agents|skills|instructions|prompts)/",
    r"^\.github/(CODEOWNERS|copilot-instructions\.md|dependabot\.yml|labels\.yml)$",
    r"^(AGENTS|REVIEW|CLAUDE)\.md$",
    r"^infra/",
    r"^ops/bands\.yaml$",
    r"^scripts/",
]
WHY_PROTECTED = ("is owned by platform / AI governance (CODEOWNERS). Agents may not change pipelines, guardrails, "
                 "agent configuration or infrastructure in a feature change. Ask a human owner to open a separate PR.")

DANGEROUS = [
    (r"git\s+push\b[^\n]*(--force|\s-f\b|--mirror)", "force pushes rewrite history; push a normal commit instead."),
    (r"git\s+(rebase|reset)\s+[^\n]*\b(main|origin/main)\b[^\n]*--hard|git\s+reset\s+--hard\s+origin", "hard resets of shared branches are not allowed."),
    (r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(/|~|\$HOME)(\s|$)", "recursive deletion outside the workspace is not allowed."),
    (r"(curl|wget)[^\n|]*\|\s*(ba)?sh\b", "piping downloads into a shell is not allowed; add dependencies through the package manager."),
    (r"\b(az\s+(containerapp|deployment|webapp|group\s+delete|role)|kubectl\s+(apply|delete|rollout)|terraform\s+(apply|destroy)|helm\s+(install|upgrade))\b",
     "production changes go through the pipeline. Merge the PR; the release manager approves the production environment (Gate 4)."),
    (r"GITHUB_COPILOT_(API|GIT)_TOKEN|printenv|/proc/self/environ", "reading credentials from the environment is not allowed."),
    (r"\b(git\s+rm|rm)\b[^\n]*\btests?/", "deleting tests is not allowed. Fix the code, not the test (test-integrity)."),
    (r"(sed\s+-i|tee|>>?|mv|cp|rm)\s+[^\n]*(\.github/(workflows|hooks|rulesets|agents|skills)|AGENTS\.md|REVIEW\.md|infra/|ops/bands\.yaml)",
     "writing to protected paths from the shell is not allowed."),
]

EDIT_TOOLS = {"edit", "create", "write", "str_replace_editor", "str_replace", "apply_patch", "multiedit", "insert"}
SHELL_TOOLS = {"bash", "shell", "powershell", "execute", "run_in_terminal"}


def deny(reason: str) -> None:
    print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": f"[guardrails] {reason}"}))
    sys.exit(0)


def normalise(path: str, cwd: str) -> str:
    path = path.replace("\\", "/")
    for root in (cwd.rstrip("/") + "/", "/workspace/", "./"):
        if root not in ("/", "") and path.startswith(root):
            return path[len(root):]
    return path


try:
    data = json.loads(os.environ.get("HOOK_PAYLOAD") or "{}")
except json.JSONDecodeError:
    sys.exit(0)

tool = str(data.get("toolName") or data.get("tool_name") or "").lower()
args = data.get("toolArgs") or data.get("tool_input") or {}
if isinstance(args, str):
    try:
        args = json.loads(args)
    except json.JSONDecodeError:
        args = {"command": args}
cwd = str(data.get("cwd") or "")

if tool in EDIT_TOOLS or any(k in args for k in ("path", "file_path", "filePath")):
    paths = [str(args.get(k)) for k in ("path", "file_path", "filePath") if args.get(k)]
    patch = str(args.get("patch") or args.get("input") or "")
    paths += re.findall(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", patch, re.M)
    for raw in paths:
        rel = normalise(raw.strip(), cwd)
        if any(re.search(p, rel) for p in PROTECTED):
            deny(f"`{rel}` {WHY_PROTECTED}")

if tool in SHELL_TOOLS or "command" in args:
    command = str(args.get("command") or "")
    for pattern, why in DANGEROUS:
        if re.search(pattern, command):
            deny(f"Blocked command: {why}")

sys.exit(0)
PY
