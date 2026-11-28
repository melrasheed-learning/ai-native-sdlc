# Architecture

The kit implements the playbook's loop entirely with GitHub and Azure services. Nothing runs between events: every stage starts from a **human gate event**, a **merge**, a **schedule**, or a **dispatch**, and ends by committing or recording an artifact that the next stage reads.

## The loop

```mermaid
flowchart LR
    subgraph Intake["Intake (any channel)"]
        F[Issue form] --> I
        M[Copilot / any MCP client] --> I
        T["@GitHub in Teams"] --> I
        J[Jira automation] --> I
        B[Azure Boards sync] --> I
        MON[Production monitor] --> I
    end
    I[["Intent issue<br/>(src:* label, external ID)"]] --> A1["① intake agent<br/>gh-aw, read-only"]
    A1 --> G1{{"Gate 1<br/>PO adds intent:accepted"}}
    G1 --> A2["② design agent<br/>gh-aw + skills"]
    A2 --> PR1[["Design PR<br/>intent.md · spec.md · plan.md"]]
    PR1 --> G2{{"Gate 2<br/>PO + tech lead approve (CODEOWNERS)"}}
    G2 -- merge --> H["handoff.yml<br/>locked build task"]
    H --> G2b{{"Tech lead clicks<br/>Assign to Copilot"}}
    G2b --> A3["③ Copilot cloud agent<br/>implementer agent, hooks, firewall"]
    A3 --> PR2[["Build PR<br/>code + tests"]]
    PR2 --> R["④ CI · test-integrity · plan-conformance · CodeQL<br/>Copilot code review · compliance reviewer"]
    R --> G3{{"Gate 3<br/>code owner ≠ requester"}}
    G3 -- merge --> D["⑤ deploy.yml<br/>candidate revision @0% → smoke"]
    D --> G4{{"Gate 4<br/>release manager (prevent self-review)"}}
    G4 --> P[("Production<br/>Azure Container Apps")]
    P --> O["⑥ monitor.yml<br/>control bands (KQL via OIDC)"]
    O -- "2σ/3σ" --> X["incident + read-only diagnosis<br/>(rollback only if a release broke it)"]
    X --> I
```

## Stage contract

| Stage | Trigger | Runs as | Can write | Artifact | Gate |
|---|---|---|---|---|---|
| ① Intake | issue opened; adapter dispatch | gh-aw agent (read-only), Copilot engine | issue body/title, labels, one comment (safe outputs) | intent in the issue | **G1**: product owner applies `intent:accepted` |
| ② Design | `intent:accepted` by a write-access user; `/revise` on the PR | gh-aw agent + skills | one PR (`docs/changes/**`), comments | `intent.md`, `spec.md`, `plan.md` | **G2**: product owner + tech lead (CODEOWNERS), merge |
| Hand-off | push to main touching `plan.md` | Actions (no model) | build task issue, sub-issue link, lock | build task | Tech lead's **Assign to Copilot** click |
| ③ Build | assignment | Copilot cloud agent (`implementer`) | its own `copilot/*` branch and PR | code + tests + PR evidence | none (draft until a human marks it ready) |
| ④ Review | PR events (after "Approve and run workflows") | CI, CodeQL, Copilot code review, gh-aw compliance reviewer | checks, review comments (`COMMENT` only) | findings, check results | **G3**: code owner other than the requester |
| ⑤ Deploy | push to main (`src/**`) | Actions + OIDC deployer identity (no model) | Azure: new revision, traffic | revision, Deployment record, evidence pack | **G4**: `production` environment reviewers |
| ⑥ Maintain | every 15 min; dispatch | Actions + OIDC monitor identity (read-only); gh-aw diagnosis | incident issue; dispatch diagnose or rollback | incident intent | triage = **G1** again |

## Principles
1. **Merge = approval = trigger.** Stages chain through human events and merges, not through an orchestrator. Events made with `GITHUB_TOKEN` don't start workflows, so bot-created issues are chained explicitly with `workflow_dispatch`.
2. **Untrusted text never reaches a write-capable agent before a human gate.**
   - Only the read-only intake agent reads raw tickets.
   - The design agent starts after a product owner accepts the intent.
   - The build agent reads a bot-written, locked task that points at a merged plan.
   - All triggers are restricted to write-access roles.
3. **Advisory and deterministic, always paired.**
   - Advisory: skills, instructions, custom agents.
   - Deterministic: CODEOWNERS, rulesets, required checks (`test-integrity`, `plan-conformance`), hooks, safe outputs, environments, OIDC.
4. **The repository is the audit trail.** The change folder, PRs, reviews, checks, deployment records and incident issues are linked from each intent's **journey card**. Every release produces an **evidence pack**.
5. **Nothing always on.** No servers, bots or webhooks to operate. Intake adapters are a form, an MCP tool call, a Teams app, a Jira automation rule, and a scheduled sync.

## Identities and secrets

```mermaid
flowchart TB
    subgraph GitHub
      H1[Humans: requester · product owner · tech lead<br/>code owner · release manager]
      AW[gh-aw agents<br/>github-actions bot, copilot-requests]
      CA[Copilot cloud agent<br/>Copilot identity]
      GA[GitHub Actions jobs]
    end
    subgraph Azure["Azure (no stored secrets)"]
      DEP[id-deployer<br/>OIDC: environment candidate · production · rollback<br/>AcrPush + RG Contributor]
      MONI[id-monitor<br/>OIDC: ref main<br/>Log Analytics Reader + Monitoring Reader]
      APP[id-app<br/>AcrPull]
    end
    GA -- "deploy.yml / rollback.yml" --> DEP
    GA -- "monitor.yml" --> MONI
    APP --> ACR[(ACR)]
    CA -.-> NONE["Agents: no Azure credentials"]
    AW -.-> NONE
```

- **Agents never hold Azure credentials.** The deployer identity is reachable only from jobs in the `candidate`, `production` and `rollback` environments; GitHub's immutable OIDC subjects bind it to this repository's IDs.
- **The monitor's identity can only read telemetry.** Detection never holds deployment rights. Rollback is a separate workflow that uses its own environment.
- **Secrets in the whole kit:** none required. Optional ones are `ADO_PAT` (Azure Boards, if your org isn't Entra-backed), the Jira-side PAT (stored in Jira, not GitHub), and `COPILOT_GITHUB_TOKEN` (only when the org can't bill Copilot CLI to the organization).

## Build-stage options
| Option | How | When to choose |
|---|---|---|
| **Human-dispatched cloud agent** (this kit's default) | `handoff.yml` opens a locked build task; a tech lead assigns Copilot with the `implementer` agent | The click is a visible delegation decision; works in public and private repositories; no PAT |
| Copilot Automation | A shared automation in the repository's Copilot settings assigns build tasks labelled `sdlc:build-task` | Private/internal org repositories that want L3+ without clicks. Not stored in git; manage it as config |
| gh-aw build workflow | A `build.md` agentic workflow with `create-pull-request` on the hand-off event | Fully as-code and Actions-hosted. The agent runs in Actions rather than the Copilot sandbox |

## Autonomy dial and profiles
- `SDLC_AUTONOMY` (1–4) turns the adoption ladder into configuration. L1 drafts only, L2 delegates low-risk changes, L3 delegates all plans, and L4 closes the loop (monitor diagnosis and rollback). See [adoption.md](adoption.md).
- `SDLC_PROFILE`, either `standard` or `regulated`, changes the gates (see [governance.md](governance.md#profiles)).
- `SDLC_ENABLED=false` stops every stage, the **kill switch**.

## Repository map
```
AGENTS.md  REVIEW.md                 agent context and review policy
.github/agents/  skills/  instructions/  prompts/  hooks/    agent configuration
.github/workflows/*.md (+ .lock.yml) gh-aw stages: intake, design, revise, review, diagnose
.github/workflows/*.yml              ci, deploy, rollback, handoff, change-record, monitor, inject-fault, ado-sync, agent-evals, sdlc-metrics
.github/rulesets/  CODEOWNERS  labels.yml   controls as code (applied by scripts/bootstrap.ps1)
docs/changes/<n>-<slug>/             the artifact chain
src/ tests/  Dockerfile              the claims-status demo app
infra/main.bicep                     Azure: ACA, ACR, App Insights, identities, federated credentials
ops/bands.yaml  ops/monitor/         control bands, detector (+tests), monitor, traffic generator
scripts/                             bootstrap, provision-azure, doctor, reset-demo, release/aca.sh, sdlc/*.py
evals/                               agent eval tasks and runner
adapters/                            MCP, Teams, Jira, Azure Boards guides
```
