# Intake from Azure Boards

Azure Boards remains where work is planned and tracked. Tagged work items flow into the loop as intents, and progress flows back through `AB#` links.

## How it works
1. Tag a work item **`ai-sdlc`** (any type: User Story, Bug, Issue or Task).
2. `.github/workflows/ado-sync.yml` runs every 30 minutes, or on demand from the Actions tab. It finds tagged items that aren't synced yet and, for each one:
   - creates the canonical intent issue, labelled `intent` and `src:azure-boards`, with **`AB#<id>`** in the body;
   - writes back to the work item: the tag `ai-sdlc-synced`, a hyperlink to the issue, and a comment;
   - dispatches the intake agent for the new issue (issues created by the workflow token can't trigger workflows themselves).
3. The design PR and the build task carry `AB#<id>`, and the build PR uses `Fixes AB#<id>`. With the **Azure Boards app** connected, the work item shows the linked issue, PRs and commits, and moves to *Done* when the PR merges.

Azure DevOps service hooks can't shape the request body that the GitHub API needs. Pulling on a schedule is the simplest adapter that needs no middleware. If you want near-real-time, add a Logic App that calls `workflow_dispatch` on `ado-sync.yml`.

## Configure (once)
| Setting | Where | Value |
|---|---|---|
| `ADO_ORG` | repository variable | your organization, for example `melrasheed` |
| `ADO_PROJECT` | repository variable | for example `Agentic SDLC` |
| `ADO_TAG` | repository variable (optional) | default `ai-sdlc` |
| **Auth option A (no secret):** `ADO_CLIENT_ID` | repository variable | a user-assigned identity with a federated credential for `repo:<owner>@<id>/<repo>@<id>:ref:refs/heads/main`, added to the Azure DevOps org as a user (Basic) with *Contributor* on the project. Requires the Azure DevOps org to be connected to the same Entra tenant. |
| **Auth option B:** `ADO_PAT` | repository **secret** | PAT with *Work Items: Read & write* on the project only, 90-day expiry |

Then connect the **Azure Boards app for GitHub** (Project settings → GitHub connections → add `melrasheed-learning/ai-native-sdlc`) so `AB#` mentions become links.

## Fast lane
Azure Boards' native **"Send to Copilot"** (GA) hands a work item to the Copilot cloud agent, which opens a draft PR directly. Gates 3 and 4 still apply. Gates 1 and 2 are skipped, so reserve it for standard, low-risk changes.

## Controls
- Untrusted work-item text reaches only the read-only intake agent. A product owner's `intent:accepted` starts design.
- Option A has no long-lived secret. Option B's PAT is limited to work items in one project.
- The write-back makes Azure Boards and GitHub point at each other: one source of truth per artifact, with linkage in both directions.
