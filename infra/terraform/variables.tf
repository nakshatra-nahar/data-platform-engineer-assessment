# infra/terraform/variables.tf
# Input variables for the data platform infrastructure

variable "location" {
  description = "Azure region for all resources"
  type        = string
  default     = "eastus"
}

variable "project_name" {
  description = "Project name used for resource naming (lowercase, no special chars)"
  type        = string
  default     = "bdldata"

  validation {
    condition     = can(regex("^[a-z0-9]+$", var.project_name))
    error_message = "Project name must be lowercase alphanumeric only."
  }
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be one of: dev, staging, prod."
  }
}

variable "storage_replication_type" {
  description = "Storage account replication type (LRS, GRS, ZRS)"
  type        = string
  default     = "LRS"

  validation {
    condition     = contains(["LRS", "GRS", "ZRS", "GZRS"], var.storage_replication_type)
    error_message = "Storage replication must be one of: LRS, GRS, ZRS, GZRS."
  }
}

variable "analytics_principal_id" {
  description = "Object ID of principal for read-only analytics access (optional)"
  type        = string
  default     = ""
}

# =============================================================================
# WORKSPACE-AWARE VARIABLES
# =============================================================================
# These can be overridden per workspace using .tfvars files:
# - dev.tfvars:     environment = "dev", storage_replication_type = "LRS"
# - staging.tfvars: environment = "staging", storage_replication_type = "LRS"
# - prod.tfvars:    environment = "prod", storage_replication_type = "GRS"
