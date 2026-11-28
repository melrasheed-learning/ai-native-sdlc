# AGENTS.md: Contoso claim status (AI-native SDLC starter kit)

This is the context a new joiner needs. Every agent reads it at the start of every session: the Copilot cloud agent, Copilot CLI, VS Code, Copilot code review and the gh-aw stage agents. Keep it under a page. When an agent makes the same mistake twice, add the correction here in the PR that fixes it.

## What this repo is
- `src/ClaimsStatus.Api/`: a .NET 10 minimal API plus a static page (`wwwroot/`) that tells customers where their claim is.
- `tests/ClaimsStatus.Tests/`: xUnit unit tests and integration tests (`WebApplicationFactory`).
- `docs/changes/<issue>-<slug>/`: the artifact chain for each change, `intent.md` → `spec.md` → `plan.md`. **Implement only what an approved `plan.md` says.**
- `ops/`: deterministic production monitoring (control bands). `infra/`: Bicep for Azure Container Apps. `.github/`: pipeline, agents, skills, hooks.

## Commands
- Build: `dotnet build ClaimsStatus.slnx`. Expect "Build succeeded" with 0 warnings.
- Test: `dotnet test ClaimsStatus.slnx`. Everything must pass.
- Format: `dotnet format ClaimsStatus.slnx --verify-no-changes`. Expect no output.
- Detector tests: `python -m pytest ops/monitor -q`.
- Run locally: `dotnet run --project src/ClaimsStatus.Api`, then open http://localhost:5080.

## Conventions
- Group endpoints by feature in `src/ClaimsStatus.Api/Claims/`. Use records for DTOs and inject `TimeProvider` for anything time-based.
- Every endpoint change needs an integration test in `tests/ClaimsStatus.Tests/*ApiTests.cs`.
- Return errors as RFC 7807 problem details (`Results.Problem`). Never leak stack traces or customer data.
- Never log or return PII: customer name, email, phone, address. Claim IDs are fine. See `.github/skills/data-classification`.
- Telemetry goes through OpenTelemetry (the Azure Monitor distro). Don't add other logging sinks.

## Verifying your work (definition of done)
1. Run build, test and format, and paste the output into the pull request.
2. For bug fixes, write a failing test that reproduces the bug first, then make it pass.
3. If a test fails, fix the code, not the test. Never delete, skip or weaken a test; the `test-integrity` check blocks it.

## Things agents get wrong here
- Don't edit `.github/`, `infra/`, `ops/`, `AGENTS.md` or `REVIEW.md` in a feature change. Platform and AI governance own them (CODEOWNERS), and hooks block the edit.
- Don't bump package versions; Dependabot owns that.
- Keep `plan.md` honest. If you have to deviate, update `plan.md` in the same pull request and say why.
