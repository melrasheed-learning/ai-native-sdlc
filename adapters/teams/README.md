# Intake from Microsoft Teams (`@GitHub`)

The GitHub app for Microsoft Teams (generally available since November 2026) can create issues, start Copilot sessions, and open pull requests from a channel or chat. In this kit it is an intake channel, and an optional fast lane.

## Set up (once)
1. A Teams admin allows the **GitHub** app. Install it in the team, or in the incident channel.
2. In the channel, run `@GitHub signin`, then `@GitHub subscribe melrasheed-learning/ai-native-sdlc issues pulls deployments`. The channel now sees intents, PRs and releases.
3. Every person who files an intent needs write access to the repository. Fast-lane sessions also need a Copilot seat.

## Full loop (recommended)
In the channel:
```
@GitHub create an issue in melrasheed-learning/ai-native-sdlc
title: [Intent] Partners can't see claim status for migrated claims
body: <the problem in your own words>
```
The issue is created as you. The intake agent adds `src:teams` (or `src:other`), reshapes the body into the intent template, and asks its clarifying questions. A product owner accepts it (Gate 1), and the loop continues. The channel subscription posts the design PR, build PR and release back into the thread, so **the channel becomes part of the audit trail** (the playbook's "Claude on call" pattern).

## Fast lane (small, well-bounded fixes)
`@GitHub ask Copilot to fix <problem> in melrasheed-learning/ai-native-sdlc` starts a Copilot cloud agent session. That session opens a **draft PR directly**, with no intent, spec or plan:
- **Still enforced:** CI, test-integrity, CodeQL, Copilot code review, the compliance reviewer (which reports "no approved plan"), code-owner approval (Gate 3), and the production gate (Gate 4). PRs started from a shared channel need one extra approval.
- **Skipped:** Gates 1 and 2. Use the fast lane only for changes your policy classes as standard or low-risk. The regulated profile sets `SDLC_REQUIRE_PLAN=true`, so `plan-conformance` fails PRs without a plan.

## Incidents in the channel
At tier 3, the monitor opens an incident intent. The channel subscription announces it, on-call discusses it in the thread, and the diagnosis and its decision stay linked to the issue.
