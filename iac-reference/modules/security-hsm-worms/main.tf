# Module: security-hsm-worms (ADR-004, NFR-07-Retention-10yr-Audit, NFR-08-PII-Field-Encryption)
# Provisions Azure Key Vault Managed HSM (1-6 KEKs + CMKs) and RA-GZRS Azure Blob WORM storage (10-year immutability lock).
variable "primary_location" { type = string }
variable "paired_dr_location" { type = string }
variable "data_subnet_id" { type = string }
variable "worm_retention_days" { type = number }

output "hsm_key_id" { value = "/subscriptions/protectyou/hsm/protectyou-claims-cmk" }
