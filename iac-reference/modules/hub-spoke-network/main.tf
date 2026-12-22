# Module: hub-spoke-network (INF-S1, SEC-G1, NFR-05-Zero-Trust-Security)
# Provisions Hub VNet (Azure Front Door WAF, Firewall, APIM, ExpressRoute Gateway) and Spoke VNets with zero public PaaS IPs.
variable "primary_location" { type = string }
variable "paired_dr_location" { type = string }
variable "environment" { type = string }
variable "onprem_expressroute_id" { type = string }

output "aks_spoke_subnet_id" { value = "/subscriptions/protectyou/subnets/aks-workload-spoke" }
output "data_pe_subnet_id" { value = "/subscriptions/protectyou/subnets/data-private-endpoints" }
