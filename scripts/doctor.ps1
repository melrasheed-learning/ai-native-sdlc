#Requires -Version 7.2
<#
.SYNOPSIS
  Preflight for the AI-native SDLC starter kit: verifies tools, GitHub controls, Copilot, Azure and the app.
  Prints a checklist with a fix for every failure. Exit code 1 when a required check fails.
#>
[CmdletBinding()]
param([string]$Repo)

$ErrorActionPreference = 'Continue'
Set-Location (Split-Path $PSScriptRoot -Parent)
$results = [System.Collections.Generic.List[object]]::new()

function Add-Check([string]$Area, [string]$Name, [string]$State, [string]$Detail, [string]$Fix = '') {
    $results.Add([pscustomobject]@{ Area = $Area; Check = $Name; State = $State; Detail = $Detail; Fix = $Fix })
}
function Try-Json([scriptblock]$Command) {
    try { $out = & $Command 2>$null; if ($LASTEXITCODE -eq 0 -and $out) { return ($out | Out-String | ConvertFrom-Json) } } catch { }
    return $null
}
function Has([string]$Tool) { [bool](Get-Command $Tool -ErrorAction SilentlyContinue) }

# ---------------------------------------------------------------- tools
foreach ($tool in 'gh', 'az', 'dotnet', 'python', 'git') {
    if (Has $tool) { Add-Check 'Tools' $tool 'ok' 'installed' } else { Add-Check 'Tools' $tool 'fail' 'missing' "Install $tool" }
}
$ghaw = (& gh aw version 2>$null | Select-Object -First 1)
if ($ghaw) { Add-Check 'Tools' 'gh-aw extension' 'ok' "$ghaw" } else { Add-Check 'Tools' 'gh-aw extension' 'fail' 'missing' 'gh extension install github/gh-aw' }
$sdks = (& dotnet --list-sdks 2>$null) -join ' '
if ($sdks -match '\b10\.') { Add-Check 'Tools' '.NET 10 SDK' 'ok' 'found' } else { Add-Check 'Tools' '.NET 10 SDK' 'warn' 'not found' 'Install the .NET 10 SDK to build locally' }

# ---------------------------------------------------------------- repository
if (-not $Repo) { $Repo = (& gh repo view --json nameWithOwner -q .nameWithOwner 2>$null) }
$repoInfo = Try-Json { gh api "repos/$Repo" }
if (-not $repoInfo) {
    Add-Check 'GitHub' 'repository' 'fail' "cannot read $Repo" 'gh auth login; check the repository name'
} else {
    $owner = $repoInfo.owner.login
    Add-Check 'GitHub' 'repository' 'ok' "$Repo ($($repoInfo.visibility), owner type $($repoInfo.owner.type))"
    if ($repoInfo.owner.type -ne 'Organization') { Add-Check 'GitHub' 'org-owned' 'warn' 'personal repository' 'gh-aw needs COPILOT_GITHUB_TOKEN; teams in CODEOWNERS are unavailable' }
    if ($repoInfo.visibility -ne 'public' -and $repoInfo.owner.type -eq 'Organization') { Add-Check 'GitHub' 'environment reviewers' 'warn' 'private repo' 'Required reviewers on private repos need GitHub Enterprise' }

    $oidc = Try-Json { gh api "repos/$Repo/actions/oidc/customization/sub" }
    Add-Check 'GitHub' 'OIDC subjects' $(if ($oidc.use_immutable_subject) { 'ok' } else { 'warn' }) "$($oidc.sub_claim_prefix)" 'Re-run provision-azure.ps1 if you change the subject format'

    # Labels
    $want = ([regex]::Matches((Get-Content .github/labels.yml -Raw), '(?m)^- name:\s*(.+?)\s*$') | ForEach-Object { $_.Groups[1].Value })
    $have = (Try-Json { gh label list --repo $Repo --limit 200 --json name }).name
    $missing = @($want | Where-Object { $_ -notin $have })
    Add-Check 'Controls' 'labels' $(if ($missing) { 'fail' } else { 'ok' }) $(if ($missing) { "missing: $($missing -join ', ')" } else { "$($want.Count) present" }) 'pwsh scripts/bootstrap.ps1'

    # Teams and separation of duties
    if ($repoInfo.owner.type -eq 'Organization') {
        foreach ($team in 'product-owners', 'tech-leads', 'developers', 'platform', 'ai-governance', 'release-managers') {
            $perm = Try-Json { gh api "orgs/$owner/teams/$team/repos/$Repo" -H 'Accept: application/vnd.github.v3.repository+json' }
            if ($perm) { Add-Check 'Controls' "team $team" 'ok' 'has repository access' } else { Add-Check 'Controls' "team $team" 'fail' 'missing or no access' 'pwsh scripts/bootstrap.ps1' }
        }
        $rm = Try-Json { gh api "orgs/$owner/teams/release-managers/members" }
        $dev = Try-Json { gh api "orgs/$owner/teams/developers/members" }
        $sod = ($rm.Count -ge 2) -and ($dev.Count -ge 2)
        Add-Check 'Controls' 'independent approver' $(if ($sod) { 'ok' } else { 'warn' }) "developers: $($dev.Count), release-managers: $($rm.Count)" 'pwsh scripts/bootstrap.ps1 -SecondApprover <login> (Copilot PRs need a code owner other than the person who assigned Copilot)'
    }

    # Environments
    foreach ($envName in 'candidate', 'production', 'rollback') {
        $envInfo = Try-Json { gh api "repos/$Repo/environments/$envName" }
        if (-not $envInfo) { Add-Check 'Controls' "environment $envName" 'fail' 'missing (a workflow would auto-create it UNPROTECTED)' 'pwsh scripts/bootstrap.ps1'; continue }
        $rule = $envInfo.protection_rules | Where-Object type -eq 'required_reviewers'
        $detail = if ($rule) { "reviewers: $(($rule.reviewers | ForEach-Object { $_.reviewer.slug ?? $_.reviewer.login }) -join ', '); prevent self-review: $($rule.prevent_self_review)" } else { 'no reviewers' }
        $state = if ($envName -eq 'production' -and -not $rule) { 'fail' } elseif ($envName -eq 'production' -and -not $rule.prevent_self_review) { 'warn' } else { 'ok' }
        Add-Check 'Controls' "environment $envName" $state $detail 'pwsh scripts/bootstrap.ps1 [-SecondApprover <login>]'
    }

    # Ruleset
    $rulesets = Try-Json { gh api "repos/$Repo/rulesets" }
    $main = $rulesets | Where-Object { $_.name -like 'main:*' }
    if ($main) {
        $detailRuleset = Try-Json { gh api "repos/$Repo/rulesets/$($main.id)" }
        $types = ($detailRuleset.rules.type) -join ', '
        Add-Check 'Controls' 'main ruleset (Gate 3)' $(if ($detailRuleset.enforcement -eq 'active') { 'ok' } else { 'warn' }) "$($detailRuleset.enforcement): $types" 'pwsh scripts/bootstrap.ps1'
    } else {
        Add-Check 'Controls' 'main ruleset (Gate 3)' 'fail' 'not configured' 'pwsh scripts/bootstrap.ps1 (without -SkipRulesets)'
    }

    # Actions settings
    $wf = Try-Json { gh api "repos/$Repo/actions/permissions/workflow" }
    Add-Check 'Controls' 'GITHUB_TOKEN default' $(if ($wf.default_workflow_permissions -eq 'read') { 'ok' } else { 'warn' }) "$($wf.default_workflow_permissions)" 'Settings > Actions > General > Workflow permissions: read'
    Add-Check 'Copilot' 'Actions may open PRs (design stage)' $(if ($wf.can_approve_pull_request_reviews) { 'ok' } else { 'fail' }) "$($wf.can_approve_pull_request_reviews)" "Org settings > Actions > General > 'Allow GitHub Actions to create and approve pull requests', then re-run bootstrap.ps1"

    # Copilot inference for gh-aw (no API for the policy: infer from the latest agent run)
    $billing = Try-Json { gh api "orgs/$owner/copilot/billing" }
    if ($billing) { Add-Check 'Copilot' 'Copilot plan' 'ok' "$($billing.plan_type), CLI $($billing.cli)" }
    $lastRun = (Try-Json { gh run list --repo $Repo --workflow intake.lock.yml --limit 1 --json databaseId,conclusion }) | Select-Object -First 1
    if ($lastRun -and $lastRun.conclusion -eq 'success') {
        Add-Check 'Copilot' 'gh-aw inference (copilot-requests)' 'ok' 'latest intake run succeeded'
    } elseif ($lastRun) {
        $log = & gh run view $lastRun.databaseId --repo $Repo --log-failed 2>$null | Out-String
        if ($log -match 'models fetch returned 403|catalog_unavailable') {
            Add-Check 'Copilot' 'gh-aw inference (copilot-requests)' 'fail' 'Actions token has no Copilot access' "Org settings > Copilot > Policies: enable 'Copilot CLI' and 'Allow use of Copilot CLI billed to the organization' (or set a COPILOT_GITHUB_TOKEN fine-grained PAT)"
        } else { Add-Check 'Copilot' 'gh-aw inference (copilot-requests)' 'warn' "latest intake run: $($lastRun.conclusion)" "gh aw logs intake; gh aw audit $($lastRun.databaseId)" }
    } else { Add-Check 'Copilot' 'gh-aw inference (copilot-requests)' 'warn' 'no intake run yet' 'Open an intent issue to test' }
    $lock = & gh aw validate 2>&1 | Out-String
    $valid = $LASTEXITCODE -eq 0
    Add-Check 'Copilot' 'gh-aw workflows' $(if ($valid) { 'ok' } else { 'fail' }) $(if ($valid) { 'all agentic workflows valid' } else { (($lock.Trim() -split "`n") | Select-Object -Last 1) }) 'gh aw compile, then commit the .lock.yml files'
    @('Copilot cloud agent enabled for this repository (org policy + repository setting)',
      "Cloud agent: 'Require approval for workflow runs' ON (human approves CI on agent PRs)",
      "Copilot code review approvals OFF (Gate 3 stays human)") | ForEach-Object { Add-Check 'Copilot' $_ 'manual' 'verify in Settings > Copilot' }

    # Variables and Azure
    $vars = (Try-Json { gh variable list --repo $Repo --json name }).name
    $required = 'AZURE_TENANT_ID', 'AZURE_SUBSCRIPTION_ID', 'AZURE_RESOURCE_GROUP', 'AZURE_DEPLOYER_CLIENT_ID', 'AZURE_MONITOR_CLIENT_ID', 'ACR_NAME', 'ACR_LOGIN_SERVER', 'CONTAINER_APP_NAME', 'CONTAINER_APP_FQDN', 'ACA_ENV_DOMAIN', 'LA_WORKSPACE_ID', 'SDLC_ENABLED', 'SDLC_AUTONOMY', 'SDLC_PROFILE'
    $missingVars = @($required | Where-Object { $_ -notin $vars })
    Add-Check 'Azure' 'repository variables' $(if ($missingVars) { 'fail' } else { 'ok' }) $(if ($missingVars) { "missing: $($missingVars -join ', ')" } else { "$($required.Count) present, no Azure secrets" }) 'pwsh scripts/provision-azure.ps1; pwsh scripts/bootstrap.ps1'
    $fqdn = (& gh variable get CONTAINER_APP_FQDN --repo $Repo 2>$null)
    if ($fqdn) {
        try {
            $v = Invoke-RestMethod "https://$fqdn/version" -TimeoutSec 15
            Add-Check 'Azure' 'app reachable' 'ok' "https://$fqdn (release $("$($v.version)".Substring(0, [Math]::Min(7, "$($v.version)".Length))))"
        } catch { Add-Check 'Azure' 'app reachable' 'fail' "https://$fqdn not responding" 'Run the Deploy workflow' }
    }
    $enabled = (& gh variable get SDLC_ENABLED --repo $Repo 2>$null)
    $level = (& gh variable get SDLC_AUTONOMY --repo $Repo 2>$null)
    Add-Check 'Loop' 'kill switch SDLC_ENABLED' $(if ($enabled -eq 'false') { 'warn' } else { 'ok' }) "$enabled" 'gh variable set SDLC_ENABLED --body true'
    Add-Check 'Loop' 'autonomy SDLC_AUTONOMY' 'ok' "L$level" 'gh variable set SDLC_AUTONOMY --body 1..4'
    $ado = (& gh variable get ADO_ORG --repo $Repo 2>$null)
    Add-Check 'Loop' 'Azure Boards adapter' $(if ($ado) { 'ok' } else { 'info' }) $(if ($ado) { "org $ado" } else { 'not configured (optional)' }) 'See adapters/azure-boards/README.md'
}

# ---------------------------------------------------------------- report
$icons = @{ ok = '[ok]  '; warn = '[warn]'; fail = '[FAIL]'; manual = '[todo]'; info = '[info]' }
$colors = @{ ok = 'Green'; warn = 'Yellow'; fail = 'Red'; manual = 'Cyan'; info = 'Gray' }
foreach ($area in 'Tools', 'GitHub', 'Controls', 'Copilot', 'Azure', 'Loop') {
    $group = @($results | Where-Object Area -eq $area)
    if (-not $group) { continue }
    Write-Host "`n$area" -ForegroundColor White
    foreach ($r in $group) {
        Write-Host ("  {0} {1,-42} {2}" -f $icons[$r.State], $r.Check, $r.Detail) -ForegroundColor $colors[$r.State]
        if ($r.State -in 'fail', 'warn' -and $r.Fix) { Write-Host ("         fix: {0}" -f $r.Fix) -ForegroundColor DarkGray }
    }
}
$failed = @($results | Where-Object State -eq 'fail').Count
Write-Host "`n$failed required check(s) failing." -ForegroundColor $(if ($failed) { 'Red' } else { 'Green' })
exit [int]($failed -gt 0)
