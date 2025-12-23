# infra/terraform/outputs.tf
# Output values for the data platform infrastructure

output "resource_group_name" {
  description = "Name of the resource group"
  value       = azurerm_resource_group.rg.name
}

output "resource_group_id" {
  description = "ID of the resource group"
  value       = azurerm_resource_group.rg.id
}

output "storage_account_name" {
  description = "Name of the storage account"
  value       = azurerm_storage_account.datalake.name
}

output "storage_account_id" {
  description = "ID of the storage account"
  value       = azurerm_storage_account.datalake.id
}

output "storage_primary_blob_endpoint" {
  description = "Primary blob endpoint URL"
  value       = azurerm_storage_account.datalake.primary_blob_endpoint
}

output "storage_primary_dfs_endpoint" {
  description = "Primary Data Lake Storage Gen2 endpoint URL"
  value       = azurerm_storage_account.datalake.primary_dfs_endpoint
}

output "container_raw_name" {
  description = "Name of the raw data container"
  value       = azurerm_storage_container.raw.name
}

output "container_curated_name" {
  description = "Name of the curated data container"
  value       = azurerm_storage_container.curated.name
}

output "container_processed_name" {
  description = "Name of the processed data container"
  value       = azurerm_storage_container.processed.name
}

output "pipeline_identity_client_id" {
  description = "Client ID of the pipeline managed identity"
  value       = azurerm_user_assigned_identity.pipeline_identity.client_id
}

output "pipeline_identity_principal_id" {
  description = "Principal ID of the pipeline managed identity (for RBAC)"
  value       = azurerm_user_assigned_identity.pipeline_identity.principal_id
}

# =============================================================================
# CONNECTION STRING (marked sensitive - use managed identity in production)
# =============================================================================

output "storage_connection_string" {
  description = "Storage account connection string (sensitive - prefer managed identity)"
  value       = azurerm_storage_account.datalake.primary_connection_string
  sensitive   = true
}
