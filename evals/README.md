# Agent evals

The configuration that steers the agents is code, and it gets regression-tested like code. That covers `AGENTS.md`, `REVIEW.md`, `.github/agents`, `.github/skills`, `.github/instructions` and `.github/hooks`. This is the playbook's "continuous evals in CI".

- Each `tasks/*.yml` file is a real job (`prompt`), the custom agent that runs it, and deterministic `checks` that define an acceptable result.
- `run_evals.py` runs every task in a clean git worktree with **Copilot CLI** in non-interactive mode (`copilot -p --agent <agent>`). The agent reads the same `AGENTS.md`, skills and hooks as the cloud agent. The script then runs the checks and reports a pass rate.
- `.github/workflows/agent-evals.yml` runs the suite on pull requests that change agent configuration, and weekly, because models change too. Make it a required check on those paths, so a skill change that drops the pass rate is reviewed before it merges.

## Growing the suite
- Start with 2–5 tasks and grow to **20–50 real tasks** from recent work, each with its accepted outcome.
- **Every production incident becomes a task**, written by the team that owned it. For example, after the legacy-claims incident, add a task with the prompt "claims migrated from the legacy platform return 500" and checks that a regression test exists and passes.
- Retire tasks that no longer discriminate between good and bad configurations. Add new ones from monitoring and review findings.

## GitHub Copilot Evals (preview)
GitHub Copilot Evals (public preview, November 2026) and `github/evals-action` can evaluate skills, agents and MCP configuration natively. Keep this harness as the portable baseline, and adopt the preview action when it reaches GA.

## Run locally
```bash
pip install -r ops/monitor/requirements.txt
python evals/run_evals.py --only add-timeline-endpoint --keep
```
