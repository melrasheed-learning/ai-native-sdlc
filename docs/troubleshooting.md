# Troubleshooting

Every entry below was hit while building and validating this kit. Run `pwsh scripts/doctor.ps1` first; it detects most of them.

## gh-aw (agentic workflows)

| Symptom | Cause | Fix |
|---|---|---|
| Agent job fails with `models fetch returned 403` and `catalog_unavailable … refusing to start Copilot` | The Actions token has no Copilot access: `copilot-requests: write` needs the org policy | Org → Copilot → Policies: enable **Copilot CLI** and **"Allow use of Copilot CLI billed to the organization"**. Or set a `COPILOT_GITHUB_TOKEN` fine-grained PAT (Copilot Requests: read), which gh-aw ignores while `copilot-requests: write` is set |
| The design stage pushes a branch but opens no PR | Org or repo setting blocks Actions from creating PRs | Org → Actions → General → "Allow GitHub Actions to create and approve pull requests", then re-run `bootstrap.ps1` |
| Edits to `.github/workflows/*.md` have no effect | The `.lock.yml` is what runs | `gh aw compile`, then commit both files |
| Intake doesn't run for issues created by Azure Boards sync or the monitor | Events created with `GITHUB_TOKEN` don't trigger workflows | The adapters dispatch `intake.lock.yml` explicitly (`workflow_dispatch`) |
| Intake doesn't run for an issue opened by an outside contributor | `roles: [admin, maintainer, write]` (default) | Intended. To accept public tickets, set `roles: all` and keep threat detection on |

## Copilot cloud agent

| Symptom | Cause | Fix |
|---|---|---|
| CI doesn't start on Copilot's PR | "Require approval for workflow runs" (default on) | Click **Approve and run workflows** on the PR. It's a deliberate human gate |
| You can't approve Copilot's PR | The person who assigned Copilot counts as a co-author | Another code owner approves (Gate 3). Use `bootstrap.ps1 -SecondApprover` |
| Copilot changed a file the plan didn't list, and `plan-conformance` fails | Unrecorded deviation | Ask `@copilot` to update `plan.md` with a `Deviation:` note, or split the change |
| Re-assigning Copilot does nothing | An already-assigned issue is a no-op | Unassign, then assign again, or comment `@copilot` on its PR |

## Rulesets and checks

| Symptom | Cause | Fix |
|---|---|---|
| Required check stuck on "Waiting for status to be reported" | The check's workflow didn't run (path filter) or the job name changed | Required checks must always report. CI has no workflow-level path filters and skips steps instead. Keep job names identical to the ruleset contexts |
| Merge blocked by "Code scanning results" | CodeQL hasn't analysed the head commit | Wait for CodeQL default setup, or approve the workflow run for agent PRs |
| `test-integrity` fails on an intended test removal | Tests were deleted, reduced or skipped | A code owner adds `tests:change-approved`. It is audited in the PR timeline |

## Environments, OIDC and Azure

| Symptom | Cause | Fix |
|---|---|---|
| A deploy ran without approval | The environment didn't exist; a workflow referencing it auto-created it **unprotected** | Run `bootstrap.ps1` **before** the first deploy; `doctor.ps1` checks it |
| `AADSTS700213: No matching federated identity record` | The OIDC subject doesn't match | Repositories created after 2026-07-15 use **immutable subjects**: `repo:<owner>@<owner_id>/<repo>@<repo_id>:environment:<env>`. Check with `gh api repos/<o>/<r>/actions/oidc/customization/sub`, then re-run `provision-azure.ps1` |
| Production approver can't approve | Prevent self-review: they triggered the deployment (pushed or merged) | Someone else in `release-managers` approves. That's the separation of duties |
| New revision took 100% of traffic immediately | Traffic followed "latest revision" | `aca.sh stage` pins traffic to named revisions first; don't re-run the Bicep with `latestRevision: true` after go-live |
| Cost creeping up | Every active revision keeps a replica | `aca.sh promote` deactivates all but the live and previous revisions |
| Monitor finds no data | `AppRoleName` on Container Apps is the **Container App name**, and `AppVersion` is the **revision name** | `monitor.yml` passes `--role $CONTAINER_APP_NAME`. Allow 2–5 minutes for ingestion |
| `az monitor log-analytics query` prompts to install an extension and then fails | The query command is an extension | The monitor calls the Log Analytics REST API with `az rest` instead |

## Azure Boards, Jira, Teams

| Symptom | Cause | Fix |
|---|---|---|
| `403` from `dev.azure.com/<org>` with an Entra token | The Azure DevOps org isn't connected to that Entra tenant, or the identity isn't a member | Use an `ADO_PAT` secret (Work Items read & write), or add the managed identity as a user of an Entra-backed org |
| `AB#123` isn't a link | The Azure Boards app isn't connected to the repository | Project settings → GitHub connections → add the repository |
| The Jira rule gets `401` or `403` | Wrong or expired PAT, or the header isn't hidden | Fine-grained PAT with Issues read/write on one repository; Authorization header marked *Hidden* |
| `@GitHub` in Teams can't create the issue | The user isn't signed in or lacks write access | `@GitHub signin`; grant write access |
| Copilot CLI drafts the intent but says it has no issue-creation tool | The CLI's built-in GitHub MCP server exposes a read-only subset by default. With `--agent intake-analyst`, the agent's explicitly listed `github/issue_write` isn't exposed in the CLI even when enabled (Copilot CLI 1.0.107) | Start the CLI with `--add-github-mcp-tool issue_write --add-github-mcp-tool search_issues` and use the `capture-intent` skill with the default agent. See [adapters/mcp](../adapters/mcp/README.md#copilot-cli). The agent works in VS Code |

## Local scripts (Windows)

| Symptom | Cause | Fix |
|---|---|---|
| A PowerShell wrapper named `Gh` hangs | Function names are case-insensitive, so `gh` calls the wrapper recursively | Name wrappers distinctly (`Invoke-GhCli`) |
| `az rest` fails with "The system cannot find the path specified" | `az.cmd` passes the arguments through `cmd.exe`, which treats `\|` in KQL as a pipe | Pass the body as a file: `--body @query.json` |
| `UnicodeEncodeError: 'charmap'` | Windows console code page | The scripts force UTF-8; set `PYTHONIOENCODING=utf-8` for your own |
| Hook test fails with "Python was not found" | The Microsoft Store `python3` alias | The hook probes interpreters properly. Install Python, or disable the alias |

## Scheduled workflows
- Schedules run on the **default branch** only, can be delayed during busy periods, and run at most every 5 minutes.
- On public repositories, GitHub disables schedules after 60 days without activity. The monitor and the Azure Boards sync stop until you re-enable them in the Actions tab.
