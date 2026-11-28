// AI-native SDLC starter kit: runtime and monitoring for the claims-status demo app.
// Everything the pipeline needs, with no stored secrets: GitHub Actions reaches Azure through OIDC
// federated credentials on user-assigned identities, and each identity is bound to a GitHub environment
// (deployer) or to the default branch (monitor).
targetScope = 'resourceGroup'

@description('Azure region for all resources.')
param location string = resourceGroup().location

@description('Short prefix for resource names (lowercase letters and digits).')
@maxLength(10)
param prefix string = 'aisdlc'

@description('GitHub organization or user that owns the repository.')
param githubOwner string

@description('Numeric GitHub owner ID (immutable OIDC subject).')
param githubOwnerId string

@description('GitHub repository name.')
param githubRepo string

@description('Numeric GitHub repository ID (immutable OIDC subject).')
param githubRepoId string

@description('GitHub environments whose jobs may deploy (each gets a federated credential on the deployer identity).')
param deployEnvironments array = [
  'candidate'
  'production'
  'rollback'
]

@description('Initial container image. The deploy workflow replaces it with the app image built from this repository.')
param initialImage string = 'mcr.microsoft.com/dotnet/samples:aspnetapp'

@description('True when the repository uses GitHub immutable OIDC subjects (default for repositories created after 2026-07-15).')
param useImmutableSubjects bool = true

var suffix = uniqueString(resourceGroup().id, githubRepoId)
var names = {
  logs: 'log-${prefix}-${suffix}'
  insights: 'appi-${prefix}-${suffix}'
  registry: toLower('acr${prefix}${suffix}')
  environment: 'cae-${prefix}-${suffix}'
  app: 'ca-claims-${suffix}'
  appIdentity: 'id-${prefix}-app'
  deployerIdentity: 'id-${prefix}-deployer'
  monitorIdentity: 'id-${prefix}-monitor'
}
var subjectPrefix = useImmutableSubjects
  ? 'repo:${githubOwner}@${githubOwnerId}/${githubRepo}@${githubRepoId}'
  : 'repo:${githubOwner}/${githubRepo}'
var githubIssuer = 'https://token.actions.githubusercontent.com'
var roles = {
  acrPull: '7f951dda-4ed3-4680-a7ca-43fe172d538d'
  acrPush: '8311e382-0749-4cb8-b61a-304f252e45ec'
  contributor: 'b24988ac-6180-42a0-ab88-20f7382dd24c'
  logAnalyticsReader: '73c42c96-874c-492b-b04d-ab87d138a893'
  monitoringReader: '43d0d8ad-25c7-4714-9337-8ba259a9fe05'
}
var tags = {
  workload: 'ai-native-sdlc'
  repository: '${githubOwner}/${githubRepo}'
}

// ---------- Observability ----------
resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: names.logs
  location: location
  tags: tags
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource insights 'Microsoft.Insights/components@2020-02-02' = {
  name: names.insights
  location: location
  tags: tags
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logs.id
    IngestionMode: 'LogAnalytics'
  }
}

// ---------- Registry and identities ----------
resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: names.registry
  location: location
  tags: tags
  sku: { name: 'Basic' }
  properties: {
    adminUserEnabled: false
  }
}

resource appIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: names.appIdentity
  location: location
  tags: tags
}

resource deployerIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: names.deployerIdentity
  location: location
  tags: tags
}

resource monitorIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: names.monitorIdentity
  location: location
  tags: tags
}

// Federated credentials on one identity must be created one at a time.
@batchSize(1)
resource deployerCredentials 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = [
  for envName in deployEnvironments: {
    parent: deployerIdentity
    name: 'github-env-${envName}'
    properties: {
      issuer: githubIssuer
      subject: '${subjectPrefix}:environment:${envName}'
      audiences: ['api://AzureADTokenExchange']
    }
  }
]

resource monitorCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: monitorIdentity
  name: 'github-main'
  properties: {
    issuer: githubIssuer
    subject: '${subjectPrefix}:ref:refs/heads/main'
    audiences: ['api://AzureADTokenExchange']
  }
}

// ---------- Runtime ----------
resource environment 'Microsoft.App/managedEnvironments@2026-01-01' = {
  name: names.environment
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource app 'Microsoft.App/containerApps@2026-01-01' = {
  name: names.app
  location: location
  tags: union(tags, { 'azd-service-name': 'claims-status' })
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${appIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      // Multiple revisions: each release lands at 0% traffic as "candidate", is smoke-tested, and only the
      // production environment approval (Gate 4) shifts traffic. Rollback = shift traffic back.
      activeRevisionsMode: 'Multiple'
      ingress: {
        external: true
        targetPort: 8080
        transport: 'auto'
        allowInsecure: false
        traffic: [
          {
            latestRevision: true
            weight: 100
          }
        ]
      }
      registries: [
        {
          server: registry.properties.loginServer
          identity: appIdentity.id
        }
      ]
      secrets: [
        {
          name: 'appinsights-connection-string'
          value: insights.properties.ConnectionString
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'claims-status'
          image: initialImage
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
          env: [
            {
              name: 'APPLICATIONINSIGHTS_CONNECTION_STRING'
              secretRef: 'appinsights-connection-string'
            }
            {
              name: 'APP_VERSION'
              value: 'bootstrap'
            }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 2
      }
    }
  }
  dependsOn: [
    appAcrPull
  ]
}

// ---------- Role assignments (least privilege per identity) ----------
resource appAcrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, appIdentity.id, roles.acrPull)
  scope: registry
  properties: {
    principalId: appIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.acrPull)
  }
}

resource deployerAcrPush 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, deployerIdentity.id, roles.acrPush)
  scope: registry
  properties: {
    principalId: deployerIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.acrPush)
  }
}

// The deployer manages revisions, labels and traffic in this resource group only. Tighten to the app and
// environment resources if your platform team prefers (see docs/governance.md).
resource deployerContributor 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(resourceGroup().id, deployerIdentity.id, roles.contributor)
  properties: {
    principalId: deployerIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.contributor)
  }
}

// The monitor can read telemetry and nothing else: detection never holds deployment rights.
resource monitorLogReader 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(logs.id, monitorIdentity.id, roles.logAnalyticsReader)
  scope: logs
  properties: {
    principalId: monitorIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.logAnalyticsReader)
  }
}

resource monitorMetricsReader 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(resourceGroup().id, monitorIdentity.id, roles.monitoringReader)
  properties: {
    principalId: monitorIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.monitoringReader)
  }
}

// ---------- Outputs consumed by scripts/provision-azure.ps1 (stored as GitHub variables, not secrets) ----------
output tenantId string = subscription().tenantId
output subscriptionId string = subscription().subscriptionId
output resourceGroup string = resourceGroup().name
output acrName string = registry.name
output acrLoginServer string = registry.properties.loginServer
output containerAppName string = app.name
output containerAppFqdn string = app.properties.configuration.ingress.fqdn
output environmentDomain string = environment.properties.defaultDomain
output logAnalyticsWorkspaceId string = logs.properties.customerId
output appInsightsName string = insights.name
output deployerClientId string = deployerIdentity.properties.clientId
output monitorClientId string = monitorIdentity.properties.clientId
