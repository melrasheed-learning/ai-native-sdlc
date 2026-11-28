# Intake from Copilot and any MCP client

Anyone can turn an idea into an intent without touching git. They talk to an AI assistant, and the assistant files the intent through the **GitHub MCP server** (`issue_write`). It's the same outcome the playbook gets with Claude and a version-control connector.

Whichever client you use, the result is one issue labelled `intent` and `src:mcp`, with a body in the intent template. The intake agent then normalises it and a product owner accepts it (Gate 1).

## VS Code (GitHub Copilot)
1. Open this repository. `.vscode/mcp.json` already registers the remote GitHub MCP server (`https://api.githubcopilot.com/mcp/`). Start it and sign in when prompted.
2. In Copilot Chat, run the prompt **`/intent`** (`.github/prompts/intent.prompt.md`), or pick the **intake-analyst** agent.
3. Describe the problem in your own words. The agent asks analyst questions, shows the draft (using the `capture-intent` skill), and creates the issue when you confirm.

## Copilot CLI
The CLI's built-in GitHub MCP server (`github-mcp-server`) exposes a read-only subset of tools by default, so enable the issue tools when you start it. The `capture-intent` skill loads automatically from this repository, so describe the idea and ask the CLI to file it as an intent:
```bash
copilot --add-github-mcp-tool issue_write --add-github-mcp-tool search_issues
> Customers keep phoning us to ask which documents are missing. File it as an intent.
```
Non-interactive (for example from a script, a ticket bot or a Teams webhook):
```bash
copilot -p "File this as an intent in melrasheed-learning/ai-native-sdlc using the capture-intent skill: <text>" \
  --add-github-mcp-tool issue_write --add-github-mcp-tool search_issues \
  --allow-tool 'github-mcp-server(issue_write)'
```
- `--add-github-mcp-tool` replaces the default subset, so the GitHub server exposes only these two tools. `--allow-tool` pre-approves the single write.
- Validated live with Copilot CLI 1.0.107: it filed intent [#7](https://github.com/melrasheed-learning/ai-native-sdlc/issues/7) in about 30 seconds.
- Use the `intake-analyst` custom agent in VS Code, not in the CLI. In the CLI, an agent's explicitly listed GitHub write tools (`github/issue_write`) aren't exposed, so `--agent intake-analyst` drafts the intent but can't file it.

## Microsoft 365 Copilot and Copilot Studio
- **Copilot Studio:** add the **GitHub** connector's *Create an issue* action to an agent (owner `melrasheed-learning`, repo `ai-native-sdlc`, labels `intent,src:mcp`). Give the agent the `capture-intent` skill text as its instructions, so it interviews before filing. Publish it to Teams and Microsoft 365 Copilot.
- **Microsoft 365 Copilot declarative agent:** add the GitHub MCP server as an MCP plugin (Microsoft Learn: "Add MCP server plugins to declarative agents"). Authenticate with OAuth, and restrict the tools to `issue_write`, `search_issues` and `issue_read`.
- **Azure AI Foundry agents:** use the GitHub MCP connector with the same three tools.

## Claude (Desktop or Code), Cursor and other MCP clients
Point the client at `https://api.githubcopilot.com/mcp/`, authenticating with OAuth or a fine-grained PAT that has *Issues: write* on this repository only. Paste the contents of `.github/skills/capture-intent/SKILL.md` as project instructions.

## Controls that apply whatever the client
- The issue is created **as the signed-in user**. Their identity is the requester in the audit trail, and in the regulated profile they can't also accept the intent.
- Nothing downstream runs from untrusted text with write power. The intake agent is read-only, and design only starts when a product owner applies `intent:accepted`.
- Restrict MCP servers at the org level: Copilot policies, "MCP servers in Copilot", and a registry allowlist.
