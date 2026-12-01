// Envio de logs de plataforma ao Log Analytics. Sem isto o workspace recebe apenas a
// telemetria do Application Insights (a Function), e execução/falha de job do
// Databricks não chega ao Azure Monitor — fica só na UI do Databricks.
@description('Resource ID do Log Analytics que recebe os logs')
param logAnalyticsId string
@description('Resource ID do workspace Databricks')
param databricksWorkspaceId string
@description('Resource ID do namespace Event Hubs')
param eventHubNamespaceId string

// Categorias escolhidas, não todas: cada uma custa ingestão no Log Analytics (ver
// FinOps). `jobs` e `clusters` cobrem a execução e o provisionamento do pipeline,
// `notebook` o comando executado e `unityCatalog` o acesso ao dado governado — que é
// a trilha de auditoria das colunas de PII.
var databricksCategories = [
  'jobs'
  'clusters'
  'notebook'
  'unityCatalog'
]

resource dbw 'Microsoft.Databricks/workspaces@2024-05-01' existing = {
  name: last(split(databricksWorkspaceId, '/'))
}

resource ehNamespace 'Microsoft.EventHub/namespaces@2024-01-01' existing = {
  name: last(split(eventHubNamespaceId, '/'))
}

resource databricksDiagnostics 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: 'to-log-analytics'
  scope: dbw
  properties: {
    workspaceId: logAnalyticsId
    logs: [for category in databricksCategories: {
      category: category
      enabled: true
    }]
  }
}

resource eventHubDiagnostics 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: 'to-log-analytics'
  scope: ehNamespace
  properties: {
    workspaceId: logAnalyticsId
    logs: [
      {
        category: 'OperationalLogs'
        enabled: true
      }
      // Falhas de autenticação e de conexão do produtor/consumidor aparecem aqui — é
      // o primeiro lugar a olhar quando a ingestão para de entregar evento.
      {
        category: 'KafkaUserErrorLogs'
        enabled: true
      }
    ]
    metrics: [
      {
        category: 'AllMetrics'
        enabled: true
      }
    ]
  }
}
