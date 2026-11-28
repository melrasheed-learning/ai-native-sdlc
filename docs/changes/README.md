# The artifact chain

Every change that goes through the loop leaves a folder here named `<intent-issue-number>-<slug>/`:

| File | Written by | Approved by (Gate) | Read by |
|---|---|---|---|
| `intent.md` | intake agent, from the originator's words | product owner (Gate 1 label, then Gate 2 review) | design agent |
| `spec.md` | design agent, with the skills in `.github/skills/` | product owner (Gate 2) | planner, build agent, compliance reviewer |
| `plan.md` | design agent (planner) | tech lead (Gate 2) | Copilot cloud agent (build), compliance reviewer, `plan-conformance` check |

The pull requests, reviews, deployment records and incident issues linked from each intent issue's
**journey card** complete the audit trail: who asked for what, what the agent produced, and who approved it.
