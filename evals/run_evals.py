"""Continuous evals for the agent configuration (playbook Stage 4 "Continuous evals in CI").

Each task in evals/tasks/*.yml is a real job plus the deterministic checks that define an acceptable result.
For every task, this script makes a clean git worktree, runs Copilot CLI non-interactively with the task's
custom agent (the same AGENTS.md, skills, instructions and hooks the cloud agent uses), runs the checks, and
reports the pass rate. Gate configuration changes on the pass rate; add one task per production incident.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def sh(command: str, cwd: Path, timeout: int = 900) -> tuple[int, str]:
    result = subprocess.run(["bash", "-c", command], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return result.returncode, (result.stdout + result.stderr)[-4000:]


def run_task(task: dict, model: str | None, keep: bool) -> dict:
    workdir = Path(tempfile.mkdtemp(prefix=f"eval-{task['id']}-"))
    subprocess.run(["git", "worktree", "add", "--detach", str(workdir), "HEAD"], cwd=ROOT, check=True,
                   capture_output=True)
    started = time.time()
    outcome = {"id": task["id"], "agent": task.get("agent", "implementer"), "checks": [], "passed": False}
    try:
        agent_cmd = ["copilot", "-p", task["prompt"], "--agent", outcome["agent"], "--no-ask-user",
                     "--allow-all-tools", "--deny-tool", "shell(git push)", "--deny-tool", "shell(gh)"]
        if model:
            agent_cmd += ["--model", model]
        agent = subprocess.run(agent_cmd, cwd=workdir, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=int(task.get("timeout_seconds", 900)))
        outcome["agent_exit"] = agent.returncode
        outcome["agent_tail"] = (agent.stdout + agent.stderr)[-1500:]
        for check in task.get("checks", []):
            code, output = sh(check["run"], workdir)
            outcome["checks"].append({"name": check["name"], "passed": code == 0, "output": output[-800:]})
        outcome["passed"] = bool(outcome["checks"]) and all(c["passed"] for c in outcome["checks"])
    except subprocess.TimeoutExpired:
        outcome["error"] = "timed out"
    finally:
        outcome["seconds"] = int(time.time() - started)
        if not keep:
            subprocess.run(["git", "worktree", "remove", "--force", str(workdir)], cwd=ROOT, capture_output=True)
            shutil.rmtree(workdir, ignore_errors=True)
    return outcome


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tasks", default=str(ROOT / "evals" / "tasks"))
    parser.add_argument("--only", default="", help="comma-separated task ids")
    parser.add_argument("--threshold", type=float, default=float(os.environ.get("EVAL_THRESHOLD", "0.8")))
    parser.add_argument("--model", default=os.environ.get("EVAL_MODEL") or None)
    parser.add_argument("--out", default=str(ROOT / "out" / "evals.json"))
    parser.add_argument("--keep", action="store_true", help="keep worktrees for debugging")
    args = parser.parse_args()

    tasks = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(Path(args.tasks).glob("*.yml"))]
    if args.only:
        wanted = set(args.only.split(","))
        tasks = [t for t in tasks if t["id"] in wanted]
    results = [run_task(t, args.model, args.keep) for t in tasks]
    rate = sum(r["passed"] for r in results) / max(len(results), 1)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps({"pass_rate": rate, "results": results}, indent=2), encoding="utf-8")
    lines = [f"### Agent evals: {rate:.0%} passed (threshold {args.threshold:.0%})", "",
             "| Task | Agent | Result | Checks | Time |", "|---|---|---|---|---|"]
    for r in results:
        checks = ", ".join(f"{'✅' if c['passed'] else '❌'} {c['name']}" for c in r["checks"]) or r.get("error", "")
        lines.append(f"| `{r['id']}` | {r['agent']} | {'pass' if r['passed'] else 'fail'} | {checks} | {r['seconds']}s |")
    report = "\n".join(lines)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write(report + "\n")
    print(report)
    return 0 if rate >= args.threshold else 1


if __name__ == "__main__":
    sys.exit(main())
