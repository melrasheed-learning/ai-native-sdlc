---
description: Capture an idea, request or problem as an intent issue (Gate 1 starts here)
agent: intake-analyst
---

Help me capture an intent for the AI-native SDLC loop in this repository.

Follow the `capture-intent` skill. Interview me a few questions at a time until the problem, the outcome, the affected users and systems, the constraints, and the open questions are clear. Show me the draft so I can correct it.

When I confirm, create the GitHub issue with the GitHub MCP server's `issue_write` tool:
- Title: `[Intent] <short title>`.
- Labels: `intent`, `src:mcp`.
- Body: the intent markdown, followed by `<!-- sdlc-source: mcp -->`.

Then give me the issue link.
