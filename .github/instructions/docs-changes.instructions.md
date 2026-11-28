---
applyTo: "docs/changes/**"
---

- Each change folder is `docs/changes/<intent-issue-number>-<kebab-slug>/` and contains `intent.md`, `spec.md` and `plan.md`, shaped like the templates in `sdlc/templates/`.
- `intent.md` keeps the originator's words. `spec.md` numbers testable requirements (FR-1…) and lists **Areas of concern**. `plan.md` lists exact paths under **Files that change**, because the `plan-conformance` check compares the diff against them.
- Product owners approve `intent.md` and `spec.md`, and tech leads approve `plan.md` (CODEOWNERS, Gate 2).
