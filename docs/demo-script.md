# Demo script: the AI-native SDLC loop, end to end

**Audience:** engineering leaders, platform and security teams, auditors.
**Length:** 35 minutes (full) or 15 minutes (short, marked ★).
**Style:** "cooking show". One change runs live; a pre-baked twin waits at every stage, so any slow step can be swapped for a finished one without losing the story.

## Before the audience arrives (T−30 min)
1. `pwsh scripts/reset-demo.ps1`: kill switch on, autonomy L4, and a normal-traffic baseline.
2. `pwsh scripts/doctor.ps1`: every check green.
3. **Pre-bake a twin** of the live change, so every stage has a finished example:
   - open an intent and accept it, and let the design PR open;
   - approve and merge the design PR, then assign the build task to Copilot;
   - leave the build PR open, ready for Gate 3.
4. Open these browser tabs:
   - the Issues list (filter `label:intent`);
   - the Actions tab;
   - the app's URL (`CONTAINER_APP_FQDN`);
   - the `production` environment's deployments page;
   - VS Code with Copilot Chat;
   - Teams with the `@GitHub` app;
   - Azure Boards with a work item ready to tag `ai-sdlc`.
5. Sign in to a second browser profile as the **independent approver** (code owner and release manager).

## Act 0: The loop on one slide (2 min) ★
> "Code is no longer the bottleneck; the steps around it are. Everything you'll see runs on GitHub and Azure. No servers, no orchestrator, nothing always-on. Agents work between four human gates, and every gate is enforced by GitHub, not by trust."

Show the README diagram. Name the four gates and who owns each.

## Act 1: Intake from anywhere (6 min) ★
1. **VS Code (MCP):** run `/intent` and describe the problem: "Customers phone us to ask where their claim is. The portal shows a status word, but not what happens next or when." The agent interviews, drafts, and files the issue. *Point out: no git, no form. The requester is a person, and their identity is on the issue.*
2. **Teams:** `@GitHub create an issue in <repo>` with a one-liner. **Azure Boards:** tag a work item `ai-sdlc`, then run **Azure Boards sync**. Show the AB# link and the comment written back.
3. Open the first issue. The **intake agent** has:
   - restructured it into the intent template, keeping the original text verbatim;
   - labelled the source and the risk;
   - asked analyst questions.
   *"Untrusted text only ever reaches a read-only agent."*
4. As the product owner, answer one question in a comment and add **`intent:accepted`**. That is **Gate 1**.

## Act 2: Design (5 min) ★
1. The **design agent** opens a PR with `docs/changes/<n>-<slug>/intent.md`, `spec.md` and `plan.md`.
2. Show:
   - numbered requirements;
   - **Areas of concern** raised by skills, such as data classification ("no new PII") and accessibility;
   - `plan.md` → **Files that change** and **Proof**.

   The agent may also flag the existing migrated-claims defect as a candidate follow-up intent: the design prompt keeps unrelated fixes out of scope. As product owner, defer it: *"Not this change. If it matters, production will tell us."* Act 6 shows that it does.
3. Comment `/revise Make the expected date optional when unknown, and say what the page shows`. The agent pushes an update (or show the twin's revision).
4. Approve as product owner and tech lead (CODEOWNERS), then merge. That is **Gate 2**. Within seconds, `handoff.yml` opens a **locked build task**.

## Act 3: Build (5 min)
1. On the build task: **Assign to Copilot** → select the **implementer** agent. *"This click is the delegation decision."*
2. Open the agent session log:
   - it writes the tests first (they fail), then implements;
   - the **verifier** pass;
   - a **hook denying** an edit under `.github/`, if it occurs (or show the twin's log).
3. Copilot opens a draft PR that links the plan, the intent and the build task. *Use the twin's build PR if the live one is still running.*

## Act 4: Review (6 min) ★
1. CI didn't start by itself, because agent PRs need a human to click **Approve and run workflows**.
2. Show the checks:
   - `build-test`;
   - **`test-integrity`**: "an agent can't weaken the tests on the code it's fixing";
   - **`plan-conformance`**: "the diff matches the approved plan";
   - CodeQL and dependency review.
3. Show the two AI review layers:
   - **Copilot code review** (`REVIEW.md`: passes, severities, nit cap);
   - the **compliance reviewer**'s table (FR-n → implemented → test).
4. Try to approve as the person who assigned Copilot. **GitHub refuses.** Switch to the second profile and approve. That is **Gate 3**. Merge.

## Act 5: Deploy (4 min) ★
1. **Deploy** runs: the image is built and attested, and a new revision is staged at **0% traffic** as `candidate`. Open the candidate URL and show the new "next step / expected date".
2. The release manager (who did not merge) approves `production`. That is **Gate 4**, with prevent self-review on.
3. Traffic shifts, the smoke tests pass, and the intent **closes itself**. Open the **journey card**: intent → G1 → design PR → build PR (checks, approvers) → release (approver, revision). Download the **evidence pack** from the run.

## Act 6: Close the loop (6 min) ★
1. Run **Inject traffic (demo)** with `partner-burst`. A partner integration bulk-checks claims, including ones migrated from the legacy platform.
2. About five minutes later the **monitor** runs. It is deterministic: no model in detection. It reports **tier 3** (a point beyond 3σ) and opens an **incident intent** with evidence:
   - the failing route;
   - sample URLs, all `LC-…`;
   - `NullReferenceException at ClaimStatusResponse.From`;
   - the release in the window.
3. **Rollback route: not eligible.** The rule rolls back only when an earlier release served *the same failing requests* cleanly. No release ever served these migrated-claim requests cleanly, so: fix forward. *"Rolling back would not help, and the rule says why. Comparing the same requests, not the whole route, stops a new traffic mix from looking like a bad release."*
4. The read-only **incident-analyst** rewrites the issue as an intent: migrated claims have no handler, and the code assumes one. **We're back at Gate 1.** The loop is closed.
5. Optional: show the twin incident's fix PR, and the **new eval** added for this incident class.

## Act 7: Govern (3 min)
- **Scorecard issue:** time to Gate 1, intent survival, first-pass CI, review time, deployment frequency, change failure rate, time to restore.
- **Autonomy dial:** `SDLC_AUTONOMY` from 1 to 4.
- **Kill switch:** `SDLC_ENABLED=false`.
- **Profiles:** standard or regulated.
- `doctor.ps1`.
- Close with the top three [FAQ](faq.md) objections: hijacked tickets, separation of duties, regulators.

## Fallbacks
| If… | Then… |
|---|---|
| An agent run is slow | Narrate the run's live log, then switch to the twin's finished artifact |
| CodeQL or another check is pending | Show the twin's green PR |
| Copilot isn't available in the tenant | Show the twin's session log; the gh-aw stages keep the story intact |
| Telemetry ingestion is slow | Show the twin incident; re-run the monitor with `wait_minutes=5` |

## After the demo
`pwsh scripts/reset-demo.ps1 -Since "<demo start time>"` closes the demo intents, incidents, build tasks and design PRs created since that time. It never deletes anything.
