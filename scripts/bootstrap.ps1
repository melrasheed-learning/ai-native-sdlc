#Requires -Version 7.2
<#
.SYNOPSIS
  Applies the GitHub side of the AI-native SDLC controls (idempotent). Re-run any time; doctor.ps1 verifies.

.DESCRIPTION
  - Teams that own artifacts (CODEOWNERS) and approve gates, with write access to the repository
  - Labels from .github/labels.yml
  - Repository and security settings (secret scanning, push protection, CodeQL default setup, Dependabot)
  - Actions settings (read-only default token; Actions may create PRs, which the gh-aw design stage needs)
  - Environments: candidate (no reviewers), production (Gate 4: release-managers, prevent self-review),
    rollback (pre-approved in the standard profile, gated in the regulated profile)
  - Rulesets from .github/rulesets/*.json (Gate 3: code-owner review, required checks, CodeQL, Copilot review)
  - Repository variables: SDLC_ENABLED (kill switch), SDLC_AUTONOMY (1-4), SDLC_PROFILE, SDLC_REQUIRE_PLAN

.PARAMETER Profile
  standard (default) or regulated (2 approvals, plan required, gated rollback).

.PARAMETER SecondApprover
  GitHub login of an independent approver (code owner and release manager). Without one, the script runs in
  single-operator demo mode: prevent-self-review is OFF on production, and that is clearly reported.

.PARAMETER SkipRulesets
  Configure everything except the branch ruleset (useful while the kit itself is still being pushed to main).

.PARAMETER BreakGlass
  Let organization admins bypass the ruleset, through a pull request only. Every bypass is recorded in the audit log.
  Off by default: the committed ruleset has no bypass actors.
#>
[CmdletBinding()]
param(
    [string]$Repo,
    [ValidateSet('standard', 'regulated')][string]$Profile = 'standard',
    [string]$SecondApprover,
    [ValidateRange(1, 4)][int]$Autonomy = 4,
    [switch]$SkipRulesets,
    [switch]$BreakGlass
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

function Invoke-GhCli {
    param([Parameter(ValueFromRemainingArguments)][string[]]$Arguments)
    $output = & gh @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw "gh $($Arguments -join ' ') failed: $output" }
    return $output
}
function GhJson([string]$Method, [string]$Path, [object]$Body) {
    $json = $Body | ConvertTo-Json -Depth 20 -Compress
    $output = $json | & gh api -X $Method $Path --input - 2>&1
    if ($LASTEXITCODE -ne 0) { throw "gh api $Method $Path failed: $output" }
    if ($output) { return ($output | Out-String | ConvertFrom-Json) }
}
function Step([string]$Text) { Write-Host "`n== $Text" -ForegroundColor Cyan }

if (-not $Repo) { $Repo = Invoke-GhCli repo view --json nameWithOwner -q .nameWithOwner }
$owner, $name = $Repo.Split('/')
$me = Invoke-GhCli api user -q .login
$isOrg = (Invoke-GhCli api "users/$owner" -q .type) -eq 'Organization'
Write-Host "Repository $Repo · profile $Profile · autonomy L$Autonomy · operator @$me" -ForegroundColor Green

# Repositories created from the template still name the template's org in CODEOWNERS.
$codeowners = Get-Content .github/CODEOWNERS -Raw
$templateOrg = [regex]::Match($codeowners, '@([A-Za-z0-9-]+)/').Groups[1].Value
if ($isOrg -and $templateOrg -and $templateOrg -ne $owner) {
    Set-Content .github/CODEOWNERS ($codeowners -replace "@$templateOrg/", "@$owner/") -NoNewline
    Write-Warning "Rewrote .github/CODEOWNERS from @$templateOrg to @$owner. Commit and push it."
}

# ---------------------------------------------------------------- teams
$teams = [ordered]@{
    'product-owners'   = 'Gate 1 (accept intent) and Gate 2 (intent.md, spec.md)'
    'tech-leads'       = 'Gate 2 (plan.md) and build delegation'
    'developers'       = 'Gate 3 code owners for src/ and tests/'
    'platform'         = 'Pipelines, infrastructure, monitoring, guardrails'
    'ai-governance'    = 'Agent configuration: AGENTS.md, REVIEW.md, agents, skills, evals'
    'release-managers' = 'Gate 4 production approval'
}
$teamIds = @{}
if ($isOrg) {
    Step 'Teams (CODEOWNERS and gate approvers)'
    foreach ($slug in $teams.Keys) {
        $team = $null
        try { $team = Invoke-GhCli api "orgs/$owner/teams/$slug" | ConvertFrom-Json } catch { }
        if (-not $team) {
            $team = GhJson POST "orgs/$owner/teams" @{ name = $slug; description = $teams[$slug]; privacy = 'closed' }
            Write-Host "  created @$owner/$slug"
        }
        $teamIds[$slug] = $team.id
        GhJson PUT "orgs/$owner/teams/$slug/repos/$owner/$name" @{ permission = 'push' } | Out-Null
    }
    # The operator plays requester, product owner, tech lead and platform/AI governance in the demo.
    foreach ($slug in 'product-owners', 'tech-leads', 'developers', 'platform', 'ai-governance', 'release-managers') {
        GhJson PUT "orgs/$owner/teams/$slug/memberships/$me" @{ role = 'maintainer' } | Out-Null
    }
    if ($SecondApprover) {
        foreach ($slug in 'developers', 'release-managers') {
            GhJson PUT "orgs/$owner/teams/$slug/memberships/$SecondApprover" @{ role = 'member' } | Out-Null
        }
        Write-Host "  @$SecondApprover -> developers (Gate 3), release-managers (Gate 4)"
    }
    Write-Host '  teams have write access; operator is a member of every team'
} else {
    Write-Warning 'Personal repository: teams are not available. Replace team handles in .github/CODEOWNERS with user handles.'
}

# ---------------------------------------------------------------- labels
Step 'Labels'
$labelText = Get-Content .github/labels.yml -Raw
$pattern = '(?ms)^- name:\s*(?<name>.+?)\s*\r?\n\s+color:\s*"?(?<color>[0-9a-fA-F]{6})"?\s*\r?\n\s+description:\s*"?(?<desc>.*?)"?\s*$'
$count = 0
foreach ($m in [regex]::Matches($labelText, $pattern)) {
    Invoke-GhCli label create $m.Groups['name'].Value --color $m.Groups['color'].Value --description $m.Groups['desc'].Value --force --repo $Repo | Out-Null
    $count++
}
Write-Host "  $count labels applied"

# ---------------------------------------------------------------- repository, security and Actions settings
Step 'Repository and security settings'
GhJson PATCH "repos/$Repo" @{
    delete_branch_on_merge = $true; allow_squash_merge = $true; allow_merge_commit = $false; allow_rebase_merge = $false
    has_wiki = $false; has_projects = $false
    security_and_analysis = @{
        secret_scanning = @{ status = 'enabled' }; secret_scanning_push_protection = @{ status = 'enabled' }
    }
} | Out-Null
try { Invoke-GhCli api -X PUT "repos/$Repo/vulnerability-alerts" | Out-Null; Invoke-GhCli api -X PUT "repos/$Repo/automated-security-fixes" | Out-Null } catch { Write-Warning $_ }
try { GhJson PATCH "repos/$Repo/code-scanning/default-setup" @{ state = 'configured'; query_suite = 'default' } | Out-Null; Write-Host '  CodeQL default setup: configured' } catch { Write-Warning "CodeQL default setup: $_" }
try {
    GhJson PUT "repos/$Repo/actions/permissions/workflow" @{ default_workflow_permissions = 'read'; can_approve_pull_request_reviews = $true } | Out-Null
    Write-Host '  secret scanning + push protection, Dependabot alerts/updates, read-only GITHUB_TOKEN, Actions may open PRs'
} catch {
    GhJson PUT "repos/$Repo/actions/permissions/workflow" @{ default_workflow_permissions = 'read'; can_approve_pull_request_reviews = $false } | Out-Null
    Write-Warning ("The organization does not allow GitHub Actions to create pull requests, so the gh-aw design stage " +
        "will push a branch with a 'create PR' link instead. An org owner can enable it in Org settings > Actions > General > " +
        "Workflow permissions > 'Allow GitHub Actions to create and approve pull requests'.")
}

# ---------------------------------------------------------------- environments
Step 'Environments (Gate 4)'
function Set-Environment([string]$EnvName, [object[]]$Reviewers, [bool]$PreventSelfReview) {
    $body = @{ deployment_branch_policy = @{ protected_branches = $false; custom_branch_policies = $true } }
    if ($Reviewers) { $body.reviewers = $Reviewers; $body.prevent_self_review = $PreventSelfReview }
    else { $body.reviewers = @() }
    GhJson PUT "repos/$Repo/environments/$EnvName" $body | Out-Null
    $policies = Invoke-GhCli api "repos/$Repo/environments/$EnvName/deployment-branch-policies" | ConvertFrom-Json
    if (-not ($policies.branch_policies | Where-Object name -eq 'main')) {
        GhJson POST "repos/$Repo/environments/$EnvName/deployment-branch-policies" @{ name = 'main'; type = 'branch' } | Out-Null
    }
}
$releaseReviewers = if ($teamIds['release-managers']) { @(@{ type = 'Team'; id = $teamIds['release-managers'] }) }
                    else { @(@{ type = 'User'; id = [int](Invoke-GhCli api user -q .id) }) }
$preventSelf = [bool]$SecondApprover
Set-Environment 'candidate' @() $false
Set-Environment 'production' $releaseReviewers $preventSelf
if ($Profile -eq 'regulated') { Set-Environment 'rollback' $releaseReviewers $preventSelf } else { Set-Environment 'rollback' @() $false }
Write-Host "  candidate: main only, no reviewers"
Write-Host "  production: main only, reviewers = release-managers, prevent self-review = $preventSelf"
Write-Host "  rollback: main only, $(if ($Profile -eq 'regulated') { 'reviewers = release-managers' } else { 'pre-approved runbook (no reviewers)' })"
if (-not $SecondApprover) {
    Write-Warning 'Single-operator demo mode: the operator can approve their own production deployments. Re-run with -SecondApprover <login> for real separation of duties.'
}

# ---------------------------------------------------------------- rulesets
Step 'Rulesets (Gate 3)'
$existing = if ($SkipRulesets) { @() } else { Invoke-GhCli api "repos/$Repo/rulesets" | ConvertFrom-Json }
foreach ($file in Get-ChildItem .github/rulesets/*.json) {
    if ($SkipRulesets) { Write-Host "  skipped $($file.Name) (-SkipRulesets)"; continue }
    $ruleset = Get-Content $file -Raw | ConvertFrom-Json -AsHashtable
    if ($Profile -eq 'regulated') {
        foreach ($rule in $ruleset.rules | Where-Object { $_.type -eq 'pull_request' }) { $rule.parameters.required_approving_review_count = 2 }
    }
    if ($BreakGlass -and $isOrg) {
        $ruleset.bypass_actors = @(@{ actor_type = 'OrganizationAdmin'; actor_id = 1; bypass_mode = 'pull_request' })
        Write-Warning 'Break-glass: organization admins can bypass via pull request (audited).'
    }
    $match = $existing | Where-Object name -eq $ruleset.name
    try {
        if ($match) { GhJson PUT "repos/$Repo/rulesets/$($match.id)" $ruleset | Out-Null; Write-Host "  updated '$($ruleset.name)'" }
        else { GhJson POST "repos/$Repo/rulesets" $ruleset | Out-Null; Write-Host "  created '$($ruleset.name)'" }
    } catch {
        # Some rule types (for example copilot_code_review) depend on plan and preview availability.
        $optional = 'copilot_code_review', 'code_scanning'
        Write-Warning "Ruleset rejected ($_). Retrying without optional rules: $($optional -join ', ')"
        $ruleset.rules = @($ruleset.rules | Where-Object { $_.type -notin $optional })
        if ($match) { GhJson PUT "repos/$Repo/rulesets/$($match.id)" $ruleset | Out-Null } else { GhJson POST "repos/$Repo/rulesets" $ruleset | Out-Null }
        Write-Warning 'Enable "Automatically request Copilot code review" and the code scanning merge rule in Settings > Rules.'
    }
}

# ---------------------------------------------------------------- variables
Step 'Loop variables'
$vars = [ordered]@{
    SDLC_ENABLED      = 'true'
    SDLC_AUTONOMY     = "$Autonomy"
    SDLC_PROFILE      = $Profile
    SDLC_REQUIRE_PLAN = $(if ($Profile -eq 'regulated') { 'true' } else { 'false' })
}
foreach ($k in $vars.Keys) { Invoke-GhCli variable set $k --body $vars[$k] --repo $Repo | Out-Null; Write-Host ("  {0,-18} {1}" -f $k, $vars[$k]) }

# ---------------------------------------------------------------- manual steps
Step 'Manual settings (no API yet). Run scripts/doctor.ps1 afterwards.'
@(
    "Org > Copilot > Policies: Copilot cloud agent enabled; 'Copilot CLI billed to the organization' allowed (gh-aw uses copilot-requests: write)",
    "Repo > Settings > Copilot > Cloud agent: keep 'Require approval for workflow runs' ON (human clicks 'Approve and run' on agent PRs)",
    "Repo > Settings > Copilot > Cloud agent > Firewall: keep the recommended allowlist (includes NuGet)",
    "Org > Copilot > Code review: keep 'Copilot can approve pull requests' OFF so Gate 3 stays human"
) | ForEach-Object { Write-Host "  [ ] $_" }
Write-Host "`nBootstrap complete." -ForegroundColor Green
