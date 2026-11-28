# Adoption: the autonomy ladder and a pilot plan

Customers don't jump to a closed loop. They climb one rung at a time, promoting on evidence. In this kit, the rung is a repository variable (`SDLC_AUTONOMY`), so moving up or down is a reviewed one-line change, not a re-platforming.

## The ladder

| Level | Agents may | Required before entering | Promote when | Kit setting |
|---|---|---|---|---|
| **L0 Assist** | IDE suggestions and chat; humans write everything | Model and feature policies, content exclusion, AI-literacy training, data-handling sign-off | You have baseline DORA and cycle-time numbers | Copilot only, no SDLC workflows |
| **L1 Draft** | Draft intent, spec and plan as PRs; humans implement | Templates; CODEOWNERS on intent and spec; `AGENTS.md` in git; Copilot code review advisory | Spec acceptance is high; plan-to-PR rework is low | `SDLC_AUTONOMY=1` |
| **L2 Delegate low risk** | Cloud agent builds `risk:low` plans (tests, docs, dependencies, small bugs); draft PR plus human review | Rulesets (no self-approval, code owners, CodeQL and test checks), manual "approve and run" for agent PRs, firewall allowlist, budgets, audit streaming, a written kill switch | First-pass CI, change failure rate and rework are no worse than baseline | `SDLC_AUTONOMY=2` |
| **L3 Build features** | Cloud agent builds every accepted plan; staging deploys automatically; production stays behind Gate 4 | Two-person rule on protected paths; CODEOWNERS on workflows and agent config; per-environment OIDC; attestations; rehearsed rollback; config evals; `test-integrity` | Change failure rate and time to restore are stable for 2+ quarters | `SDLC_AUTONOMY=3` |
| **L4 Closed loop** | Deterministic alerts open incident intents; read-only diagnosis; pre-approved rollback; humans triage | Tiers in versioned config; dedupe and cooldown; per-run and daily credit caps; circuit breaker; a drilled kill switch | Alert-to-merged-fix ratio is up and false positives are down | `SDLC_AUTONOMY=4` |

**Off the ladder:** unattended merges or production deploys. PCI SSC: AI should not have "full agency over the creation and deployment process chain without a human-in-the-loop".

## A six-week pilot

| Week | Do | Output |
|---|---|---|
| 0 | Pick one service and one team. Baseline DORA and the scorecard (`sdlc-metrics.yml`) for the last 30–90 days. Run `bootstrap.ps1 -Profile <standard\|regulated>` and `doctor.ps1`. | Baseline; green doctor |
| 1 | **L1**: route new requests through intake. The product owner accepts intents and reviews AI-written specs and plans. Humans build. | Intent survival rate; spec-to-plan time |
| 2 | Tune `AGENTS.md`, skills and `REVIEW.md` from what reviewers corrected. Add 5 eval tasks from real work. | Eval pass rate; fewer repeat findings |
| 3–4 | **L2**: delegate `risk:low` build tasks to Copilot. Keep Gate 3 human. Watch first-pass CI and review time. | Agent PRs merged; review time; rework |
| 5 | **L3** on the pilot repository if L2 metrics hold. Rehearse rollback, and run the kill-switch drill. | Change failure rate; drill record |
| 6 | Optional **L4**: turn on the monitor's diagnosis and the rollback rule. Every incident becomes an eval. Hold the review with security, compliance and the CAB. | Go/no-go for the next teams |

**Decision rules.** Promote only when the target metric holds for two consecutive weeks. Demote immediately (set `SDLC_AUTONOMY` lower) after any escaped defect or gate violation, and write the lesson into `AGENTS.md` or an eval.

## Prerequisites by GitHub plan

| Capability | Free / Pro (personal) | Team | Enterprise Cloud | Notes |
|---|---|---|---|---|
| Copilot cloud agent, code review | Copilot Pro or Pro+ | Copilot Business | Copilot Business or Enterprise | Org policies enable them per repository |
| gh-aw with `copilot-requests: write` (no PAT) | No (use `COPILOT_GITHUB_TOKEN`) | Yes (org-owned) | Yes | Org policy: "Allow use of Copilot CLI billed to the organization" |
| Teams in CODEOWNERS | No (use users) | Yes | Yes | |
| Rulesets: code owners, required checks | Public repositories | Yes | Yes | |
| Environment required reviewers | Public repositories | Public repositories | **Public and private** | Private repositories need Enterprise |
| GitHub Advanced Security (CodeQL, secret scanning) | Public repositories | Public, or the paid add-on | Public, or the paid add-on | |
| Copilot Automations (event-triggered agent runs) | n/a | Private/internal org repositories | Private/internal org repositories | Not stored in git |
| Audit-log streaming, AI controls, data residency | n/a | Limited | Yes | Agent 365 / Purview streaming: preview, EMU |

## Roles and time
- **Product owner:** accepts intents (Gate 1) and reviews AI-written specs (Gate 2). This replaces writing them.
- **Tech lead:** reviews plans (Gate 2), assigns build tasks, and owns `AGENTS.md` alongside AI governance.
- **Code owner:** judges intent and risk at Gate 3, with mechanical evidence already attached.
- **Release manager:** Gate 4. In the regulated profile, also owns the CAB integration.
- **Platform and AI governance:** own the guardrails, skills, evals, bands and the kill switch.
