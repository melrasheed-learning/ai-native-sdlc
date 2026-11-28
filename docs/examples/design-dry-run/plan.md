# Plan: Customers can't see what happens next with their claim (spec.md, intent #3)
Status: proposed · Risk: medium

This is the future implementation plan, not changes made by this dry run. Do not start engineering until Gate 2 resolves spec concerns 1-4 and approves the bounded source-supplied-date design. If a decision requires more files or different behaviour, revise this plan before building. Paths below use canonical Git repository notation for `plan-conformance`.

## Files that change
- `tests/ClaimsStatus.Tests/ClaimStoreTests.cs` (modified) - stage-copy, supplied-date and omitted-date unit tests.
- `tests/ClaimsStatus.Tests/ClaimStatusApiTests.cs` (modified) - additive JSON contract, nullable dates and privacy integration tests.
- `src/ClaimsStatus.Api/Claims/Claim.cs` (modified) - append optional nullable source-supplied calendar date.
- `src/ClaimsStatus.Api/Claims/ClaimStatusEndpoints.cs` (modified) - extend the response record and stage projection only.
- `src/ClaimsStatus.Api/wwwroot/app.js` (modified) - render next step and estimated date with escaping and rollout fallbacks.

## Order of work
1. **Tests first:** add the Proof cases to existing xUnit files, without deleting, skipping or weakening existing assertions. Start API tests with raw JSON assertions for the absent new fields so they fail against the unchanged implementation. Keep fixtures in these files; all identities are fictional. Then introduce tests for the approved nullable date and copy rules before completing production projection. Record the red result.
2. Append `DateOnly? ExpectedDate = null` to the `Claim` record. Existing constructor call sites and seed JSON remain valid. In `ClaimStoreTests`, deserialize an old-shaped fictional record without a date and verify null; do not change seed data or loading infrastructure.
3. Add `NextStep` and `ExpectedDate` to `ClaimStatusResponse`, extend `From` using the exact spec stage table and the supplied date, and retain all existing field values. Do not derive dates from `LastUpdated`, `SubmittedOn` or the clock. Preserve route mapping, validation, problems and generic exception handling. Keep the existing legacy-handler defect out of this feature.
4. Complete API integration cases using an isolated `WebApplicationFactory<Program>` test service override for `IClaimStore` containing fictional known claims with a non-null handler and supplied/null dates. Assert ISO JSON and both explicit new property names; do not modify the shared seed-backed client or baseline tests.
5. Extend the existing successful `<dl>` renderer in `app.js` with "Next step" and "Expected date" rows, the estimate explanation, and the spec's null/absent-field fallbacks. Reuse `escapeHtml`, `formatDate` and the existing live region; retain current loading and error paths. No new fetch, storage, markup file, styles or JS test framework.
6. Run the automated checks and named browser scenarios in Proof; paste exact commands, results and browser evidence into the implementation PR template. Verify only the five planned code/test files change. Independently obtain the platform access-control evidence required before production release; this plan does not implement that prerequisite.

## Risks
- **Riskiest step:** agreeing what the expected date means and who supplies it. Wrong semantics can promise a payment or completion date that nobody authorised. Keep dates source-supplied and nullable; do not build until concern 2 is resolved.
- The extended record/DTO can accidentally break old constructors, seed deserialization or response compatibility. Append an optional domain parameter, retain existing fields and prove old-shaped input and seed-backed tests still work.
- Backend/static-asset rollout can expose missing fields or null dates. Add explicit old-backend fallbacks and never call the date formatter for missing values.
- New copy could leak source text or introduce markup. Use fixed public stage copy and escape every rendered value.
- Existing anonymous lookup and legacy null-handler failures remain, not fixed or silently declared compliant. Platform evidence or a separate access-control prerequisite blocks release; PO owns the legacy follow-up.
- Rejected alternatives: adding a `/next-step` route (extra request and duplicated lookup), guessed day offsets/SLAs (no business authority), exposing handler/document details (unnecessary personal data), storing per-claim narrative text (unneeded data/retention), and bundling auth or legacy repairs (unrelated diff and rollback scope).

## Proof
Names below are proposed tests/scenarios, not claims of execution during this design-only dry run.

| Test / scenario | Type and assertions | Requirements |
|---|---|---|
| `Returns_next_step_and_nullable_expected_date_without_changing_existing_fields` | API: seed-backed current claim returns both new keys, null date, and unchanged existing values. First fails on the missing new keys. | FR-1, FR-2, FR-3 |
| `Status_response_describes_the_next_step_for_each_stage` | Unit theory: all six stages and an unrecognised enum value match the exact approved text table, using fictional claims with non-null handlers. | FR-2 |
| `Status_response_preserves_a_supplied_expected_date` | Unit: a fictional supplied date is copied unchanged, including a past date; no wall-clock dependency. | FR-3 |
| `Existing_claim_data_without_an_expected_date_remains_readable` | Unit: old-shaped JSON without the property deserializes and projects a null date. | FR-3 |
| `Returns_expected_date_as_an_iso_calendar_date_or_null` | API theory with isolated test-store override: supplied date serializes exactly as `yyyy-MM-dd`; absent date emits an explicit JSON null, never an inferred date. | FR-1, FR-3 |
| `Next_step_response_contains_only_the_approved_fields` | API: assert the exact seven-key DTO allowlist and absence of fictional fixture personal values. Retain `Never_returns_policy_holder_data` unchanged. | FR-1, FR-6 |
| Existing `Returns_400_problem_for_a_malformed_reference` and `Returns_404_problem_for_an_unknown_claim` | API: retain and run existing problem-detail tests; add separate assertions/cases verifying rejected input is not echoed and exception details are not disclosed. | FR-5, FR-6 |
| `Unhandled_store_failure_returns_customer_safe_problem_details` | API: isolated throwing test store returns generic 500 problem details without the injected exception message. | FR-5, FR-6 |
| `Portal_shows_next_step_and_human_expected_date` | Browser: supplied test date renders in human form with estimate text and retained existing rows; null date uses the exact fallback. Use a test response override, not real customer data. | FR-4 |
| `Portal_handles_old_backend_and_escapes_new_text` | Browser: omit both new fields to verify rollout fallbacks; inject fictional markup-like next-step text and confirm it displays as text, never executes. | FR-4, FR-5, FR-6 |
| `Portal_announces_results_and_preserves_keyboard_focus` | Browser + screen reader: loading, success, null-date, unknown and error states are readable/announced; keyboard-only lookup works, focus does not jump on success, contrast meets 4.5:1. Verify the network panel shows no additional lookup request. | FR-4, FR-5; accessibility, performance |
| `Existing_portal_access_controls_protect_claim_data` | Platform-owned release evidence: anonymous data access denied; an authenticated customer cannot read another customer's claim; forbidden and unknown yield equivalent 404 responses. Not satisfied by the current application tests; concern 3 must be resolved separately. | Security/privacy NFR, `secure-api #4-5` |

Implementation checks, with output required in its PR:
- `dotnet build ClaimsStatus.slnx` - Build succeeded, zero warnings.
- `dotnet test ClaimsStatus.slnx` - all existing and new tests pass.
- `dotnet format ClaimsStatus.slnx --verify-no-changes` - no formatting changes required.
- Existing `plan-conformance` and `test-integrity` checks - pass; no unplanned files or removed/weakened tests.
- Candidate smoke and existing OpenTelemetry request/error evidence - no added request-body logging or regression attributable to the new projection.

Contact-centre call-reduction measurement is owned by the PO; it is not replaced by an API test or invented metric target. No detector, infrastructure or governance changes are planned.

## Rollback
Shift traffic back to the previous revision. This change adds optional in-memory data and an additive response only: no migration or backfill needs reversal. The UI's absent-field fallbacks support a previous backend during rollback. Use the existing rollback procedure; do not modify infrastructure in this feature.
