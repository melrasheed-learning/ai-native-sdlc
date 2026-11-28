# Spec: Customers can't see what happens next with their claim (intent #3)
Status: proposed · Skills applied: capture-intent, secure-api, data-classification, api-design, accessibility · Source intent: `intent.md`

## Summary
Extend the existing claim-status response and portal result with a plain-language next step and an optional expected date. Preserve existing fields and lookup behaviour; do not invent turnaround times or introduce another endpoint. This is a dry-run proposal, not evidence of human acceptance. Gate 2 must resolve concerns 1-4 before engineering treats the plan as approved.

## Requirements
### Functional
| ID | Observable requirement |
|---|---|
| FR-1 | A successful `GET /api/claims/{claimId}/status` retains `claimId`, `status`, `statusDescription`, `lastUpdated` and `assignedTeam`, with their existing meanings, and adds `nextStep` and `expectedDate`. |
| FR-2 | `nextStep` is non-empty public text selected from the stage table below, never from customer, handler or document details. An unrecognised stage uses the stated fallback. |
| FR-3 | `expectedDate` is the supplied calendar date for the next step, serialized as `yyyy-MM-dd`, or JSON `null` when not supplied. Missing date fields in existing stored records remain readable. No date is calculated from submission, update time or today's date. |
| FR-4 | A successful portal lookup retains the existing result rows and adds labelled "Next step" and "Expected date" rows. Dates use the existing human-readable date formatter; null or absent dates show "We do not have an expected date yet." An absent `nextStep` during rollout shows "Please check back for the next step." Never display `null`, `undefined` or an invalid date. |
| FR-5 | Preserve loading, malformed-reference, unknown-claim and service-error states. Newly displayed text is escaped, results remain in the polite live region, and a successful update does not move keyboard focus. |
| FR-6 | The extended response contains no policy-holder fields, names, email addresses, sensitive details or newly added personal data; errors remain customer-safe RFC 7807 problem details. |

### Non-functional
| Area | Constraint and evidence |
|---|---|
| Security | Preserve the identifier allowlist and case-insensitive lookup (`secure-api #1`); malformed input returns 400 without echoing it. Preserve generic exception handling (`#2`) and data minimisation (`#3`). Existing portal authentication and indistinguishable unknown/forbidden 404 responses are required by `#4-5`, but not demonstrated by this repository: concern 3 is a release blocker, not an implied exception. No new anonymous data route. |
| Privacy | New next-step wording is Public; claim-specific dates are Internal, available only to the claim's customer. No PII in DTOs, logs, telemetry or prompts (`data-classification #1-4`). Fixtures remain fictional with `example.com` addresses. |
| Accessibility | WCAG 2.2 AA (`accessibility #1-7`): retain the visible input label, linked hint, polite live region and visible keyboard focus. New rows use text, not colour alone; text contrast stays at least 4.5:1. Verify loading, success, missing-date, unknown and error states with keyboard and screen reader; human date example: "21 November 2026". |
| Performance | Add only constant-time projection and two result rows: no extra store lookup, browser request, polling or external call per submission. No numerical latency target was supplied; do not invent one. |
| Observability | Keep the existing OpenTelemetry request tracing and service-version attribution (`secure-api #6`). No new sink, request-body logging, metric dimension or trace attribute. Use existing request/error telemetry to compare the candidate with the prior revision. The intent provides no numeric call-reduction target; operational outcome measurement remains with the PO. |

## Design
### API and UI changes
Reuse the existing feature group and `ClaimStatusResponse` record. Keep stable machine `status` and customer-facing `statusDescription` (`api-design #1-4`). Add `string NextStep` and nullable `DateOnly? ExpectedDate` to the response; append optional `DateOnly? ExpectedDate = null` to `Claim`. This date is source-supplied, not an SLA or a computed promise. No time-dependent logic is added, so no new use of `TimeProvider` is necessary.

Proposed customer copy, requiring PO approval:

| Stage | `nextStep` |
|---|---|
| Received | A claims handler will review your claim. |
| InReview | We will let you know when the review is complete. |
| AwaitingDocuments | Please send the documents requested by your claims handler. |
| Approved | We will arrange your payment. |
| PaymentScheduled | Your scheduled payment is the next step. |
| Closed | No further action is needed. Your claim is closed. |
| Unrecognised | Please check back for the next step. |

Request: `GET /api/claims/C-1002/status`, no query or body, using the existing portal session. Illustrative response with a fictional supplied date (not a promised SLA or current seed value):

```json
{
  "claimId": "C-1002",
  "status": "InReview",
  "statusDescription": "A claims handler is reviewing your claim.",
  "lastUpdated": "2026-11-21",
  "assignedTeam": "Motor claims",
  "nextStep": "We will let you know when the review is complete.",
  "expectedDate": "2026-12-01"
}
```

Without a supplied date, `"expectedDate": null`. A supplied date is displayed as an estimate, including if it is in the past; the feature does not silently replace or recalculate stale source data. Closed claims normally have no supplied date; the source semantics need PO confirmation (concern 2).

Malformed input retains 400 `application/problem+json`, title "Invalid claim reference", detail "Claim references look like C-1001." Unknown input retains 404 problem details and guidance to check the claim letter. Unhandled failures retain the generic 500 exception-handler response. No new error payload fields; no raw exceptions or unvalidated references are shown.

Update only the existing success renderer in `app.js`, reusing `escapeHtml` and `formatDate`. Display "Expected date (estimate)" as accompanying explanatory text. Loading remains "Checking your claim"; unknown/error results retain plain-language next-action guidance instead of presenting empty successful data. Missing fields from an older backend use the FR-4 fallbacks, allowing backend and static assets to roll independently. No new controls, CSS, local/session storage or response-body logging.

### Data
| Field | Classification | Source / retention |
|---|---|---|
| `nextStep` | Public | Fixed stage-to-text projection; no new persisted field. |
| `expectedDate` | Internal | Optional claim-source calendar date, copied to the DTO. Existing seed records omit it and therefore return null where the existing endpoint succeeds. Use supplied fictional dates in test-store fixtures, not invented production dates. |
| Existing claim reference, stage, dates, team | Internal / Public as defined by the skill | Unchanged sources and retention. |
| Policy-holder fields | Personal (PII) | Remain domain-only; never projected or logged. |

No new database, retention policy, claims-core connector or data collection. There is currently no next-step date in `Claim` or the seed data; a nullable contract alone does not create real expected dates.

## Areas of concern (flagged for the product owner)
| # | Concern | Policy or skill | Owner to resolve | Proposed resolution |
|---|---------|-----------------|------------------|---------------------|
| 1 | The live issue lacks `intent:accepted`; the sole bot comment says Gate 1 is waiting. No PO corrections exist. | Capture-intent traceability; Gate 1 | @melrasheed-learning/product-owners | Treat acceptance as simulated only. Obtain real acceptance before a live design/build handoff; do not alter the issue during this dry run. |
| 2 | No date source, next-step semantics, turnaround rule, closed-claim behaviour or copy approval is supplied. Current code contains no expected date. An always-null demo cannot establish the complete real-world outcome. | `capture-intent #5`; `api-design #3, #5` | @melrasheed-learning/product-owners with @melrasheed-learning/tech-leads | Approve the stage copy and nullable, source-supplied next-step estimate contract, including past/closed dates. Confirm whether missing-date display is acceptable for this slice. If actual date population or calculations are required now, revise spec and exact plan paths before approval; do not guess SLAs or invent dates. |
| 3 | `Program.cs` and the route group show no authentication/claim-ownership enforcement. Existing lookup can expose any known claim to an anonymous caller; external portal protection is unverified. | `secure-api #4-5`; Internal data restricted to the claim's customer | @melrasheed-learning/platform with @melrasheed-learning/tech-leads | Candidate follow-up intent: establish authenticated customer/claim access and identical forbidden/unknown 404 behaviour. Before release, supply deployment evidence for existing protection, including anonymous and cross-customer tests, or complete that separate prerequisite change. Do not add auth or edit protected infrastructure in this feature. |
| 4 | Third-party loss-adjuster access is unanswered; code and skills do not determine business entitlement. | Intent open question; `secure-api #4-5`; `capture-intent #5` | @melrasheed-learning/product-owners | Explicitly confirm existing customer-only access for this slice and defer adjuster access, or revise the design before Gate 2. No new role or entitlement is assumed. |
| 5 | Seeded `LC-2001` through `LC-2004` have null handlers, but `ClaimStatusResponse.From` dereferences `claim.Handler.Team`; these existing lookups can return 500 before new fields are rendered. | `api-design #5`; stay inside intent | @melrasheed-learning/product-owners with @melrasheed-learning/tech-leads | Candidate follow-up intent: nullable legacy handler and safe team display, with a failing legacy integration test first. Keep that unrelated repair out of this plan; explicitly acknowledge legacy coverage limits and prioritise the follow-up. |
| 6 | No performance budget or measurable call-reduction target is supplied. | Intent outcome; performance and observability review | @melrasheed-learning/product-owners | Carry forward measurement ownership and targets; use existing telemetry and contact-centre reporting, without adding analytics or logging customer details. |

## Out of scope
New endpoints, authentication systems, ownership enforcement implementation, adjuster access, document upload, notifications, workflow transitions, claims-core connectivity, calculated SLAs, date-source backfill, legacy null-handler repair, analytics instrumentation, PII exposure, package upgrades and protected-file changes.

## Open questions carried forward
- Do third-party loss adjusters need access too? Unanswered; concern 4 requires an explicit scope decision.
- Which upstream field supplies the expected date, and what does it mean for closed or overdue claims? Is a nullable-only seeded demo acceptable? See concern 2.
- Where are existing authentication and claim ownership enforced, and what evidence demonstrates them? See concern 3.
- Who measures status-only calls, over what period, and against what target? See concern 6.
- Answered by policy/code: dates use nullable `DateOnly` and ISO JSON; human UI formatting already exists; stage text belongs in the existing DTO projection; no PII, new route version or new authentication scheme is needed for the additive shape.
