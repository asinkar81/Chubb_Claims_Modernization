variable "primary_location" {
  type        = string
  description = "Primary Azure geopolitical region (3 AZ HA)."
  default     = "westeurope"
}

variable "paired_dr_location" {
  type        = string
  description = "Azure Paired Region within same regulatory boundary (AMB-02 / NFR-04-DR-RTO4h-RPO1h)."
  default     = "northeurope"
}

variable "environment" {
  type    = string
  default = "prod"
}

variable "onprem_expressroute_id" {
  type        = string
  description = "Resource ID of on-premises ExpressRoute circuit to PolicyMaster / ClaimsCore / Legacy DMS."
}

variable "shared_enterprise_aks_cluster_id" {
  type        = string
  description = "Enterprise Platform Shared Multi-Tenant AKS control plane resource ID (ADR-007)."
}

variable "shared_enterprise_kafka_id" {
  type        = string
  description = "Enterprise Platform Shared Kafka cluster resource ID (ADR-001)."
}

variable "earmarked_claims_min_nodes" {
  type    = number
  default = 3
}

variable "earmarked_claims_max_nodes" {
  type    = number
  default = 24
}
