---
applyTo: "src/**"
---

- Follow `AGENTS.md` and the `secure-api`, `data-classification` and `api-design` skills.
- Group endpoints by feature in `src/ClaimsStatus.Api/<Feature>/`; DTOs are records; inject `TimeProvider`.
- Errors are problem details; unhandled exceptions must never reach the customer as anything other than a generic 500.
