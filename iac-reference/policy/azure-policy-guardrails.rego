# OPA / Conftest Policy-as-Code Guardrails (INF-G1, INF-G4, NFR-05-Zero-Trust-Security, NFR-07-Retention-10yr-Audit)
# Executed in GitOps CI/CD before `terraform apply` across Primary and Paired-Region DR environments.

package protectyou.claims.guardrails

deny[msg] {
  res := input.resource_changes[_]
  res.type == "azurerm_postgresql_flexible_server"
  res.change.after.public_network_access_enabled == true
  msg := sprintf("INF-G4/SEC-G1 VIOLATION: PostgreSQL Flexible Server %s must disable public_network_access_enabled", [res.address])
}

deny[msg] {
  res := input.resource_changes[_]
  res.type == "azurerm_postgresql_flexible_server"
  res.change.after.high_availability[_].mode != "ZoneRedundant"
  msg := sprintf("NFR-01/NFR-04 VIOLATION: PostgreSQL %s must enforce ZoneRedundant HA across 3 AZs", [res.address])
}

deny[msg] {
  res := input.resource_changes[_]
  res.type == "azurerm_storage_account"
  res.change.after.min_tls_version != "TLS1_2"
  res.change.after.min_tls_version != "TLS1_3"
  msg := sprintf("NFR-08 VIOLATION: Storage account %s must enforce min TLS 1.2/1.3", [res.address])
}

deny[msg] {
  res := input.resource_changes[_]
  res.type == "azurerm_storage_container_immutability_policy"
  res.change.after.immutability_period_in_days < 3650
  msg := sprintf("NFR-07 VIOLATION: WORM container %s requires >= 3650 days (10-year) retention", [res.address])
}

deny[msg] {
  res := input.resource_changes[_]
  res.type == "azurerm_kubernetes_cluster_node_pool"
  res.change.after.name == "claimscore"
  res.change.after.priority == "Spot"
  msg := "INF-G2/NFR-02 VIOLATION: Earmarked latency/CAT Claims pool must NOT use preemptible Spot VMs"
}
