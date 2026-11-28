# Setup

About 45 minutes from template to a deployed, gated loop. You need: a GitHub organization with Copilot Business or Enterprise, an Azure subscription where you can create a resource group and role assignments, and these local tools: `gh` with `gh extension install github/gh-aw`, `az`, `pwsh` 7, the .NET 10 SDK and Python 3.

## 1. Create your repository
Create a repository from this template in your organization: `gh repo create <org>/<name> --template melrasheed-learning/ai-native-sdlc --public`. Clone it.
- Replace `melrasheed-learning` in `.github/CODEOWNERS` with your organization.
- **Public or private?** Public repositories get environment reviewers and GitHub Advanced Security on any plan. Private repositories need GitHub Enterprise for environment reviewers, and a GHAS licence.

## 2. Organization settings (owner, once)
These have no API with standard tokens; click them in the UI:
1. **Copilot → Policies:** enable *Copilot cloud agent* for the repository, enable *Copilot CLI*, and **"Allow use of Copilot CLI billed to the organization"**. This lets gh-aw use `copilot-requests: write`, with no PAT.
2. **Actions → General → Workflow permissions:** **"Allow GitHub Actions to create and approve pull requests"**. The design agent opens PRs this way; CODEOWNERS still requires human approval.
3. **Copilot → Code review:** keep "Copilot can approve pull requests" **off**.

## 3. Azure
```powershell
az login
pwsh scripts/provision-azure.ps1 -Location swedencentral -ResourceGroup rg-ai-native-sdlc
```
This deploys `infra/main.bicep` (Container Apps, ACR, App Insights, three managed identities with OIDC federated credentials) and stores the outputs as **GitHub variables**. No secrets are created. It takes 5–8 minutes and costs about $10–15 per month at idle.

## 4. GitHub controls
```powershell
pwsh scripts/bootstrap.ps1 -SecondApprover <login-of-an-independent-approver>     # add -Profile regulated for banks/government
pwsh scripts/doctor.ps1
```
Bootstrap creates the teams, labels, security settings, environments (`candidate`, `production` with prevent self-review, `rollback`), the `main` ruleset (code owners, required checks, CodeQL, Copilot review) and the loop variables. **Run it before the first deploy**: a workflow that references a missing environment creates it unprotected. Use `-SkipRulesets` while you are still pushing kit changes straight to `main`.

## 5. First release
Run **Deploy** from the Actions tab (`workflow_dispatch`).
1. It builds the image and stages a 0% candidate, which you can browse at the candidate URL in the run.
2. It waits for **Gate 4**: approve it as the second approver.
3. Production traffic shifts, the smoke tests run, and the release is recorded.

## 6. Connect intake channels (optional)
- **MCP clients** (VS Code, CLI, Microsoft 365 Copilot, Copilot Studio): [`adapters/mcp`](../adapters/mcp/README.md)
- **Microsoft Teams:** [`adapters/teams`](../adapters/teams/README.md)
- **Jira Cloud:** [`adapters/jira`](../adapters/jira/README.md)
- **Azure Boards:** set `ADO_ORG`, `ADO_PROJECT`, and `ADO_PAT` or `ADO_CLIENT_ID`; see [`adapters/azure-boards`](../adapters/azure-boards/README.md).

## 7. Try the loop
Open an issue with the **Intent** form, then follow [the demo script](demo-script.md) from Act 1.

## Changing the agents' behaviour
- **`AGENTS.md`, skills, `REVIEW.md`, custom agents:** edit them in a PR. CODEOWNERS routes the change to `ai-governance`, and `agent-evals.yml` regression-tests it.
- **gh-aw stage prompts (`.github/workflows/*.md`):** edit the Markdown, then run `gh aw compile` and commit **both** the `.md` and the `.lock.yml`.
- **Control bands (`ops/bands.yaml`):** reviewed by `platform`. The detector is unit-tested (`python -m pytest`).
