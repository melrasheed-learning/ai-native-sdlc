---
applyTo: "tests/**"
---

- Use xUnit facts and theories with descriptive sentence names (`Returns_404_problem_for_an_unknown_claim`).
- Use integration tests with `WebApplicationFactory<Program>` for endpoints, and plain unit tests for pure logic.
- Never delete, skip, or weaken an existing test or assertion to make a build pass. Fix the code. The `test-integrity` check blocks this unless a code owner applies `tests:change-approved`.
- For bug fixes, add a test that fails before the fix and passes after it.
- Fixtures use fictional names and `example.com` addresses only.
