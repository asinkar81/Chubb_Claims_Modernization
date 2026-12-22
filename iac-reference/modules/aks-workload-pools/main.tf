# Module: aks-workload-pools (INF-S2, INF-G2, ADR-007, PRN-02, PRN-08)
# Configures 3-AZ pre-warmed earmarked Claims node pools (PriorityClass, PDB, HPA) + Spot pool for async SFTP/batch jobs.
variable "shared_aks_cluster_id" { type = string }
variable "aks_subnet_id" { type = string }
variable "earmarked_claims_min_nodes" { type = number }
variable "earmarked_claims_max_nodes" { type = number }
variable "enable_spot_batch_pool" { type = bool }

resource "azurerm_kubernetes_cluster_node_pool" "claims_earmarked" {
  name                  = "claimscore"
  kubernetes_cluster_id = var.shared_aks_cluster_id
  vm_size               = "Standard_D8s_v5"
  vnet_subnet_id        = var.aks_subnet_id
  zones                 = ["1", "2", "3"]
  enable_auto_scaling   = true
  min_count             = var.earmarked_claims_min_nodes
  max_count             = var.earmarked_claims_max_nodes
  priority              = "Regular"
}

resource "azurerm_kubernetes_cluster_node_pool" "claims_spot_async" {
  count                 = var.enable_spot_batch_pool ? 1 : 0
  name                  = "claimsspot"
  kubernetes_cluster_id = var.shared_aks_cluster_id
  vm_size               = "Standard_D4s_v5"
  vnet_subnet_id        = var.aks_subnet_id
  zones                 = ["1", "2", "3"]
  enable_auto_scaling   = true
  min_count             = 0
  max_count             = 8
  priority              = "Spot"
  eviction_policy       = "Delete"
}
