---
name: secure-api
description: Apply the API security standard. Use whenever creating or modifying an external-facing endpoint, reviewing API code, writing a spec or plan that adds or changes an endpoint, or generating an OpenAPI description.
---

# Secure API standard

Policy owner: `@melrasheed-learning/platform` (security) · Source of truth: this file. Changes need the policy owner's approval (CODEOWNERS).

When you create or change an endpoint:
1. **Input validation**: validate every route, query and body value against an allowlist pattern before use (for example claim references match `^(C|LC)-[0-9]{4,6}$`). Reject anything else with `400` problem details. Never echo unvalidated input.
2. **Errors**: return RFC 7807 problem details. Never return stack traces, exception messages, SQL or internal hostnames. Unhandled exceptions go through `UseExceptionHandler` (500 with a generic title).
3. **Data minimisation**: return only the fields the spec requires. Never return policy-holder data (see `data-classification`).
4. **Authentication**: customer-facing data endpoints sit behind the existing portal authentication; anonymous routes are limited to `/healthz`, `/version` and static files. A spec that needs a new anonymous data route must flag it as an area of concern.
5. **Abuse**: endpoints that look up records by identifier must not let a caller tell "exists but forbidden" apart from "does not exist" (return 404 for both).
6. **Audit and telemetry**: every request is traced through OpenTelemetry. Don't add custom logging that includes request bodies.
7. **Tests**: every rule above that the change touches has an integration test (malformed input → 400, unknown → 404, no PII in the body).

When you review or write a spec, cite the rule number for any finding (for example "secure-api #3").
