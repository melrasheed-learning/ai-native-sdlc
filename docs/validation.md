# Validation record

What we ran against live services, what it proved, and what is still waiting. Last updated 28 November 2026.

## Environment
| | |
|---|---|
| GitHub | Org `melrasheed-learning` on GitHub Enterprise Cloud with Copilot Enterprise. This repository is public. gh-aw v1.2.2; Copilot CLI 1.0.107 |
| Azure | Visual Studio Enterprise subscription, resource group `rg-ai-native-sdlc`, Sweden Central. It holds Container Apps, Container Registry, Log Analytics and Application Insights, plus three user-assigned identities that sign in with OIDC |
| App | <https://ca-claims-syvsnm6ogubag.yellowflower-4be08ca9.swedencentral.azurecontainerapps.io> |

## Proven live
| Stage | What we showed | Evidence |
|---|---|---|
| Intake: issue form | The form produces an intent in the canonical template, labelled `intent` and `src:form`. The change record posts the journey card. | [#3](https://github.com/melrasheed-learning/ai-native-sdlc/issues/3) · Change record [run](https://github.com/melrasheed-learning/ai-native-sdlc/actions/runs/46180026720) |
| Intake: Copilot CLI + GitHub MCP | A one-paragraph request became an intent filed **as the signed-in user** through `issue_write`, labelled `src:mcp`. The agent applied the data-classification constraints and carried the open questions forward. It took 30 seconds and 6.8 AI credits. | [#7](https://github.com/melrasheed-learning/ai-native-sdlc/issues/7) · [adapters/mcp](../adapters/mcp/README.md#copilot-cli) |
| Kill switch | With `SDLC_ENABLED=false`, the intake, design and change-record workflows for #7 were all skipped. We then switched it back on. | Intake [run](https://github.com/melrasheed-learning/ai-native-sdlc/actions/runs/46183676948) (skipped) |
| Design prompt | Run locally with Copilot CLI on #3, the design stage's prompt wrote intent, spec and plan files that pass the template and `plan-conformance` checks. It took about 3 minutes and 24 AI credits. | [Example output](examples/design-dry-run/README.md) |
| CI | `build-test`, `scripts-test`, `test-integrity`, `plan-conformance` and `dependency-review` are green on every push. CodeQL default setup is green. | CI [run](https://github.com/melrasheed-learning/ai-native-sdlc/actions/runs/46183019181) |
| Deploy and Gate 4 | The image was built once and attested. A candidate revision ran at 0% traffic on its own URL and passed the smoke tests. After the Gate 4 approval on `production`, traffic shifted and release `d6f87c5` went live. Total time: 3 min 45 s. | Deploy [run](https://github.com/melrasheed-learning/ai-native-sdlc/actions/runs/46179630819) |
| Production | `/healthz` 200 · `/version` `d6f87c5` · `C-1001` 200 · `C-9999` 404 · `LC-2001` **500**: the planted defect, by design | `curl` |
| Maintain: detection | A partner burst (240 requests, 37.5% of them 5xx) breached 3σ. The monitor (deterministic, read-only OIDC identity, KQL) opened incident intent #6. The incident shows the failing route, sample `LC-` URLs, the `NullReferenceException` at `ClaimStatusEndpoints.cs:48`, and the rollback verdict. | Monitor [run](https://github.com/melrasheed-learning/ai-native-sdlc/actions/runs/46180969087) · [#6](https://github.com/melrasheed-learning/ai-native-sdlc/issues/6) |
| Maintain: dedupe | The next scheduled run saw the same breach, matched #6 by its fingerprint and stayed quiet inside the cooldown. | Monitor [run](https://github.com/melrasheed-learning/ai-native-sdlc/actions/runs/46181924169) |
| Demo Act 6 in Actions | `Inject traffic (demo)` sent a partner burst from a GitHub runner and dispatched the monitor. The monitor waited 5 minutes for ingestion, detected 3σ again and deduplicated against #6. | Inject [run](https://github.com/melrasheed-learning/ai-native-sdlc/actions/runs/46183939880) · Monitor [run](https://github.com/melrasheed-learning/ai-native-sdlc/actions/runs/46184128308) |
| Maintain: rollback rule | The rule compares the exact failing request paths across releases. Here no other release had served them, so the verdict is "fix forward". | `ops/monitor/test_monitor.py` · live KQL check |
| Metrics | The scorecard is built from GitHub data only: intents by source, deployment frequency, incidents and change failure rate. | Metrics [run](https://github.com/melrasheed-learning/ai-native-sdlc/actions/runs/46183794131) · [#8](https://github.com/melrasheed-learning/ai-native-sdlc/issues/8) |
| Controls | Teams and CODEOWNERS; 23 labels; environments `candidate`, `production` (reviewers: `release-managers`) and `rollback`; a read-only `GITHUB_TOKEN`; secret scanning with push protection; CodeQL; Dependabot (2 PRs) | `pwsh scripts/doctor.ps1` |

## What the runs changed
Running against live services found three problems that unit tests would not have found:
1. **Rollback evidence.**
   - The first rule judged a release by its whole route. Once a second release exists, the previous release has served `C-` claims on that route cleanly. A burst of `LC-` traffic would then have looked like a regression, and at L4 the monitor would have rolled back a release that didn't cause the defect.
   - The rule now compares the same failing requests and needs at least 5 earlier requests as evidence.
2. **Design scope.**
   - The first design run found the planted defect and folded its fix into the feature: 7 files and a 17 KB spec. Gate 2 reviewers would have approved an unrelated change, and the closed-loop demo would have lost its incident.
   - The prompt now says *"Stay inside the intent"*. The second run listed the defect as a candidate follow-up intent, planned 5 files, and cost 20% fewer credits.
3. **MCP intake from Copilot CLI.**
   - The CLI's built-in GitHub MCP server exposes a read-only subset by default. A custom agent's explicitly listed `github/issue_write` isn't exposed in the CLI.
   - The adapter guide now documents the command we validated, and the agent remains the VS Code path.

Earlier findings, such as OIDC immutable subjects, Container Apps traffic pinning and telemetry role names, are in [troubleshooting](troubleshooting.md).

## Waiting on owner actions
| Not yet proven live | Blocked by | Action |
|---|---|---|
| gh-aw stages in Actions: intake, design, `/revise`, compliance review, diagnosis; agent evals | Org policy. The intake [run](https://github.com/melrasheed-learning/ai-native-sdlc/actions/runs/46180026879) failed with `models fetch returned 403`, and gh-aw filed #4 and #5 | Org settings → Copilot → Policies: enable **Copilot CLI** and **Allow use of Copilot CLI billed to the organization** |
| The design pull request | Org setting: Actions may not create pull requests | Org settings → Actions → General → **Allow GitHub Actions to create and approve pull requests** |
| Gate 3 separation of duties; the `main` ruleset (code-owner review, required checks, Copilot review) | A second human approver. With one maintainer, the ruleset would block every merge, so it is not applied yet | `pwsh scripts/bootstrap.ps1 -SecondApprover <login>` |
| Copilot cloud agent build, **Approve and run**, Copilot code review, the `@copilot` fix loop | The two items above, then a person to assign Copilot | Acts 2–4 of the [demo script](demo-script.md) |
| Diagnosis at 2σ and 3σ | Autonomy is L3 while inference is blocked | `gh variable set SDLC_AUTONOMY --body 4` |
| Azure Boards sync | `dev.azure.com/melrasheed` returned 403 for this Entra identity | Add an `ADO_PAT` secret and the `ADO_ORG` and `ADO_PROJECT` variables |
| Teams, Jira, Microsoft 365 Copilot intake | Not connected, by design: built and documented | [adapters/](../adapters) |
| `rollback.yml` | Not triggered yet. Its Container Apps commands were rehearsed on the live app | Runs at L4 when a release breaks requests that an earlier release served cleanly, or manually |

## Finish the end-to-end run
1. Change the two org settings above.
2. Run `pwsh scripts/bootstrap.ps1 -SecondApprover <login>`. This adds the approver to `developers` and `release-managers`, turns on prevent self-review, and applies the ruleset.
3. Run `gh variable set SDLC_AUTONOMY --body 4`, then `pwsh scripts/doctor.ps1`. Every check should be green.
4. Re-run intake on the waiting intents with `gh workflow run intake.lock.yml -f issue_number=3`, then do the same for 7. Close #4 and #5, which gh-aw filed for the blocked run.
5. Follow the [demo script](demo-script.md) from Act 1, Gate 1 onwards.

## Deviations from the plan
- **Azure subscription.** Azure runs in a Visual Studio Enterprise subscription, not the MCAPS sandbox, because it was the only subscription available to this sign-in.
- **Gate 4 for the bootstrap release.** The operator approved it in single-operator mode, with an explicit comment, because no second approver existed yet. The production environment has prevent self-review off until `-SecondApprover` is used.
- **Design stage evidence.** It comes from running the same prompt through Copilot CLI, not from gh-aw in Actions. The safe-output path (pull request, comment) runs once the org policy is on.
