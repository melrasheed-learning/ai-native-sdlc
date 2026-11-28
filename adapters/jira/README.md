# Intake from Jira Cloud

Jira stays the system of record for the request. GitHub holds the artifact chain, linked by the Jira key. This is the playbook's "linkage as the minimum bar". The adapter is **configuration only**: a Jira Automation rule calls the GitHub REST API, with no middleware and no always-on service.

## 1. Create a narrowly scoped token
Create a fine-grained PAT, or better, a dedicated machine user's PAT:
- **Repository access:** only `melrasheed-learning/ai-native-sdlc`.
- **Permissions:** *Issues: Read and write* and *Metadata: Read*. Nothing else. (`repository_dispatch` would need *Contents: write*, so we deliberately avoid it.)
- **Expiry:** 90 days or less. Rotation is part of the runbook.

## 2. Jira Automation rule
**Trigger:** *Issue transitioned* to "Ready for build", or *Issue created* with label `ai-sdlc`.
**Condition (optional):** issue type is Story or Bug.

**Action: Send web request**
- URL: `https://api.github.com/repos/melrasheed-learning/ai-native-sdlc/issues`
- Method: `POST`. Web request body: *Custom data*.
- Headers:

  | Header | Value | Hidden |
  |---|---|---|
  | `Authorization` | `Bearer <PAT>` | **yes** |
  | `Accept` | `application/vnd.github+json` | |
  | `X-GitHub-Api-Version` | `2026-03-10` | |
  | `User-Agent` | `jira-ai-sdlc-adapter` | |

- Custom data: see [`request-body.json`](request-body.json). It uses smart values such as `{{issue.summary.jsonEncode}}`.
- Tick **"Delay execution of subsequent rule actions until we've received a response for this web request"**.

**Action: Comment on issue**
```
Synced to GitHub for the AI-native SDLC: {{webResponse.body.html_url}}
A product owner accepts the intent there (Gate 1); progress links back here by key.
```

## 3. Link back (development panel)
Install **GitHub for Atlassian** (Jira Cloud) and connect the `melrasheed-learning` organization. The design PR and the build PR include the Jira key, and the build PR title should start with it (`ABC-123 …`). Jira's development panel then shows branches, PRs, builds, and **deployments** from the `production` environment.

## Fast lane
Jira's native **Copilot cloud agent** integration (GA June 2026) sends a Jira issue straight to Copilot, which opens a draft PR. Like the Teams fast lane, it skips Gates 1 and 2. Use it only for standard, low-risk changes.

## Controls
- **Secret handling:** the token lives only in Jira, as a hidden header. GitHub holds no Jira secret.
- **Identity:** the issue author is the PAT owner, and the original Jira reporter is recorded in the body. In the regulated profile, record the reporter as the requester, so the acceptor must be someone else.
- **Untrusted content:** Jira text reaches only the read-only intake agent. Design starts at Gate 1.
