# Example: what the design agent produces

These three files are the unedited output of the design stage's prompt ([`design.md`](../../../.github/workflows/design.md)) for intent [#3](https://github.com/melrasheed-learning/ai-native-sdlc/issues/3):
- [`intent.md`](intent.md)
- [`spec.md`](spec.md)
- [`plan.md`](plan.md)

We ran the prompt locally with Copilot CLI 1.0.107 on 28 November 2026 because gh-aw inference in Actions was still waiting for an org policy (see [validation](../../validation.md)). The run cost 24.3 AI credits and took about 3 minutes. An administrator policy selected the model (`gpt-6.1-sol`). In the real loop, the same prompt runs in GitHub Actions and opens these files as one pull request for Gate 2.

## What to look for
- **It passes the template checks.** Every template section is present, and `plan-conformance` recognises the five exact paths under **Files that change**.
- **Skills act as binding policy.**
  - `secure-api`, `data-classification`, `api-design` and `accessibility` shape the requirements.
  - The spec records which skills it applied.
- **The concerns are honest.**
  - The demo app has no authentication or claim-ownership check (secure-api #4–5).
  - The expected date has no authoritative source yet.
  - Loss-adjuster access is undecided.
  - The legacy null-handler defect exists, and the spec doesn't fix it.

  Each concern has an owner and a proposed resolution.
- **It stays in scope.** The plan leaves that defect out and lists it as a candidate follow-up intent. Our first run, before the prompt said *"Stay inside the intent"*, folded the fix into the feature: 7 files and a 17 KB spec instead of 5 files and 11.6 KB.
- **Tests come first, and the proof is traceable.** Every proposed test maps to FR numbers, and the plan includes a rollback.

At Gate 2, a product owner would answer concerns 1–4 (or defer them with `/revise`) before approving. Acceptance of #3 was simulated for this run, and the intent says so.
