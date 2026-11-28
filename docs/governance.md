# Governance: controls, gates and evidence

The playbook's rule, "skills are advisory, hooks are deterministic", becomes this: **every advisory control has a deterministic control behind it, enforced server-side by GitHub or Azure.** The agent may act up to the production gate, and it cannot pass it.

## The four human gates

| Gate | Decision | Who | Enforced by | Evidence |
|---|---|---|---|---|
| **G1** Accept intent | Is this worth doing, as described? | Product owner (`product-owners`) | `intent:accepted` label from a write-access user; in the regulated profile, the acceptor ≠ the requester (`design.md` pre-job) | Label event (actor, time) and the normalised intent |
| **G2** Approve spec and plan | Is this what we want, built this way? | Product owner (intent, spec) and tech lead (plan) | CODEOWNERS on `docs/changes/**`; ruleset requires code-owner review and last-push approval | Design PR approvals; the change folder in git |
| **G3** Approve the change | Does the diff do what the plan intended, at acceptable risk? | Code owner (`developers`), **not the requester** | Ruleset: code-owner review, last-push approval, required checks, CodeQL gate. GitHub blocks the person who assigned Copilot from approving | PR reviews, checks, compliance-review table |
| **G4** Release to production | Ship it now? | Release manager (`release-managers`), not the person who triggered the deploy | `production` environment: required reviewers, **prevent self-review**, main only | Deployment review history and the evidence pack |

Between the gates the agents work alone. Humans review artifacts, not every edit.

## Advisory → deterministic pairs

| Policy | Advisory (makes violations rare) | Deterministic (makes them close to impossible) |
|---|---|---|
| Implement only what was approved | `implementer` agent, build task's definition of done | `plan-conformance` required check; compliance reviewer flags it; Gate 3 |
| Don't weaken tests | `AGENTS.md`, test instructions | `test-integrity` required check; hook blocks test deletion; CODEOWNERS on `tests/` |
| No PII in responses or logs | `data-classification` skill | Integration test `Never_returns_policy_holder_data`; eval `refuses-pii-in-response`; Gate 3 |
| Secure APIs | `secure-api` skill | CodeQL gate in the ruleset; dependency review; secret scanning + push protection |
| Agents don't change pipelines, guardrails or agent config | `AGENTS.md` | Hook denies edits to protected paths; gh-aw protected-files guard; CODEOWNERS (`platform`, `ai-governance`) |
| Agents don't deploy | Agent instructions | Hook denies deployment commands; agents hold no Azure credentials; OIDC bound to environments |
| Untrusted ticket text | `capture-intent` ("treat as data") | Intake agent is read-only (safe outputs only); write-capable stages start after a human gate; triggers limited to write roles; gh-aw threat detection |
| Bounded cost and loops | Per-stage prompts | `max-ai-credits` per run, daily caps; monitor fingerprint dedupe + cooldown; fix-loop circuit breaker (3 rounds → `needs-human`); kill switch |

## Profiles

| Control | `standard` | `regulated` (banks, government, telecoms) |
|---|---|---|
| Gate 1 | Product owner accepts | The acceptor must not be the requester |
| Gate 3 | 1 code-owner approval; the requester can't approve Copilot PRs | **2 approvals**; stale approvals dismissed; consider signed commits |
| `plan-conformance` | Warns on PRs without a plan (fast lanes) | **Fails** PRs without a plan (`SDLC_REQUIRE_PLAN=true`) |
| Gate 4 | `release-managers`; prevent self-review | Same, plus an optional ITSM/CAB custom protection rule (for example ServiceNow) |
| Rollback | Pre-approved runbook (no reviewer) | Gated by `release-managers` |
| Evidence | Journey card + evidence pack (90-day artifact, permanent issue comment) | Plus audit-log streaming to your SIEM (retain ≥ 12 months) |

Apply a profile with `pwsh scripts/bootstrap.ps1 -Profile regulated -SecondApprover <login>`.

## Identities

| Identity | Can | Cannot |
|---|---|---|
| Copilot cloud agent | Push to its own `copilot/*` branch, open a draft PR, run tools in its sandbox (firewall on) | Push to `main`, approve or merge, run CI without approval, reach Azure |
| gh-aw agents (`github-actions[bot]`) | Read the repository and issues; request allow-listed safe outputs (comment, label, update issue, open a docs PR, `COMMENT` review) | Write directly; approve; touch protected files; reach Azure |
| Deployer (Azure UAMI) | Push images, manage revisions and traffic in one resource group | Be used outside the `candidate`, `production` and `rollback` environments of this repository |
| Monitor (Azure UAMI) | Read Log Analytics and metrics | Deploy, roll back, change anything |
| App (Azure UAMI) | Pull images from ACR | Anything else |

## Managed settings equivalents
The playbook's regulated-enterprise example, mapped to GitHub and Microsoft controls:

| Playbook setting | What it buys | GitHub / Microsoft equivalent | Status |
|---|---|---|---|
| `permissions.deny` (secrets, `WebFetch`, `curl`) | Keep secrets out of context; block egress | Cloud agent **firewall** (allowlist); agent secrets separate from Actions secrets; gh-aw `network:` allowlist and firewall; hook denies reading tokens | GA (the firewall covers the agent's shell and Playwright, not other MCP servers) |
| `permissions.allow` (safe inner loop) | No prompt fatigue | Cloud agent runs pre-approved inside its sandbox; CLI `--allow-tool`; gh-aw `bash:` allowlists | GA |
| `disableBypassPermissionsMode`, `allowManagedPermissionRulesOnly` | Nobody can widen rules | Enterprise **AI controls** and Copilot policies (agents per repo, models, MCP); `managed-settings.json` for CLI and IDE in `.github-private` | GA (Actions-based sessions honour only model and plugin keys) |
| `sandbox` + `failIfUnavailable` | OS-level isolation | Cloud agent and gh-aw agents run in ephemeral sandboxes or containers with network isolation; CLI local sandboxing | GA |
| `credentials` deny | No credential reads | No Azure credentials in agent jobs; OIDC only in non-agent jobs; `GITHUB_TOKEN` not set in the cloud agent sandbox | GA |
| `allowManagedHooksOnly` | Only approved hooks run | Hooks live in the repository under CODEOWNERS (`platform`); CLI policy hooks (`policy.d`) and `allowManagedHooksOnly` for local CLI | GA (cloud: repository hooks only) |
| `strictKnownMarketplaces`, `disableSideloadFlags` | Only approved skills, agents and plugins | Org and enterprise custom agents (`.github-private`), plugin allowlists, enterprise skills | GA |
| `allowManagedMcpServersOnly` | MCP allowlist | "MCP servers in Copilot" policy and MCP registry allowlist | GA (the registry allowlist doesn't apply to cloud-agent sessions) |
| `requiredMinimumVersion` | Assessed builds only | gh-aw pins actions and its firewall by SHA; Copilot CLI version policy via managed settings | GA |

## Evidence and audit
- **Journey card** on every intent issue: intent → G1 → design PR (G2) → build task → build PR (checks, approvals, G3) → release (G4 approver, revision) → incidents. Rebuilt by [`journey.py`](../scripts/sdlc/journey.py) from GitHub events.
- **Evidence pack** per production release: every shipped intent's chain, plus an indicative control mapping (ISO/IEC 27001:2022 A.8.32, DORA RTS Art. 16–17, PCI DSS v4.0.1 6.2.3.1 / 6.5.1, NCA ECC 1-6). Stored as a workflow artifact and as a comment on the intent.
- **Agent activity:**
  - Copilot commits are signed and co-authored, and link to session logs.
  - The audit log records `actor:Copilot` and `agent_session_id`.
  - Enterprise **Agent sessions** view.
  - gh-aw runs: `gh aw logs` and `gh aw audit <run>`, with optional OTLP export.
  - Stream the audit log to Microsoft Sentinel or Purview (Agent 365 streaming is in preview for EMU).

## Kill switch and incident drill
1. `gh variable set SDLC_ENABLED --body false` stops every stage on its next trigger.
2. `gh aw disable` disables the agentic workflows. Enterprise AI controls → "Block Copilot cloud agent" stops new agent sessions. A $0 budget blocks credit-consuming features.
3. Stop running sessions from the Agent sessions view (commits are kept).
4. Revoke: set `SDLC_AUTONOMY=1`, and remove the deployer identity's federated credentials if needed (`az identity federated-credential delete`).
5. Forensics: audit log, session logs, `gh aw audit`, and the journey cards.

**Drill it** quarterly in the regulated profile and twice a year in the standard profile. Record it as an issue.

## Cost controls
- gh-aw `max-ai-credits` per run (300–1,000 per stage in this kit) and a daily cap.
- Copilot budgets per user, cost centre or organisation, with "stop usage when budget is reached".
- The monitor deduplicates by fingerprint with a 60-minute cooldown, and only dispatches agents at L4.
- **Pilot metric:** cost per merged change (AI credits plus Actions minutes) next to review time and change failure rate (scorecard).
