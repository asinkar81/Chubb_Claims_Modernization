# D3 — Security Architecture (ProtectYou Insurance)

> `[WORKING DRAFT — Phase 1 Seed | Finalized in Phase 3B after ADR-001..ADR-007]`  
> Captures Phase 1 zero-trust, IAM, encryption, crypto-shredding, and compliance seeds prior to Phase 3B/3C authoring.

---

## 1. Zero-Trust & Shared-Tenancy Microsegmentation Seeds (`NFR-05-Zero-Trust-Security`, `ADR-007`)
- `[WORKING DRAFT]`: Azure Front Door WAF + APIM JWT validation (`Entra ID` / `Entra External ID`) + Hub-Spoke VNet with Azure Firewall, NSGs, and Private Endpoints for all PaaS stores (zero public DB/Kafka/Key Vault endpoints).
- `[WORKING DRAFT — Shared Enterprise AKS & Kafka Isolation]`: Namespace isolation per bounded context (`claims-intake`, `claims-adjudication`, `claims-ledger`, `fraud-intelligence`, `partner-ecosystem`), Calico/Cilium `NetworkPolicies`, `Istio STRICT mTLS` with workload SPIFFE identities, Kafka `SASL_OAUTHBEARER` (Entra Workload Identity) over Private Link + TLS 1.3 with per-context topic ACLs, tokenized `actor_id` attribution in event envelopes (`NFR-07-Retention-10yr-Audit`), and heightened SOX repo `CODEOWNERS` (2+ approvers incl. Finance/SOX peer) isolated to the `claims-ledger` context repository (`Squad 3`, `ADR-002`).

---

## 2. Persona IAM, RBAC/ABAC & SOX Separation of Duties (`PER-01`–`PER-07`)
- `[WORKING DRAFT]`:
  - `PER-01-Claimant`: `Entra External ID` OIDC, claim-owner scoped reads/FNOL.
  - `PER-02-Intake-Agent` & `PER-03-Claims-Adjuster`: `Entra ID` RBAC/ABAC scoped by `market_id` and tiered monetary reserve/payout caps; mandatory human `actor_id` attribution for `CoverageDenied` and above-cap reserves.
  - `PER-04-SIU-Investigator` & `PER-07-Finance-Compliance-Regulator`: `Entra ID PIM` (just-in-time elevation) + SOX maker-checker SoD on `claims-ledger` disbursements and reconciliation.
  - `PER-05-Repairer-Surveyor` & `PER-06-Legal-Recovery-Partner`: APIM OAuth2 client credentials / mTLS scoped strictly to assigned dispatches and `market_id`.

---

## 3. Field-Level Encryption, Crypto-Shredding & Transitional PGP (`NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`)
- `[WORKING DRAFT — KEK/DEK & Key Registry Scalability]`: TLS 1.3 externally (`min TLS 1.2` for legacy partner HTTPS/webhooks; `SSH-2` for transitional SFTP) + AES-256 CMK at rest + Envelope encryption (**`1–6` Azure Key Vault Managed HSM KEKs** wrapping long-lived 10-year **`(subject_id, claim_id)` AES-256-GCM DEKs in an isolated `subject_dek_registry` PostgreSQL store**—~1–2 GB across 10M records, never millions of Key Vault objects). KEK rotation re-wraps `subject_dek_registry` rows without touching 10-year WORM blobs.
- `[WORKING DRAFT — Enterprise Consent & GDPR Erasure (JRN-06-GDPR-Erasure-Retention)]`: AS-IS **Enterprise Consent & Privacy Hub** captures DSAR requests and emits `SubjectErasureRequested`; Claims checks `legal_hold_flag` (SIU `PER-04-SIU-Investigator` / Litigation `PER-06-Legal-Recovery-Partner`), shreds DEK in `subject_dek_registry`, emits `SubjectErased` to evict bounded-TTL consumer DEK caches, and leaves non-PII financial ledger rows (`INDEMNITY`/`ALAE`) and SHA-256 `claim_event_stream` chains intact (`ADR-004` `4.90` vs. `3.95` Externalized PII Vault, rejecting `2.25` Log Compaction and `2.10` WORM/Topic Rewrite); zero plaintext PII in Kafka keys, headers, or DLQs.
- `[WORKING DRAFT — Transitional PGP Boundary]`: Do **not** use PGP internally (incompatible with per-subject DEK crypto-shredding and `< 200ms`/`300ms` SLAs). Permit OpenPGP file-level encryption/signing **strictly as a transitional boundary control** for legacy SFTP partner batch drops inside `partner-gateway-acl-service`, retiring as partners migrate to REST/TLS 1.3.

---

## 4. Threat Model (STRIDE), Sentinel SIEM & 6-Market Matrix *(To Finalize in Phase 3B/3C)*
- `[WORKING DRAFT]`: STRIDE DFD (`Phase 3C`), concrete **Microsoft Sentinel KQL** detection rules for top 3 STRIDE threats (`SEC-G4`), SOX ITGC 4-pillar control mapping (`SEC-S5`), and 6-market compliance matrix (`MKT-01`–`MKT-06`, `SEC-G5`).
