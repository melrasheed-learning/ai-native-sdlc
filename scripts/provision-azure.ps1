#Requires -Version 7.2
<#
.SYNOPSIS
  Provisions the Azure side of the AI-native SDLC starter kit and wires it to GitHub without secrets.

.DESCRIPTION
  1. Reads the repository's immutable owner/repo IDs (used in the OIDC subjects).
  2. Deploys infra/main.bicep: Log Analytics, Application Insights, ACR, Container Apps (multiple revisions),
     and three user-assigned identities (app, deployer, monitor) with federated credentials.
  3. Stores the outputs as GitHub Actions *variables* (no secrets are created).

.EXAMPLE
  ./scripts/provision-azure.ps1 -Location swedencentral -ResourceGroup rg-ai-native-sdlc
#>
[CmdletBinding()]
param(
    [string]$Repo,
    [string]$Location = 'swedencentral',
    [string]$ResourceGroup = 'rg-ai-native-sdlc',
    [string]$Prefix = 'aisdlc',
    [string]$SubscriptionId
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

function Invoke-Native([scriptblock]$Command) {
    $output = & $Command
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $Command" }
    return $output
}

if (-not $Repo) { $Repo = Invoke-Native { gh repo view --json nameWithOwner -q .nameWithOwner } }
if ($SubscriptionId) { Invoke-Native { az account set --subscription $SubscriptionId } | Out-Null }
$account = Invoke-Native { az account show -o json } | ConvertFrom-Json
Write-Host "Subscription: $($account.name) ($($account.id))" -ForegroundColor Cyan

$repoInfo = Invoke-Native { gh api "repos/$Repo" } | ConvertFrom-Json
$oidc = Invoke-Native { gh api "repos/$Repo/actions/oidc/customization/sub" } | ConvertFrom-Json
$immutable = [bool]$oidc.use_immutable_subject
Write-Host "Repository: $Repo (owner id $($repoInfo.owner.id), repo id $($repoInfo.id)); immutable OIDC subjects: $immutable" -ForegroundColor Cyan

Invoke-Native { az group create -n $ResourceGroup -l $Location --tags workload=ai-native-sdlc "repository=$Repo" -o none } | Out-Null

Write-Host 'Deploying infra/main.bicep (5-8 minutes)...' -ForegroundColor Cyan
$deployment = "ai-native-sdlc-$(Get-Date -Format yyyyMMddHHmmss)"
$outputs = Invoke-Native {
    az deployment group create -g $ResourceGroup -n $deployment -f infra/main.bicep `
        -p location=$Location prefix=$Prefix githubOwner=$($repoInfo.owner.login) githubOwnerId=$($repoInfo.owner.id) `
           githubRepo=$($repoInfo.name) githubRepoId=$($repoInfo.id) useImmutableSubjects=$($immutable.ToString().ToLower()) `
        --query properties.outputs -o json
} | ConvertFrom-Json

$variables = [ordered]@{
    AZURE_TENANT_ID          = $outputs.tenantId.value
    AZURE_SUBSCRIPTION_ID    = $outputs.subscriptionId.value
    AZURE_RESOURCE_GROUP     = $outputs.resourceGroup.value
    AZURE_DEPLOYER_CLIENT_ID = $outputs.deployerClientId.value
    AZURE_MONITOR_CLIENT_ID  = $outputs.monitorClientId.value
    ACR_NAME                 = $outputs.acrName.value
    ACR_LOGIN_SERVER         = $outputs.acrLoginServer.value
    CONTAINER_APP_NAME       = $outputs.containerAppName.value
    CONTAINER_APP_FQDN       = $outputs.containerAppFqdn.value
    ACA_ENV_DOMAIN           = $outputs.environmentDomain.value
    LA_WORKSPACE_ID          = $outputs.logAnalyticsWorkspaceId.value
    APPINSIGHTS_NAME         = $outputs.appInsightsName.value
}
foreach ($name in $variables.Keys) {
    Invoke-Native { gh variable set $name --body "$($variables[$name])" --repo $Repo } | Out-Null
    Write-Host ("  {0,-26} {1}" -f $name, $variables[$name])
}
Write-Host "Done. App: https://$($variables.CONTAINER_APP_FQDN) (placeholder image until the first deploy)." -ForegroundColor Green
