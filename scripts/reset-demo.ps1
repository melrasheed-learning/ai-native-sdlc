#Requires -Version 7.2
<#
.SYNOPSIS
  Prepare or tidy up a demo of the AI-native SDLC loop. Conservative: it closes items, it never deletes them.

.EXAMPLE
  pwsh scripts/reset-demo.ps1                         # before: kill switch on, L4, normal-traffic baseline
  pwsh scripts/reset-demo.ps1 -Since '2026-12-01T09:00:00Z' -NoTraffic   # after: close demo items created since then
#>
[CmdletBinding()]
param(
    [string]$Repo,
    [datetime]$Since,
    [ValidateRange(1, 4)][int]$Autonomy = 4,
    [switch]$NoTraffic
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not $Repo) { $Repo = (& gh repo view --json nameWithOwner -q .nameWithOwner) }

Write-Host "Loop variables" -ForegroundColor Cyan
& gh variable set SDLC_ENABLED --body true --repo $Repo
& gh variable set SDLC_AUTONOMY --body "$Autonomy" --repo $Repo
Write-Host "  SDLC_ENABLED=true, SDLC_AUTONOMY=$Autonomy"

if ($Since) {
    $cutoff = $Since.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    Write-Host "Closing demo items created since $cutoff" -ForegroundColor Cyan
    foreach ($label in 'intent', 'incident', 'sdlc:build-task') {
        $items = & gh issue list --repo $Repo --state open --label $label --search "created:>=$cutoff" --json number,title --limit 100 | ConvertFrom-Json
        foreach ($item in $items) {
            & gh issue close $item.number --repo $Repo --reason 'not planned' --comment 'Closed by reset-demo.ps1 after a demo run.' | Out-Null
            Write-Host "  closed issue #$($item.number) $($item.title)"
        }
    }
    $prs = & gh pr list --repo $Repo --state open --search "created:>=$cutoff" --json number,title,labels --limit 100 | ConvertFrom-Json
    foreach ($pr in $prs) {
        & gh pr close $pr.number --repo $Repo --comment 'Closed by reset-demo.ps1 after a demo run.' --delete-branch | Out-Null
        Write-Host "  closed PR #$($pr.number) $($pr.title)"
    }
}

$fqdn = (& gh variable get CONTAINER_APP_FQDN --repo $Repo)
if ($fqdn) {
    try { $version = (Invoke-RestMethod "https://$fqdn/version" -TimeoutSec 15).version } catch { $version = 'unreachable' }
    Write-Host "Production: https://$fqdn (release $version)" -ForegroundColor Cyan
    if (-not $NoTraffic -and $version -ne 'unreachable') {
        Write-Host 'Sending normal customer traffic to build a baseline (2 minutes)...'
        python ops/monitor/traffic.py --base "https://$fqdn" --profile normal --requests 120 --seconds 120
    }
}
Write-Host "Ready. Next: pwsh scripts/doctor.ps1" -ForegroundColor Green
