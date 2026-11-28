---
name: accessibility
description: Accessibility standard (WCAG 2.2 AA) for customer-facing pages. Use when designing, specifying, implementing or reviewing anything under src/ClaimsStatus.Api/wwwroot or any UI text.
---

# Accessibility standard

Policy owner: `@melrasheed-learning/product-owners` (UX) · Source of truth: WCAG 2.2 AA, as applied here.

1. Every input has a visible `<label>`; hints are linked with `aria-describedby`.
2. Dynamic results are announced: update a region with `aria-live="polite"`, and don't move focus unexpectedly.
3. Colour is never the only signal (for example status badges also carry text), and text contrast is at least 4.5:1.
4. Everything works with the keyboard alone and has a visible focus indicator.
5. Dates are rendered for people ("21 November 2026"), not as ISO strings.
6. Errors say what happened and what to do next, in plain language without jargon or codes.
7. Specs that add UI list the states: loading, success, empty or unknown, and error.
