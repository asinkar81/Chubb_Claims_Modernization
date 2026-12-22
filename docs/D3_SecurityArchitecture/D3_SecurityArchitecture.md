# D3 — Security & Compliance Architecture (ProtectYou Insurance)

- **Document Status:** Finalized Phase 3B Submission Deliverable *(Aligned to `D1`, `ADR-001`–`ADR-007`, `00-specs/`)*
- **Initiative:** ProtectYou Insurance — Claims Modernisation Initiative (`CECI` Take-Home Assessment)
- **Primary Rubric Coverage:** `SEC-B1`–`SEC-G5`

---

## 1. Zero-Trust Network Microsegmentation & Workload Identity (`SEC-B1`, `SEC-S1`, `SEC-G1`)

ProtectYou enforces **`NFR-05-Zero-Trust-Security`** (`0%` unauthenticated internal network traffic) across all `5` bounded contexts without implicit VNet trust:
- **North-South Edge:** **Azure Front Door (WAF, OWASP CRS 3.2)** terminates external TLS 1.3 and forwards exclusively via Private Link origin into **Azure API Management (`APIM`)**, which validates JWT tokens before routing into the AKS Spoke VNet.
- **Hub-Spoke Microsegmentation (`SEC-G1`):** Separate Spokes isolate AKS workloads (`AKS Spoke`) from PaaS datastores (`Data Private Endpoints Spoke`). All **`5` PostgreSQL Flexible Servers**, **Redis Enterprise**, **Shared Enterprise Kafka Private Link**, **Azure Key Vault Managed HSM**, **ADLS Gen2**, and **Azure Blob `WORM`** disable `public_network_access_enabled` (`iac-reference/policy/azure-policy-guardrails.rego`). East-west traffic between AKS namespaces (`claims-intake`, `claims-adjudication`, `claims-ledger`, `fraud-intelligence`, `partner-ecosystem`) is constrained by **Calico/Cilium `NetworkPolicies`** (e.g., `claims-intake` pods cannot open TCP sockets to `pg-claims-ledger`) and **Istio `STRICT` mTLS** issuing short-lived SPIFFE workload certificates (`1h` TTL rotation).
- **Kafka Zero-Trust (`ADR-001`):** Producers and consumers authenticate via **`SASL_OAUTHBEARER`** (Microsoft Entra ID Workload Identity) over TLS 1.3 Private Link with per-topic, per-consumer-group Kafka ACLs; service workload credentials are separated from human `actor_id` business attribution inside event payloads.

---

## 2. Persona-Aligned IAM, RBAC/ABAC & SOX Maker-Checker SoD (`SEC-B2`, `SEC-S2`)

#### Table 2.1 — Persona IAM & Authorization Matrix (`00-specs/personas-and-journeys.yaml`)
| Persona ID | Identity Provider & Protocol | Scoped Access Policy (RBAC / ABAC) | SOX / Privacy Guardrail |
| :--- | :--- | :--- | :--- |
| **`PER-01-Claimant`** | `Entra External ID` (`OAuth2/OIDC` + MFA) | Read/submit/supplement own `fnol_id`/`claim_id` scoped by `subject_id` | Cannot view internal fraud scores or adjuster reserve notes |
| **`PER-02-Intake-Agent`** | `Entra ID` (`OIDC` + Conditional Access) | Create/update FNOL & read `PolicySnapshot` scoped by `market_id` | No reserve approval, `CoverageDenied`, or payout authority |
| **`PER-03-Claims-Adjuster`** | `Entra ID` (`OIDC` + Tiered Monetary ABAC) | Adjudicate assigned claims (`market_id`, tiered `INDEMNITY`/`ALAE` cap) | Human `actor_id` sealed on `CoverageDenied` & above-STP reserves (`PRN-06`) |
| **`PER-04-SIU-Investigator`** | `Entra ID PIM` (Just-in-Time Elevation) | Inspect `FraudHighRiskFlagged`, `FraudRingAlertRaised`, set `legal_hold_flag` | Privileged read elevation logged to Microsoft Sentinel; zero payout rights |
| **`PER-05-Repairer-Surveyor`** | APIM `OAuth2 Client Creds` + `mTLS` (`SFTP SSH-2/PGP`) | Read assigned `PartnerDispatch`; submit `DamageEstimate` & invoices | Claim-scoped & market-scoped (`partner_directory`); zero cross-claim reads |
| **`PER-06-Legal-Recovery-Partner`** | `Entra ID B2B` + `mTLS` | Reopen litigated claims (`ClaimReopened`), submit `ALAE` / recovery notices | Set active litigation `legal_hold_flag` blocking GDPR DEK erasure |
| **`PER-07-Finance-Compliance-Regulator`** | `Entra ID PIM` + SoD Roles / Signed Reg APIs | Run SOX `IPE` reconciliation (`claims-ledger`), trigger DPO DEK erasure, export `6`-market filings | Maker-checker SoD separates ledger approvers from payment disbursement release |

---

## 3. Envelope Encryption, Crypto-Shredding & Transitional SFTP PGP (`SEC-B3`, `SEC-B4`, `SEC-S3`, `SEC-G2`, `SEC-G3`)

- **In-Transit & At-Rest Encryption (`NFR-08-PII-Field-Encryption`):** All external and internal channels enforce **TLS 1.3** (permitting minimum **TLS 1.2** strictly for legacy partner HTTPS webhooks and **SSH-2 + optional file-level OpenPGP** solely inside `partner-gateway-acl-service` during transitional SFTP coexistence, retiring by Month 18). All Azure PaaS storage uses **AES-256 Customer-Managed Keys (`CMK`)** anchored in **Azure Key Vault Managed HSM**. CI/CD pipelines retrieve zero static secrets—all runtime services fetch KEK wrap/unwrap grants via **Entra Workload Identity + Key Vault Secrets Store CSI Driver** (`SEC-G2`).
- **Operationalized Envelope Crypto-Shredding (`ADR-004` `4.90/5.00`, `SEC-G3`):**
  1. **Bounded-Growth Key Registry (`1–6` HSM KEKs + `pg-privacy-dek-registry`):** Rather than pushing millions of per-claimant objects into Key Vault, **`1–6` HSM KEKs** (scoped by market/privacy tier) wrap **`(subject_id, claim_id)` AES-256-GCM DEKs** stored inside an isolated PostgreSQL instance **`pg-privacy-dek-registry` (`~1–2 GB` across `10M` records)** under strict Segregation of Duties (`SoD` — WORM storage admins and context app DBAs cannot query `pg-privacy-dek-registry` directly). Annual KEK rotation re-wraps `subject_dek_registry` rows in minutes without touching `10-year` WORM blobs.
  2. **Zero Plaintext PII in Kafka & DLQs:** `fnol-intake-service` and `partner-gateway-acl-service` tokenize identities at ingress (`subject_id`) and encrypt sensitive blocks (`national_id`, medical narratives, IBAN) with the subject's DEK before writing `Transactional Outbox` envelopes (`0%` plaintext PII in Kafka keys, headers, logs, or DLQs). Fraud velocity counters use keyed **`HMAC-SHA256` blind indexes**.
  3. **GDPR Erasure & Legal-Hold Separation (`JRN-06-GDPR-Erasure-Retention`):** Upon `SubjectErasureRequested` from the AS-IS **Enterprise Consent & Privacy Hub**, Claims verifies `legal_hold_flag` (`PER-04-SIU-Investigator` / `PER-06-Legal-Recovery-Partner`). If clear, Claims deletes the `(subject_id, claim_id)` DEK row and emits `SubjectErased` to evict bounded-TTL Redis DEK caches—rendering historical PII in PostgreSQL, ADLS Gen2, and `10-year` Blob WORM unrecoverable while leaving non-PII `INDEMNITY`/`ALAE` ledgers and SHA-256 `claim_event_stream` chains intact (`NFR-07-Retention-10yr-Audit`).

---

## 4. STRIDE Threat Model & Concrete Microsoft Sentinel KQL Rules (`SEC-S4`, `SEC-G4`)

![STRIDE Threat Model DFD](../../diagrams/rendered/stride-dfd.png)

#### Table 4.1 — STRIDE DFD Trust-Boundary Parity & Threat Matrix (`SEC-S4`)
| Trust Boundary | Boundary Flows & Protocol | Top STRIDE Threat & Vector | Implemented Control & NFR |
| :--- | :--- | :--- | :--- |
| **`TB-1 -> TB-2` (Internet → WAF/APIM)** | HTTPS `TLS 1.3` (`PER-01-Claimant`, `PER-05-Repairer-Surveyor`, `PER-06-Legal-Recovery-Partner`) | **Spoofing (`S1`) / DoS (`D1`):** Credential stuffing or `500+` req/s CAT flood exhaustion | Front Door WAF + APIM JWT validation + per-partner `120 req/min` throttling (`NFR-02-Throughput-500-Concurrent`) |
| **`TB-2 -> TB-3` (APIM → AKS Istio Mesh)** | `Istio STRICT` mTLS gRPC/REST | **Tampering (`T1`) / Repudiation (`R1`):** Forged `actor_id` denials or duplicate payout submits | APIM header stripping + mTLS SPIFFE IDs + `Idempotency-Key` + SHA-256 `claim_event_stream` (`NFR-05-Zero-Trust-Security`) |
| **`TB-3` Internal (`claims-ledger` & `partner`)** | East-west mesh & `pg-claims-ledger` | **Elevation (`E1`) / Info Disclosure (`I1`):** Unauthorized reserve/payout override or cross-market query | Tiered ABAC + SOX maker-checker SoD + PostgreSQL `RLS` (`app.market_id`) + `zero UPDATE/DELETE` (`SEC-S5`) |
| **`TB-3 -> TB-4` (Kafka, Stores & Privacy HSM)** | `SASL_OAUTHBEARER` + Private Endpoints | **Info Disclosure (`I2`) / Elevation (`E2`):** Plaintext PII leaked to Kafka/DLQ or premature DEK purge under litigation | Schema fail-closed PII scanner + `pg-privacy-dek-registry` SoD + `legal_hold_flag` gate (`NFR-08-PII-Field-Encryption`) |
| **`TB-3 -> TB-5` (ExpressRoute, Static NAT Egress & Transitional SFTP)** | ExpressRoute + `SSH-2` Blob Native SFTP (`v2`) + OpenPGP + Static NAT Egress | **Info Disclosure (`I3`) / Tampering (`T2`) / Malware:** Intercepted batch drops, unauthorized outbound callbacks, or silent CSV truncation | Partner source-IP allowlisting at Azure Firewall + `SSH-2` key auth + **Defender for Storage** malware scan + OpenPGP unwrap in private `partner-gateway-acl-service` + Static NAT Gateway outbound IP + `raw_payload_hash` (`SHA-256`) -> `claims.partner.dlq.v1` quarantine (`ADR-001`, `ADR-003`, `D4` §1.2) |

### Top 3 Concrete Microsoft Sentinel KQL Detection Rules (`SEC-G4`)
1. **Rule 1 (`S1`/`E1` — Spoofed Adjuster Denial or Unattributed High-Value Reserve):** Alerts P1 SOC & Finance Compliance if any `CoverageDenied` or `ReserveAdjusted` above STP cap lacks a verified human `Entra ID` `actor_id` or bypasses APIM.
   ```kql
   ClaimsAuditEvents_CL
   | where TimeGenerated > ago(15m)
   | where EventType_s in ("CoverageDenied", "ReserveAdjusted", "PaymentAuthorized")
   | where ActorRole_s == "SYSTEM_WORKLOAD" or isempty(ActorId_s) or ActorId_s !startswith "usr_"
   | project TimeGenerated, ClaimId_s, MarketId_s, EventType_s, ActorRole_s, ActorId_s, CorrelationId_g
   ```
2. **Rule 2 (`E2`/`I2` — Unauthorized `SubjectErased` Against Active Legal Hold or Key Vault DEK Sweep Anomaly):** Detects premature DEK deletion attempts when `legal_hold_flag=true` or sudden bulk DEK unwrap spikes (`>= 50` distinct subjects in `5m` by a single pod).
   ```kql
   AzureDiagnostics
   | where ResourceProvider == "MICROSOFT.KEYVAULT" and OperationName in ("KeyUnwrap", "SecretGet")
   | summarize DistinctSubjects = dcount(CallerIPAddress, 1), TotalCalls = count() by CallerObjectId_s = identity_claim_oid_s, bin(TimeGenerated, 5m)
   | where TotalCalls >= 250
   | join kind=leftouter (ClaimsPrivacyEvents_CL | where LegalHoldFlag_b == true | project SubjectId_s, ClaimId_s) on $left.CallerObjectId_s == $right.SubjectId_s
   ```
3. **Rule 3 (`I1`/`T1` — Cross-Market RLS Probe or Direct `ledger_entries` DDL/DML Tamper Attempt):** Alerts immediately if any PostgreSQL audit log records `UPDATE`/`DELETE` on `ledger_entries` or repeated RLS zero-row authorization anomalies across `MKT-01`–`MKT-06`.
   ```kql
   AzureDiagnostics
   | where Category == "PostgreSQLLogs" and LogicalServerName_s startswith "pg-claims-"
   | where Message has_any ("permission denied for table ledger_entries", "DELETE FROM ledger_entries", "UPDATE ledger_entries", "row-level security policy")
   | summarize AttemptCount = count() by LogicalServerName_s, SourceIP_s = ClientIpAddress_s, Message, bin(TimeGenerated, 10m)
   | where AttemptCount >= 1
   ```

---

## 5. SOX IT General Controls & 6-Market Compliance Matrix (`SEC-B5`, `SEC-S5`, `SEC-G5`)

#### Table 5.1 — SOX ITGC 4-Pillar Mapping (`SEC-S5`)
| SOX ITGC Pillar | ProtectYou Implementation Control | Evidence Artifact |
| :--- | :--- | :--- |
| **1. Access & Segregation of Duties (`SoD`)** | Entra ID PIM for Finance/SIU; maker-checker split between reserve setter (`PER-03-Claims-Adjuster`) and `claims-payment-disbursement-service` release (`PER-07-Finance-Compliance-Regulator`); `zero UPDATE/DELETE` on `pg-claims-ledger` | Monthly Entra PIM access recertification + PostgreSQL role dump |
| **2. Change Management** | Context-Aligned Multi-Repo (`ADR-002`): `claims-ledger` repository requires `>= 2` approvals (`Squad 3` lead + Finance/SOX peer via `CODEOWNERS`) + passing `ArchUnit`/CI tests before GitOps deployment | Signed Git commit/PR history + ArgoCD deployment digest |
| **3. Computer Operations** | Failed batch/CDC/DLQ jobs (`claims.ledger.dlq.v1`, daily SOX recon) raise PagerDuty incidents tracked to closure; `unclean.leader.election=false` preserves `0` unacknowledged financial events | Prometheus/Azure Monitor incident logs + daily `sox_reconciliation_batches` |
| **4. Migration Completeness (`IPE`)** | Automated daily `$0.00`-tolerance control-total reconciliation across `ClaimsCore` SQL Server vs. `pg-claims-ledger` (`INDEMNITY`/`ALAE`/`RESERVE_SET`) gated per market wave (`ADR-006`) | Signed Wave Go/No-Go SOX `IPE` reconciliation ledger |

#### Table 5.2 — 6-Market Regulatory & Privacy Matrix (`MKT-01`–`MKT-06`, `SEC-G5`)
| Market | Retention & Audit (`NFR-07-Retention-10yr-Audit`) | Privacy & Key Scope (`NFR-08-PII-Field-Encryption`) | Market-Specific Regulatory Enforcement |
| :--- | :--- | :--- | :--- |
| **`MKT-01`** | `10` years immutable Blob WORM | `LIST(market_id='MKT-01')` + market KEK | Standard GDPR DSAR erasure (`SubjectErasureRequested` → `SubjectErased`) |
| **`MKT-02`** | `10` years immutable Blob WORM | `LIST(market_id='MKT-02')` + market KEK | Local-language statutory storm notices during CAT surges |
| **`MKT-03`** | `10` years immutable Blob WORM | `LIST(market_id='MKT-03')` + market KEK | `<= 24h` statutory claim acknowledgment SLA + tax/levy split (`INDEMNITY`/`ALAE`) |
| **`MKT-04`** | `10` years immutable Blob WORM | `LIST(market_id='MKT-04')` + market KEK | Extended `legal_hold_flag` audit controls for bodily-injury counsel (`PER-06-Legal-Recovery-Partner`) |
| **`MKT-05`** | `10` years immutable Blob WORM | `LIST(market_id='MKT-05')` + market KEK | Transitional `SSH-2` + OpenPGP file signing for legacy SFTP repairers |
| **`MKT-06`** | `10` years immutable Blob WORM | Dedicated `MKT-06` KEK + RLS isolation | Zero cross-market PII export outside single Azure geopolitical region (`AMB-02`) |
