---
name: data-classification
description: Classify data and keep personal data out of logs, telemetry, responses, test fixtures and prompts. Use whenever code, specs or reviews touch customer, policy-holder or claim data, logging, telemetry, or error messages.
---

# Data classification

Policy owner: `@melrasheed-learning/ai-governance` (data protection) · Source of truth: this file.

| Class | Examples in this repo | Allowed in API responses | Allowed in logs and telemetry |
|---|---|---|---|
| Public | status descriptions, team names | yes | yes |
| Internal | claim reference (`C-1001`), stage, dates, release version | yes, to the claim's customer | yes |
| **Personal (PII)** | policy-holder name, email, phone, postal address, date of birth | **no** (unless a spec explicitly approves it with a legal basis) | **never** |
| **Sensitive** | health details, bank details, government IDs | **no** | **never** |

Rules:
1. `PolicyHolder` fields are PII. They must never appear in a response DTO, log message, exception message, metric dimension or trace attribute.
2. Don't build log messages with string interpolation of domain objects (`$"{claim}"` prints every field). Use structured logging with explicit, allowed fields.
3. Test fixtures use `example.com` addresses and fictional names only.
4. A spec that needs PII in a new place must list it under **Areas of concern**, with the policy owner (`ai-governance`) as resolver.
5. Reviews: flag any PII exposure as **Important** (`REVIEW.md`).
