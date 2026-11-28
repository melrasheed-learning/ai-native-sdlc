# The AI-native SDLC playbook on GitHub and Microsoft

This maps every play in Anthropic's *AI-native SDLC playbook* (August 2026) to GitHub, GitHub Copilot and Azure. That covers six stages, 16 plays, the "legacy systems" sidebar and the managed-settings worked example. For each play you get the equivalent capability, its availability, what this starter kit implements, the governance evidence it produces, and how the kit measures the playbook's indicators.

> **Availability legend:** **GA** = generally available · **Preview** = public preview · **Partner** = needs a third-party product. Status as of 28 November 2026.

## Vocabulary: Claude terms → GitHub terms

| Playbook (Claude) | GitHub and Microsoft | In this repository |
|---|---|---|
| `CLAUDE.md` | `AGENTS.md`, read by the Copilot cloud agent, Copilot CLI, VS Code and Copilot code review. `CLAUDE.md` is also read. | [`AGENTS.md`](../AGENTS.md) |
| `.claude/skills/<n>/SKILL.md` | Agent Skills in `.github/skills/<n>/SKILL.md` (org-wide via plugins or `.github-private`) | [`.github/skills/`](../.github/skills) |
| `.claude/agents/*.md` (subagents) | Custom agents in `.github/agents/*.agent.md` | [`.github/agents/`](../.github/agents) |
| Hooks in `.claude/settings.json` | Copilot hooks in `.github/hooks/*.json` (`preToolUse` allow, deny or ask) | [`.github/hooks/guardrails.json`](../.github/hooks/guardrails.json) |
| Managed settings (MDM / admin console) | Enterprise AI controls and Copilot policies; `managed-settings.json` for CLI and IDE; cloud-agent firewall | [`docs/governance.md`](governance.md#managed-settings-equivalents) |
| Plan mode | Copilot plan mode (VS Code, CLI `/plan`); read-only `planner` agent | [`.github/agents/planner.agent.md`](../.github/agents/planner.agent.md) |
| Auto mode, parallel sessions | Copilot cloud agent (one branch and one PR per task, parallel sessions); CLI autopilot | build stage |
| `claude -p` in CI, claude-code-action | **GitHub Agentic Workflows** (gh-aw, GA): Markdown workflows compiled to Actions, with a read-only agent and safe outputs. Also `copilot -p` (Copilot CLI) | [`.github/workflows/*.md`](../.github/workflows) |
| Claude Code Review | **Copilot code review** (reads `REVIEW.md`, auto-requested by a ruleset) | [`REVIEW.md`](../REVIEW.md), ruleset |
| Claude Tag (on call in Slack) | `@GitHub` in **Microsoft Teams** or Slack (GA) plus the Copilot cloud agent; **Azure SRE Agent** (GA) | [`adapters/teams/`](../adapters/teams/README.md) |
| Claude Security (scheduled scans) | **GitHub Advanced Security**: CodeQL default setup, Copilot Autofix, security campaigns, secret scanning, Dependabot; **Defender for Cloud** DevOps security | repo settings |
| Claude Design (mocks) | GitHub Spark, or Figma through MCP (optional) | not in kit |
| claude.ai / Cowork for non-engineers | **Microsoft 365 Copilot** (and Copilot Cowork), Copilot Studio agents, Copilot Chat; GitHub MCP server for filing | [`adapters/mcp/`](../adapters/mcp/README.md) |
| OpenTelemetry export of sessions | gh-aw OTLP export and `gh aw logs` / `gh aw audit`; audit log (`actor:Copilot`, `agent_session_id`) with streaming; Copilot usage metrics | [`docs/governance.md`](governance.md#evidence-and-audit) |

## Summary: play by play

| # | Stage | Play | GitHub and Microsoft equivalent | Status | In this kit |
|---|---|---|---|---|---|
| 1 | Plan | Capture as `intent.md` | Issue form; GitHub MCP `issue_write` from any MCP client; `@GitHub` in Teams; Jira and Azure Boards adapters; `capture-intent` skill | GA | Intake agent + 6 channels; **Gate 1** label |
| 2 | Design | Requirements and design (spec from skills, flagged concerns) | gh-aw agent fired by acceptance, with Agent Skills loaded | GA | `design.md` → PR with intent/spec/plan; **Gate 2** |
| 3 | Build | Plan mode as the default start | Copilot plan mode; read-only planner agent; `plan.md` committed | GA | `plan.md` in the design PR, `/revise` loop, `plan-conformance` check |
| 4 | Build | Auto mode | Copilot cloud agent (sandboxed, firewall, own branch) | GA | Build task → "Assign to Copilot" (`implementer`) |
| 5 | Build | `CLAUDE.md` | `AGENTS.md` | GA | Under one page; CODEOWNERS: ai-governance |
| 6 | Build | Skills as institutional knowledge | Agent Skills; plugins and org-level distribution | GA | 5 skills with named policy owners |
| 7 | Build | Hooks as build-time guardrails | Copilot hooks (`preToolUse` deny); server side: rulesets, push protection, gh-aw protected files | GA (cloud: subset) | `guardrails.sh` + CI and CODEOWNERS backstops |
| 8 | Build | Parallel sessions and subagents | Parallel cloud-agent sessions; custom agents as subagents | GA | 7 custom agents incl. `verifier` |
| 9 | Test | Give the agent a feedback loop | One-command build and test in `AGENTS.md`; `copilot-setup-steps.yml`; Playwright MCP built in | GA | Definition of done; `test-integrity` check; hook blocks test deletion |
| 10 | Test | Continuous evals in CI | Copilot CLI `-p` in Actions (GA); GitHub Copilot Evals + `evals-action` (Preview) | GA / Preview | `agent-evals.yml` + golden tasks |
| 11 | Deploy | AI in the PR review loop | Copilot code review (`REVIEW.md`), `@copilot` fix loop, gh-aw reviewer, CODEOWNERS | GA | Compliance reviewer + Copilot review; **Gate 3** |
| 12 | Deploy | Hooks as approval gates | Environments: required reviewers, prevent self-review, custom protection rules (ITSM); rulesets | GA | **Gate 4** `production` environment |
| 13 | Deploy | CI/CD integration and deployment | gh-aw (read-only agent, safe outputs); OIDC per environment; Azure Container Apps revisions; rollback runbook | GA | `deploy.yml`, `rollback.yml`, `aca.sh` |
| 14 | Maintain | Closing the loop (control bands) | Scheduled Actions + KQL over OIDC; gh-aw read-only diagnosis; Azure SRE Agent (optional) | GA | `monitor.yml`, `bands.yaml`, `diagnose.md` |
| 15 | Maintain | Recurring codebase scans | CodeQL default setup (scheduled and on PR), Copilot Autofix, security campaigns, secret scanning, Dependabot | GA | Enabled by `bootstrap.ps1`; ruleset gate |
| 16 | Maintain | On call in chat (Claude Tag) | `@GitHub` in Teams or Slack; Azure SRE Agent in Teams | GA | Teams adapter (intake + fast lane) |
| S | All | Sidebar: legacy systems and the source of truth | GitHub for Atlassian; Azure Boards app (`AB#`, `Fixes AB#`); write-back through adapters | GA | Source marker + external ID on every intent; write-back for Azure Boards and Jira |
| W | Deploy | Worked example: managed settings | Enterprise AI controls, model and MCP policies, firewall, agent secrets, managed-settings.json | GA | [Line-by-line equivalents](governance.md#managed-settings-equivalents) |

---

## Stage 1: Plan

### 1. Capture as `intent.md`
**Playbook.** The originator brainstorms with an AI and writes a proto-spec in their own words (`intent.md`). The product owner corrects and accepts it, and the accept/reject decision sends it to design. Any route can create intent: a person, a ticket, or an alert.

**On GitHub and Microsoft.**
- A GitHub issue is the canonical *ticket*.
- Any MCP client can create it through the GitHub MCP server's `issue_write` tool, without the requester touching git: VS Code, Copilot CLI, Microsoft 365 Copilot or Copilot Studio agents, Azure AI Foundry agents, Claude, Cursor.
- `@GitHub` in Teams creates issues from a conversation.
- Jira and Azure Boards feed issues through thin adapters.

**In this kit.**
- [`intent.yml`](../.github/ISSUE_TEMPLATE/intent.yml) issue form.
- [`/intent` prompt](../.github/prompts/intent.prompt.md) and the [`intake-analyst`](../.github/agents/intake-analyst.agent.md) agent.
- [`capture-intent` skill](../.github/skills/capture-intent/SKILL.md), which is the template plus the analyst's questions.
- [`intake.md`](../.github/workflows/intake.md), a read-only gh-aw agent. It normalises *any* ticket into the template, keeps the original text, labels the source and risk, and asks clarifying questions.
- **Gate 1** is a product owner applying `intent:accepted`. In the regulated profile, the acceptor must not be the requester.

**Evidence.** The issue: author, timestamp, original text, the intake agent's normalisation (safe-output provenance footer), the Gate 1 label event (who and when), and the journey card.

**Measure.**
- *Leading:* time from first conversation to an accepted intent.
- *Lagging:* survival rate (accepted ÷ decided), plus intent edits after the spec exists.
- The kit reports the first two in [`metrics.py`](../scripts/sdlc/metrics.py) as "time to Gate 1" and "intent survival rate".

**Notes.**
- The committed `intent.md` is created at Gate 2 (in the design PR). Before acceptance, the intent lives in the issue, which is where product owners already work.
- The playbook allows either home ("merge or closing review").

## Stage 2: Design

### 2. Requirements and design
**Playbook.** On acceptance, a non-interactive job produces `spec.md`, guided by brand, security, compliance and UX skills. It flags concerns and opens a PR. The product owner reviews the spec but doesn't write it.

**On GitHub.** GitHub Agentic Workflows: a Markdown workflow triggered by the `intent:accepted` label, with the repository's skills loaded (`skills:` frontmatter). The agent job is read-only, and the PR is created by a separate safe-output job.

**In this kit.**
- [`design.md`](../.github/workflows/design.md) writes `docs/changes/<n>-<slug>/{intent,spec,plan}.md` and opens a single PR labelled `sdlc:design`.
- The spec numbers testable requirements and lists **Areas of concern**, each with its policy owner.
- Reviewers iterate with `/revise <feedback>` ([`revise.md`](../.github/workflows/revise.md)).
- CODEOWNERS routes `intent.md` and `spec.md` to product owners and `plan.md` to tech leads: **Gate 2**.

**Evidence.**
- The PR contains the prompt (the workflow source, versioned), the skills in force (their versions in git), the artifacts, and the approvals.
- `plan-conformance` verifies that every artifact has its required sections.

**Measure.**
- *Leading:* intent commit to spec commit (design PR time to merge).
- *Lagging:* spec edits after `plan.md` (git log on the change folder).

**Gaps.** Front-end mocks (Claude Design in the playbook) are optional here: GitHub Spark, or Figma through MCP.

## Stage 3: Build

### 3. Plan mode as the default starting point
**Playbook.** Work starts with a written plan produced read-only. The engineer interrogates it, and the approved plan is committed as `plan.md` for later stages to check against.

**On GitHub.** Copilot plan mode in VS Code and the CLI (`/plan`); custom agents restricted to read tools.

**In this kit.**
- The design agent drafts `plan.md` in the same PR as the spec (files that change, order of work, risks, proof, rollback).
- The [`planner`](../.github/agents/planner.agent.md) agent supports interactive planning in VS Code or the CLI.
- The `/revise` comment loop is the asynchronous "interview".
- The deterministic [`plan-conformance`](../scripts/sdlc/check_plan_conformance.py) check fails a build PR that changes files outside **Files that change**, unless `plan.md` is updated in the same PR. This is the playbook's "consider a hook to enforce synchronisation".

**Measure.** *Lagging:* "how often the merged diff still matches the committed plan.md". `plan-conformance` reports it on every PR.

### 4. Auto mode
**Playbook.** Once guardrails mature, the agent applies changes without per-edit prompts. Humans review artifacts after longer autonomous sessions.

**On GitHub.** The **Copilot cloud agent** works autonomously in an ephemeral sandbox:
- a firewall restricts egress;
- it pushes only to its own `copilot/*` branch;
- it cannot approve or merge;
- CI on its PRs waits for a human to approve the run.

**In this kit.**
- When the design PR merges, [`handoff.yml`](../.github/workflows/handoff.yml) opens a **locked build task**: a sub-issue that names the plan and the definition of done.
- The tech lead clicks **Assign to Copilot** and picks the [`implementer`](../.github/agents/implementer.agent.md) agent. That click is the delegation decision.
- Implementation is tests-first, followed by a `verifier` pass. The PR closes the task and links the intent.

**Alternatives** (documented in [architecture.md](architecture.md#build-stage-options)):
- Auto-assign through a shared **Copilot Automation**, for private or internal org repositories.
- A gh-aw `create-pull-request` build workflow, which is fully as-code.

### Sidebar: legacy systems and the source of truth
**Playbook.** For every artifact, name one system as the source of truth. Linkage (IDs both ways) is the minimum bar.

**In this kit.**
- Every intent carries a source label, a `<!-- sdlc-source -->` marker and an **External ID**.
- **Azure Boards:** the adapter writes back a tag, hyperlink and comment; `AB#` links PRs and commits; `Fixes AB#` transitions the item on merge.
- **Jira:** the rule comments the GitHub URL back; GitHub for Atlassian shows PRs, builds and deployments in the Jira issue.
- **The repository** is the source of truth for `intent.md`, `spec.md` and `plan.md`. The ticket system stays the source of truth for the request.

### 5. `CLAUDE.md` → `AGENTS.md`
**In this kit.** [`AGENTS.md`](../AGENTS.md) is under a page: commands with healthy output, conventions, definition of done, and "things agents get wrong". The working rule is that a mistake made twice goes into `AGENTS.md` (see `REVIEW.md`). CODEOWNERS routes changes to `ai-governance`, and gh-aw's protected-files guard prevents agents changing it.
**Measure.** Repeat mistakes (review findings that cite the same rule); git history of `AGENTS.md`.

### 6. Skills as institutional knowledge
**In this kit.** Five skills: `capture-intent`, `secure-api`, `data-classification`, `api-design` and `accessibility`. Each names its **policy owner** and source of truth. They load in VS Code, the CLI, the cloud agent and gh-aw stages (`skills:` frontmatter). Skills are advisory. Every non-negotiable policy has a deterministic backstop: tests, CodeQL, the compliance reviewer, CODEOWNERS.
**Measure.** Review findings that cite a policy should fall towards zero. The compliance reviewer tags findings with the skill rule (for example "secure-api #3").

### 7. Hooks as build-time guardrails
**In this kit.** [`guardrails.json`](../.github/hooks/guardrails.json) runs [`guardrails.sh`](../.github/hooks/scripts/guardrails.sh) before every tool call in the cloud agent and the CLI. It denies:
- edits to protected paths (`.github/`, `infra/`, `AGENTS.md`, `REVIEW.md`, `ops/bands.yaml`);
- force pushes;
- deployment commands (`az containerapp`, `kubectl apply`, `terraform apply`);
- piping downloads to a shell;
- reading agent tokens;
- deleting tests.
Contract tests are in [`test_guardrails_hook.py`](../scripts/sdlc/tests/test_guardrails_hook.py).

**Server-side backstops** (hooks can fail open on timeout): CODEOWNERS on the same paths, required checks, gh-aw protected files, push protection.

### 8. Parallel sessions and subagents
**In this kit.**
- Each build task is an independent cloud-agent session with its own branch and PR, so several run in parallel.
- Seven custom agents: `intake-analyst`, `spec-writer`, `planner`, `implementer`, `verifier`, `compliance-reviewer`, `incident-analyst`. The implementer calls the `verifier` in a fresh context before reporting done.

**Measure.** The playbook suggests "concurrent sessions per engineer while review quality holds". Use the Agent sessions view and the scorecard's merged agent PRs against review time.

## Stage 4: Test

### 9. Give the agent a feedback loop
**In this kit.**
- One-command build, test and format in `AGENTS.md`, with healthy output stated.
- [`copilot-setup-steps.yml`](../.github/workflows/copilot-setup-steps.yml) preinstalls .NET and Python, so the cloud agent can run the loop.
- Tests-first in the implementer agent.
- **The loop is protected:** [`test-integrity`](../scripts/sdlc/check_test_integrity.py) fails any PR that deletes tests, reduces the test count, or adds skips. A code owner can override it with `tests:change-approved`, which is audited in the PR timeline. The hook also blocks test deletion during the session.

**Measure.** First-pass CI success on agent PRs, and review time per PR (scorecard).

### 10. Continuous evals in CI
**In this kit.** [`agent-evals.yml`](../.github/workflows/agent-evals.yml) runs [`evals/tasks`](../evals) with **Copilot CLI** non-interactively (`copilot -p --agent implementer`). It runs on every PR that changes `AGENTS.md`, `REVIEW.md`, agents, skills, instructions or hooks, and weekly, because models change too.
- Each task has deterministic checks: tests pass, PII guard, no removed tests.
- Each production incident becomes a task.
- GitHub Copilot Evals (Preview) is the native successor; keep this harness as the portable baseline.

**Measure.** Pass rate over time; time from incident to permanent eval.

## Stage 5: Deploy

### 11. AI in the PR review loop
**In this kit.** Every PR gets three review passes:
1. **Copilot code review**, auto-requested by the ruleset, follows [`REVIEW.md`](../REVIEW.md): bugs, security and compliance passes, an *Important* definition, and a nit cap.
2. The gh-aw **compliance reviewer** ([`review.md`](../.github/workflows/review.md)) checks the diff against `spec.md` and `plan.md` and submits a `COMMENT` review. It can never approve.
3. The deterministic checks.

Review comments are addressed with `@copilot` on the agent's PR.

**Gate 3** is a human code owner; the ruleset requires code-owner review and last-push approval. **Separation of duties:** the person who assigned Copilot cannot approve its PR (GitHub enforces this), and Copilot review approvals are kept off.

**Measure.** Time to first review; build PR open to merge (scorecard).

### 12. Hooks as approval gates
**Playbook.** A hook pauses an action until a named person approves: release authorisation, change sign-off, protected paths.

**On GitHub.** Deployment **environments** do this deterministically:
- required reviewers (teams), with **prevent self-review**;
- wait timers;
- deployment branch policies;
- **custom deployment protection rules**, which can call ServiceNow or another ITSM tool for CAB sign-off.

**In this kit.**
- `production` requires `release-managers` (Gate 4).
- `rollback` is pre-approved in the standard profile and gated in the regulated profile.
- `candidate` is ungated.

All three are configured by [`bootstrap.ps1`](../scripts/bootstrap.ps1) and verified by [`doctor.ps1`](../scripts/doctor.ps1).

**Evidence.** The deployment's review history (who approved, when, with what comment) is written into the evidence pack.

### Worked example: managed settings for a regulated enterprise
See [governance.md → managed settings equivalents](governance.md#managed-settings-equivalents) for a line-by-line mapping (permissions, sandbox, credentials, managed hooks, MCP allowlist, version floor) and the gaps.

### 13. CI/CD integration and deployment
**Playbook.** Run the agent non-interactively in the pipeline, sandboxed, with no standing production credentials. Expose deployment as gated tools, tier autonomy by environment, and rehearse rollback.

**In this kit.**
- **No agent in the deploy path.** [`deploy.yml`](../.github/workflows/deploy.yml) builds one image per commit (with SLSA provenance attestation) and stages a new Container Apps revision at **0% traffic** labelled `candidate`. It smoke-tests the candidate URL, waits for **Gate 4**, shifts traffic, smoke-tests production, and records the release on every shipped intent with an evidence pack.
- **OIDC only.** Federated credentials use GitHub's immutable subjects (`repo:<owner>@<id>/<repo>@<id>:environment:<name>`). There are no stored Azure secrets.
- **Rollback** ([`rollback.yml`](../.github/workflows/rollback.yml)) is the same traffic switch in reverse. The pipeline rehearsed it before the first release.
- The agents that do run in Actions (gh-aw) are read-only: their writes go through allow-listed safe outputs, behind threat detection and a network firewall, with per-run AI-credit caps.

**Measure.** DORA (deployment frequency, change failure rate, time to restore) in the scorecard.

## Stage 6: Maintain

### 14. Maintenance and closing the loop
**Playbook.** A deterministic detector watches a metric with control bands (rolling baseline, Western Electric rules):
- 1σ: log.
- 2σ: read-only diagnosis.
- 3σ: propose a PR or trigger a pre-approved runbook.
Findings re-enter the loop as `intent.md`.

**In this kit.**
- [`monitor.yml`](../.github/workflows/monitor.yml) runs every 15 minutes on the default branch. It logs in to Azure with a **read-only** OIDC identity, queries Application Insights (KQL), and evaluates [`ops/bands.yaml`](../ops/bands.yaml) with the unit-tested [`detector.py`](../ops/monitor/detector.py).
- At 2σ or 3σ it opens one incident per fingerprint (deduplicated, with a cooldown). The incident carries evidence: failing operations, sample URLs, exception frames, the release.
- At autonomy L4 it dispatches the read-only [`diagnose`](../.github/workflows/diagnose.md) agent, which rewrites the incident as an **intent**.
- **Rollback is deterministic:** it is eligible only if an earlier release served the same failing requests cleanly. Otherwise the monitor says *fix forward*.

**Optional upgrade.** Azure SRE Agent (GA) in **Review** mode, with the GitHub connector scoped to issues.

**Measure.** Time from breach to intent; the share of findings that become merged fixes; repeat incidents of the same class.

### 15. Recurring codebase scans
**In this kit.** CodeQL default setup (on PRs, on pushes and weekly), with code-scanning results as a ruleset merge gate. Also Copilot Autofix, secret scanning with push protection, Dependabot alerts and grouped updates, and dependency review on PRs. For scale, add **security campaigns**, and Microsoft Defender for Cloud DevOps security for a cross-repo posture. A finding too big for one PR becomes an intent.

### 16. On call in chat
**In this kit.** `@GitHub` in Teams creates intents and can start Copilot sessions (the fast lane). Channel subscriptions post PRs, releases and incidents back into the thread. Azure SRE Agent can join Teams for operational incidents. See [`adapters/teams`](../adapters/teams/README.md).

---

## Known gaps and honest caveats
- **No OpenTelemetry export from the Copilot cloud agent.** Use the audit log (`actor:Copilot`, `agent_session_id`), session logs, and the Agent sessions view. gh-aw runs can export OTLP and offer `gh aw audit`.
- **Hooks in the cloud agent** support a subset of events, and a timeout fails open. That's why the kit backs every hook with a server-side control.
- **Copilot data residency** covers the US and EU only (GHE.com). The public-code filter cannot be enforced on agents. See the [FAQ](faq.md).
- **Personal repositories** cannot use `copilot-requests: write` (it needs one PAT) or teams in CODEOWNERS. Private repositories need GitHub Enterprise for environment reviewers.
- **Copilot Automations** (event-triggered cloud-agent runs without a PAT) work for private and internal repositories only and are not stored in git. They are an optional accelerator for the build hand-off.
