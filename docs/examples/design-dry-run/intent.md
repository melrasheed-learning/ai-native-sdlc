# Intent: Customers can't see what happens next with their claim
Author: melrasheed (team not recorded) · Source: form · External ID: none · Status: accepted

Source: [issue #3](https://github.com/melrasheed-learning/ai-native-sdlc/issues/3).
Acceptance is simulated for this dry run at the requester's direction. The live issue has labels `intent` and `src:form`, not `intent:accepted`; its only comment is the journey card, still awaiting Gate 1. No product-owner corrections or answers were present.

## Problem
Customers phone the contact center to ask where their claim is. Handlers spend roughly a third of call time on status-only queries. The portal only shows a status word and the team, so people still call to ask "what happens next and when?".

## Proposed outcome
Customers see claim status, next step and expected date in the portal.

## Affected users and systems
Claims handlers, portal team, claims-core API.

## Constraints
No new PII in the portal session. Existing authentication only.

Policy annotation: status descriptions and team names are Public; claim references, stages and dates are Internal; policy-holder details are Personal (PII). Sensitive data is not part of this request.

## Open questions
Do third-party loss adjusters need access too?
