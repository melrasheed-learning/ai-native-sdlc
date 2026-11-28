# AI-native SDLC on GitHub: a starter kit

**From any ticket to production and back, with GitHub Copilot, GitHub Agentic Workflows and Azure, and with humans at every gate that matters.**

This kit turns Anthropic's *AI-native SDLC playbook* into something you can run on the GitHub and Microsoft stack:
- intent → spec → plan → code → review → release → monitoring → new intent, as one loop;
- every stage commits an artifact the next stage reads;
- agents do the work between four human gates;
- every control is enforced by GitHub or Azure, not by trust.

It is deliberately small: one .NET service (claim status self-service, the playbook's own example) and the minimum controls needed to tell the whole story credibly.

```mermaid
flowchart LR
    A["Ticket from anywhere<br/>form · Copilot/MCP · Teams · Jira · Azure Boards · monitor"] --> B["① Intake agent<br/>(read-only)"]
    B --> G1{{"Gate 1<br/>PO accepts"}}
    G1 --> C["② Design agent<br/>intent + spec + plan PR"]
    C --> G2{{"Gate 2<br/>PO + TL approve"}}
    G2 --> D["③ Copilot cloud agent<br/>builds the plan, tests first"]
    D --> E["④ CI · CodeQL · test-integrity<br/>plan-conformance · AI reviews"]
    E --> G3{{"Gate 3<br/>code owner"}}
    G3 --> F["⑤ Blue/green on Azure<br/>candidate @0%"]
    F --> G4{{"Gate 4<br/>release manager"}}
    G4 --> H["⑥ Control-band monitor<br/>deterministic"]
    H -- "breach → incident intent" --> B
```

## What's in the box
| Area | What you get |
|---|---|
| **Intake** | Intent issue form; `/intent` prompt and `intake-analyst` agent for any MCP client; Teams, Jira (config only) and Azure Boards (sync with write-back) adapters; monitor-created incident intents |
| **Stage engine** | Read-only [GitHub Agentic Workflows](https://github.github.com/gh-aw/) for intake, design (`/revise`), compliance review and incident diagnosis; Copilot cloud agent for the build |
| **Agent configuration** | `AGENTS.md`, `REVIEW.md`, 7 custom agents, 5 skills with policy owners, path instructions, a `preToolUse` guardrail hook |
| **Deterministic controls** | CODEOWNERS per artifact; ruleset (code owners, last-push approval, required checks, CodeQL, Copilot review); `test-integrity`; `plan-conformance`; environments with prevent self-review; OIDC everywhere; kill switch; autonomy dial |
| **Delivery** | Azure Container Apps blue/green (candidate revision at 0% → smoke → Gate 4 → traffic shift), provenance attestation, a rehearsed rollback runbook |
| **Closing the loop** | `bands.yaml` + a unit-tested Western Electric detector over App Insights, a deterministic rollback rule, read-only diagnosis that writes the next intent |
| **Evidence** | A journey card on every intent; an evidence pack per release mapped to ISO 27001, DORA, PCI DSS and NCA ECC; an SDLC scorecard (playbook indicators + DORA) |
| **Pitch material** | [Playbook mapping](docs/playbook-mapping.md) · [Architecture](docs/architecture.md) · [Governance](docs/governance.md) · [FAQ](docs/faq.md) · [Adoption ladder](docs/adoption.md) · [Demo script](docs/demo-script.md) · [Deck](docs/deck/) · [Validation record](docs/validation.md) · [Example design output](docs/examples/design-dry-run/README.md) |

## Quickstart
```powershell
gh repo create <org>/<name> --template melrasheed-learning/ai-native-sdlc --public --clone
cd <name>
pwsh scripts/provision-azure.ps1 -Location swedencentral                # Azure + GitHub variables (no secrets)
pwsh scripts/bootstrap.ps1 -SecondApprover <independent-approver>       # teams, labels, rulesets, environments
pwsh scripts/doctor.ps1                                                 # preflight with fixes
```
There are three one-time organization settings (Copilot CLI billed to the org, Actions may open PRs, keep Copilot review approvals off). See [docs/setup.md](docs/setup.md).

## The four gates
| Gate | Who | Decision | Enforced by |
|---|---|---|---|
| 1 | Product owner | Accept the intent | `intent:accepted` label (write role; regulated profile: not the requester) |
| 2 | Product owner + tech lead | Approve spec and plan | CODEOWNERS + ruleset on the design PR |
| 3 | Code owner (not the requester) | Approve the change | Ruleset: code owners, last-push approval, checks, CodeQL |
| 4 | Release manager (not the deployer) | Ship it | `production` environment: required reviewers, prevent self-review |

## Status
Built on 28 November 2026 and validated against live services: a GitHub Enterprise Cloud org with Copilot Enterprise, gh-aw v1.2.2, .NET 10, and Azure Container Apps in Sweden Central.
- **Proven live:**
  - intake from the form, and from Copilot CLI over MCP;
  - CI;
  - blue/green deploy with Gate 4;
  - fault injection, and production monitoring that opens incident intents, with dedupe;
  - the kill switch;
  - the scorecard.
- **Waiting:** the agent stages in Actions need two org settings and a second approver.

[docs/validation.md](docs/validation.md) has the evidence and the remaining steps. [docs/demo-script.md](docs/demo-script.md) walks through the end-to-end run, and [docs/troubleshooting.md](docs/troubleshooting.md) lists everything we hit along the way.

MIT licensed. Not an official GitHub, Microsoft or Anthropic product.
