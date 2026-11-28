---
description: "Gate 2 iteration: a reviewer comments `/revise <feedback>` on a design pull request, and the design agent updates intent.md, spec.md and plan.md on the same branch (the playbook's 'interrogate the plan' loop, asynchronous)."
labels: [ai-native-sdlc, stage-design]
on:
  slash_command:
    name: revise
    events: [pull_request_comment]
  roles: [admin, maintainer, write]
  reaction: eyes
if: vars.SDLC_ENABLED != 'false'
permissions:
  contents: read
  issues: read
  pull-requests: read
  copilot-requests: write
engine: copilot
skills:
  - .github/skills/secure-api
  - .github/skills/data-classification
  - .github/skills/api-design
  - .github/skills/accessibility
tools:
  github:
    toolsets: [default]
  edit:
  bash: ["cat", "ls", "find", "grep", "head", "tail", "git log", "git status", "git diff"]
network: defaults
timeout-minutes: 20
max-ai-credits: 600
safe-outputs:
  push-to-pull-request-branch:
    target: triggering
    required-labels: [sdlc:design]
  add-comment:
    max: 1
---

# Revise the design documents

A reviewer asked for changes on design pull request #${{ github.event.issue.number }}:

> ${{ steps.sanitized.outputs.text }}

1. Read the pull request, its review comments and discussion, and the files under `docs/changes/` that it adds.
2. Apply the feedback to `intent.md`, `spec.md` and/or `plan.md` only. Keep every template section, and keep the FR numbering and the **Files that change** list accurate.
3. If the feedback conflicts with a skill (policy), don't silently comply. Keep the policy, add the conflict to **Areas of concern**, and say so.
4. Push the edits with `push_to_pull_request_branch`. Then add one comment listing what changed in each file, and anything you deliberately did not change, with the reason.

Never edit files outside `docs/changes/`. Never approve or merge.
