# ProtectYou Claims Modernisation — Root Terraform Composition (ADR-007, INF-B5, INF-S4)
# Deploys Azure Hub-Spoke Networking, Shared AKS Earmarked Node Pools, 5 Context PostgreSQL Instances,
# Shared Kafka Client Quotas, and HSM/WORM Security Plane via GitOps + OPA Policy-as-Code.

terraform {
  required_version = ">= 1.7.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.100"
    }
  }
}

provider "azurerm" {
  features {
    key_vault {
      purge_protection_enabled = true
    }
  }
}

module "hub_spoke_network" {
  source               = "./modules/hub-spoke-network"
  primary_location     = var.primary_location
  paired_dr_location   = var.paired_dr_location
  environment          = var.environment
  onprem_expressroute_id = var.onprem_expressroute_id
}

module "aks_workload_pools" {
  source                      = "./modules/aks-workload-pools"
  shared_aks_cluster_id       = var.shared_enterprise_aks_cluster_id
  aks_subnet_id               = module.hub_spoke_network.aks_spoke_subnet_id
  earmarked_claims_min_nodes  = var.earmarked_claims_min_nodes
  earmarked_claims_max_nodes  = var.earmarked_claims_max_nodes
  enable_spot_batch_pool      = true
}

module "postgresql_context" {
  source             = "./modules/postgresql-context"
  for_each           = toset(["claims-intake", "claims-adjudication", "claims-ledger", "partner-ecosystem", "privacy-dek-registry"])
  context_name       = each.key
  primary_location   = var.primary_location
  paired_dr_location = var.paired_dr_location
  data_subnet_id     = module.hub_spoke_network.data_pe_subnet_id
  cmk_key_vault_id   = module.security_hsm_worms.hsm_key_id
}

module "kafka_quotas" {
  source               = "./modules/kafka-quotas"
  kafka_cluster_id     = var.shared_enterprise_kafka_id
  ingress_mb_per_sec   = 25
  egress_mb_per_sec    = 50
  private_endpoint_id  = module.hub_spoke_network.data_pe_subnet_id
}

module "security_hsm_worms" {
  source             = "./modules/security-hsm-worms"
  primary_location   = var.primary_location
  paired_dr_location = var.paired_dr_location
  data_subnet_id     = module.hub_spoke_network.data_pe_subnet_id
  worm_retention_days = 3650
}
