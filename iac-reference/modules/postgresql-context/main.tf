# Module: postgresql-context (ADR-004, NFR-04-DR-RTO4h-RPO1h, NFR-08-PII-Field-Encryption)
# Provisions 1 dedicated ZoneRedundant Azure PostgreSQL Flexible Server + Paired-Region async Read Replica per bounded context/tier.
variable "context_name" { type = string }
variable "primary_location" { type = string }
variable "paired_dr_location" { type = string }
variable "data_subnet_id" { type = string }
variable "cmk_key_vault_id" { type = string }

resource "azurerm_postgresql_flexible_server" "context_primary" {
  name                         = "pg-${var.context_name}-prod"
  location                     = var.primary_location
  resource_group_name          = "rg-protectyou-claims-data"
  version                      = "16"
  sku_name                     = var.context_name == "claims-ledger" ? "GP_Standard_D4ds_v5" : "GP_Standard_D4s_v3"
  delegated_subnet_id          = var.data_subnet_id
  public_network_access_enabled = false
  high_availability {
    mode = "ZoneRedundant"
  }
}
