# infra/terraform/main.tf
# Data Platform Assessment - Azure Infrastructure
# Resources: Storage Account + Container + Least-Privilege RBAC

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
  }

  # ==========================================================================
  # REMOTE STATE CONFIGURATION (commented out - enable for production)
  # ==========================================================================
  # backend "azurerm" {
  #   resource_group_name  = "tfstate-rg"
  #   storage_account_name = "bdltfstate"
  #   container_name       = "tfstate"
  #   key                  = "data-platform.tfstate"
  # }
  #
  # STATE MANAGEMENT NOTES:
  # - Use Azure Blob Storage backend for remote state (encrypted at rest)
  # - Enable state locking via Azure blob lease to prevent concurrent applies
  # - Use separate storage account for state (not the data lake)
  #
  # WORKSPACES:
  # - Use Terraform workspaces to manage environments: dev, staging, prod
  # - terraform workspace new dev / terraform workspace select prod
  # - State files stored as: env:<workspace>/data-platform.tfstate
  # - Variables can reference workspace: var.env == terraform.workspace
  # ==========================================================================
}

provider "azurerm" {
  features {
    resource_group {
      prevent_deletion_if_contains_resources = false
    }
  }
}

# =============================================================================
# DATA SOURCES
# =============================================================================

# Get current client configuration for RBAC assignments
data "azurerm_client_config" "current" {}

# =============================================================================
# RESOURCE GROUP
# =============================================================================

resource "azurerm_resource_group" "rg" {
  name     = "${var.project_name}-${var.environment}-rg"
  location = var.location

  tags = {
    Environment = var.environment
    Project     = var.project_name
    ManagedBy   = "Terraform"
  }
}

# =============================================================================
# STORAGE ACCOUNT (Data Lake)
# =============================================================================

resource "azurerm_storage_account" "datalake" {
  name                     = "${var.project_name}${var.environment}store"
  resource_group_name      = azurerm_resource_group.rg.name
  location                 = azurerm_resource_group.rg.location
  account_tier             = "Standard"
  account_replication_type = var.storage_replication_type

  # Security settings
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = true  # Required for some tools; consider disabling in prod

  # Enable hierarchical namespace for Data Lake Gen2
  is_hns_enabled = true

  # Blob properties
  blob_properties {
    versioning_enabled = true

    delete_retention_policy {
      days = 7
    }

    container_delete_retention_policy {
      days = 7
    }
  }

  tags = {
    Environment = var.environment
    Project     = var.project_name
    ManagedBy   = "Terraform"
  }
}

# =============================================================================
# STORAGE CONTAINERS (Bronze/Silver/Gold layers)
# =============================================================================

resource "azurerm_storage_container" "raw" {
  name                  = "raw"
  storage_account_name  = azurerm_storage_account.datalake.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "curated" {
  name                  = "curated"
  storage_account_name  = azurerm_storage_account.datalake.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "processed" {
  name                  = "processed"
  storage_account_name  = azurerm_storage_account.datalake.name
  container_access_type = "private"
}

# =============================================================================
# MANAGED IDENTITY (for pipeline execution)
# =============================================================================

resource "azurerm_user_assigned_identity" "pipeline_identity" {
  name                = "${var.project_name}-${var.environment}-pipeline-mi"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name

  tags = {
    Environment = var.environment
    Project     = var.project_name
    Purpose     = "Pipeline execution identity"
  }
}

# =============================================================================
# RBAC ROLE ASSIGNMENTS (Least Privilege)
# =============================================================================

# Grant pipeline identity "Storage Blob Data Contributor" on specific containers
# This allows read/write to blobs but NOT management operations

# Raw container - read/write for ingestion
resource "azurerm_role_assignment" "pipeline_raw_contributor" {
  scope                = azurerm_storage_container.raw.resource_manager_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_user_assigned_identity.pipeline_identity.principal_id
}

# Curated container - read/write for transformed data
resource "azurerm_role_assignment" "pipeline_curated_contributor" {
  scope                = azurerm_storage_container.curated.resource_manager_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_user_assigned_identity.pipeline_identity.principal_id
}

# Processed container - read/write for final output
resource "azurerm_role_assignment" "pipeline_processed_contributor" {
  scope                = azurerm_storage_container.processed.resource_manager_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_user_assigned_identity.pipeline_identity.principal_id
}

# =============================================================================
# OPTIONAL: Read-only role for analytics/reporting users
# =============================================================================

# Uncomment and set principal_object_id to grant read access
# resource "azurerm_role_assignment" "analytics_reader" {
#   count                = var.analytics_principal_id != "" ? 1 : 0
#   scope                = azurerm_storage_account.datalake.id
#   role_definition_name = "Storage Blob Data Reader"
#   principal_id         = var.analytics_principal_id
# }

# =============================================================================
# LIFECYCLE MANAGEMENT (cost optimization)
# =============================================================================

resource "azurerm_storage_management_policy" "lifecycle" {
  storage_account_id = azurerm_storage_account.datalake.id

  rule {
    name    = "archive-old-raw-data"
    enabled = true

    filters {
      prefix_match = ["raw/"]
      blob_types   = ["blockBlob"]
    }

    actions {
      base_blob {
        tier_to_cool_after_days_since_modification_greater_than    = 30
        tier_to_archive_after_days_since_modification_greater_than = 90
        delete_after_days_since_modification_greater_than          = 365
      }
    }
  }

  rule {
    name    = "cleanup-old-processed-data"
    enabled = true

    filters {
      prefix_match = ["processed/"]
      blob_types   = ["blockBlob"]
    }

    actions {
      base_blob {
        tier_to_cool_after_days_since_modification_greater_than = 60
        delete_after_days_since_modification_greater_than       = 180
      }
    }
  }
}
