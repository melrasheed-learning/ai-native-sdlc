# Review instructions

Copilot code review, the gh-aw compliance reviewer and human reviewers all follow this file. Review findings never approve or block on their own. Branch protection requires a human code owner (Gate 3), who uses these findings to judge intent and risk.

## Passes
Run three passes and tag each finding with its pass:
- **Bugs**: logic errors, broken edge cases (null, empty, unknown IDs, legacy data), subtle regressions, missing tests for new behavior.
- **Security**: injection and validation gaps, authentication gaps, error responses that leak detail, PII in logs, telemetry or responses (`.github/skills/secure-api`, `.github/skills/data-classification`).
- **Compliance**: the change matches `docs/changes/<n>-<slug>/spec.md` and `plan.md`, and follows `AGENTS.md`, `api-design` and `accessibility`. Unplanned files, missing **Proof** tests, and features nobody asked for are findings.

## What Important means here
Reserve **Important** for findings that would break behavior, leak data, or breach a policy or the approved plan. Style and naming are **Nits**.

## Cap the nits
Report at most five nits per review, and summarize the rest as a count.

## Do not report
- Generated files: `.github/workflows/*.lock.yml`, `**/obj/**`, `**/bin/**`.
- Anything CI already enforces: formatting (`dotnet format`), warnings-as-errors, deleted or skipped tests (`test-integrity`), plan file coverage (`plan-conformance`).

## When a mistake repeats
If you flag the same mistake for the second time across PRs, say so, and propose the one-line correction for `AGENTS.md` ("Things agents get wrong here"). Also flag when a change makes `AGENTS.md` out of date.
