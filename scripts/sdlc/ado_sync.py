"""Azure Boards -> GitHub intake adapter (pull-based, so no webhook endpoint or always-on service is needed).

Finds work items tagged `ai-sdlc` (and not yet `ai-sdlc-synced`), creates one canonical intent issue for each
with an `AB#<id>` reference (the Azure Boards app turns it into a link), writes back a tag, a hyperlink and a
comment on the work item, then dispatches the intake agent for the new issue.

Auth: ADO_PAT (Work Items read & write), or an Entra token from the az login of an identity that is a member of
the Azure DevOps organization (OIDC, no secret). Configuration: ADO_ORG, ADO_PROJECT, ADO_TAG.
"""

from __future__ import annotations

import base64
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request

ADO_RESOURCE = "499b84ac-1321-427f-aa17-267ca6975798"
API = "7.1"


def ado_auth_header() -> str:
    pat = os.environ.get("ADO_PAT", "")
    if pat:
        return "Basic " + base64.b64encode(f":{pat}".encode()).decode()
    az = shutil.which("az") or "az"
    token = subprocess.run([az, "account", "get-access-token", "--resource", ADO_RESOURCE, "--query", "accessToken",
                            "-o", "tsv"], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout.strip()
    return f"Bearer {token}"


def ado(method: str, url: str, body: object | None = None, content_type: str = "application/json") -> dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method,
                                     headers={"Authorization": AUTH, "Content-Type": content_type,
                                              "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read().decode()
    return json.loads(raw) if raw else {}


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout


def to_text(value: str | None) -> str:
    """Azure Boards fields are HTML; keep paragraphs and list items, drop the markup."""
    if not value:
        return ""
    text = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", value)
    text = re.sub(r"(?i)<li[^>]*>", "- ", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def issue_body(item: dict, url: str) -> str:
    fields = item["fields"]
    number = item["id"]
    sections = [
        "### Problem", to_text(fields.get("System.Description")) or "_Not provided in Azure Boards._", "",
        "### Proposed outcome", to_text(fields.get("Microsoft.VSTS.Common.AcceptanceCriteria")) or "_See the work item._", "",
        "### Affected users and systems", fields.get("System.AreaPath", ""), "",
        "### External reference", f"AB#{number} · [{fields.get('System.WorkItemType', 'Work item')} {number}]({url})", "",
        f"Requested in Azure Boards by {fields.get('System.CreatedBy', {}).get('displayName', 'unknown')}.",
        f"<!-- sdlc-source: azure-boards; external-id: AB#{number} -->",
    ]
    return "\n".join(sections)


def main() -> int:
    org, project = os.environ["ADO_ORG"], os.environ["ADO_PROJECT"]
    tag = os.environ.get("ADO_TAG", "ai-sdlc")
    repo = os.environ["GITHUB_REPOSITORY"]
    base = f"https://dev.azure.com/{urllib.parse.quote(org)}/{urllib.parse.quote(project)}/_apis"
    wiql = {"query": (f"SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = @project "
                      f"AND [System.Tags] CONTAINS '{tag}' AND NOT [System.Tags] CONTAINS '{tag}-synced' "
                      "ORDER BY [System.CreatedDate] ASC")}
    found = ado("POST", f"{base}/wit/wiql?api-version={API}&$top=20", wiql).get("workItems", [])
    print(f"{len(found)} work item(s) tagged '{tag}' to sync")
    for ref in found:
        item = ado("GET", f"{base}/wit/workitems/{ref['id']}?api-version={API}")
        number = item["id"]
        web_url = item["_links"]["html"]["href"]
        existing = gh("issue", "list", "--repo", repo, "--state", "all", "--search", f'"AB#{number}" in:body',
                      "--json", "number,url", "--limit", "1")
        issues = json.loads(existing or "[]")
        if issues:
            issue_url = issues[0]["url"]
            print(f"AB#{number} already synced as {issue_url}")
        else:
            title = f"[Intent] {item['fields']['System.Title']}"
            issue_url = gh("issue", "create", "--repo", repo, "--title", title, "--body", issue_body(item, web_url),
                           "--label", "intent", "--label", "src:azure-boards").strip()
            print(f"AB#{number} -> {issue_url}")
            gh("workflow", "run", "intake.lock.yml", "--repo", repo, "-f", f"issue_number={issue_url.rsplit('/', 1)[-1]}")
        tags = "; ".join(t for t in [item["fields"].get("System.Tags", ""), f"{tag}-synced"] if t)
        patch = [
            {"op": "add", "path": "/fields/System.Tags", "value": tags},
            {"op": "add", "path": "/relations/-",
             "value": {"rel": "Hyperlink", "url": issue_url, "attributes": {"comment": "AI-native SDLC intent"}}},
        ]
        ado("PATCH", f"{base}/wit/workitems/{number}?api-version={API}", patch, "application/json-patch+json")
        ado("POST", f"{base}/wit/workItems/{number}/comments?api-version={API}-preview.4",
            {"text": f"Synced to GitHub as <a href=\"{issue_url}\">{issue_url}</a>. The intake agent shapes it into an "
                     "intent; a product owner accepts it there (Gate 1). Progress links back here through AB#."})
    return 0


if __name__ == "__main__":
    AUTH = ado_auth_header()
    sys.exit(main())
