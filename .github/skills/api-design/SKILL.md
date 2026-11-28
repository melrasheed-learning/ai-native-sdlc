---
name: api-design
description: House conventions for HTTP APIs (routes, payloads, dates, errors, versioning). Use when designing, specifying, implementing or reviewing an endpoint or a response shape.
---

# API design conventions

Policy owner: `@melrasheed-learning/tech-leads` · Source of truth: this file.

1. **Routes**: plural nouns and resource identifiers, for example `GET /api/claims/{claimId}/status`. No verbs in paths. Group endpoints by feature in `src/ClaimsStatus.Api/<Feature>/` with a `Map<Feature>Endpoints` extension.
2. **Payloads**: camelCase JSON, using C# records for DTOs. Add fields rather than renaming or removing them; existing clients (the portal page, partners) must keep working.
3. **Dates**: calendar dates are `DateOnly`, serialized as ISO 8601 `yyyy-MM-dd`. Instants are UTC `DateTimeOffset`. Inject `TimeProvider` for "today"; never call `DateTime.Now`.
4. **Enumerations**: return a stable machine value (`"InReview"`) plus a customer-facing description (`"A claims handler is reviewing your claim."`).
5. **Missing data**: if a value can legitimately be absent (for example an expected date that is not known yet), make it nullable, document when it is null, and have the UI show a friendly fallback. Never throw.
6. **Errors**: RFC 7807 problem details with a customer-safe `title` and `detail` (see `secure-api`).
7. **Compatibility**: a breaking change needs a new route version (`/api/v2/...`) and a spec section on migration.
