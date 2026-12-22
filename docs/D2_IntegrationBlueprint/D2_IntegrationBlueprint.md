# D2 — Integration Blueprint (ProtectYou Insurance)

- **Document Status:** Finalized Phase 3B Submission Deliverable *(Aligned to `D1`, `ADR-001`–`ADR-003`, `ADR-006`, `contracts/`, `00-specs/topic-registry.yaml`)*
- **Initiative:** ProtectYou Insurance — Claims Modernisation Initiative (`CECI` Take-Home Assessment)
- **Primary Rubric Coverage:** `INT-B1`–`INT-G6`

---

## 1. End-to-End Integration Boundaries, Proxies & Consistency Patterns (`INT-B1`–`INT-G6`)

ProtectYou separates untrusted external networks, inspection DMZ proxies, zero-public-IP Azure microservice workloads, and on-premises legacy systems across four explicit boundaries (`diagrams/rendered/integration-boundaries-patterns.png`):

![End-to-End Integration Boundaries, Proxies, Sync/Async & Eventual Consistency Patterns](../../diagrams/rendered/integration-boundaries-patterns.png)

#### Table 1.0 — Integration Boundaries, Tooling Choices & Consistency Parity Matrix (`INT-B1`, `INT-S1`, `INT-G2`)
| Boundary / Pattern Dimension | Implemented Architecture & Proxy Controls | Data Exchange Tooling & Explicit Rejections | Consistency & Latency Model |
| :--- | :--- | :--- | :--- |
| **Public Untrusted → Perimeter DMZ (Ingress Proxies)** | `PER-01-Claimant`, `PER-02-Intake-Agent`, `PER-03-Claims-Adjuster`, `PER-05-Repairer-Surveyor`, `PER-06-Legal-Recovery-Partner`, & SaaS enter solely via **Azure Front Door WAF** (`TLS 1.3`, OWASP CRS) → **Internal VNet APIM** (OAuth2/JWT + quotas); partner SFTP drops enter via **Azure Firewall DNAT** source-IP allowlist | **APIM** for REST/Webhooks; **Azure Blob Storage Native SFTP (`v2`) + Defender Malware Scan + Event Grid → Functions/ACA (`partner-gateway-acl-service`)** for `18`-mo SFTP drops (`D4` §1.2). **Rejected:** **`IBM webMethods` ESB** (avoids centralized ESB bottleneck/licensing), commercial MFT VMs (`GoAnywhere`/`SFTPGo`), and **`Azure Logic Apps SFTP-SSH`** as host *(client polling fallback only)* | Sync APIM REST (`<= 200ms` reads, `<= 1,000ms` `202 Accepted` FNOL writes); async Blob SFTP drop trigger |
| **Private VNet → Public Zone (Egress Proxies)** | All outbound partner webhook dispatches, SFTP pushes, and external SaaS calls route via spoke `UDR 0.0.0.0/0` → **Azure Firewall** (`L7` FQDN filter) → **Static NAT Gateway** | Deterministic static outbound IPs allowlisted by external repairer/legal/banking firewalls (`NFR-05-Zero-Trust-Security`) | Controlled external egress (`<= 15 ms` proxy hop isolated from internal East-West latency paths) |
| **Private VNet → On-Premises DC (`ExpressRoute`)** | Encrypted **ExpressRoute Private Peering** inspected at `Prod Hub` Firewall bridges `PolicyMaster` (z/OS), `ClaimsCore` (SQL 2016), and Legacy DMS | **`IBM CDC (IIDR)` + `Kafka Streams`** in permanent `policymaster-acl-service` (`ADR-003`); **OSS `Debezium` SQL Server 2016 CDC** + `origin_system` echo suppression in transitional `18`-mo `claimscore-strangler-acl` (`ADR-006`) | Eventual sync (`<= 1–5s` IIDR lag into bitemporal `PolicySnapshot` ODS + `<= 25 req/s` / `500ms` CB sync fallback) |
| **Sync vs. Async & Eventual Consistency Guarantees** | **Sync:** APIM `POST /v1/fnol` (`202 Accepted`), CQRS `GET` (`<= 200ms`), `fraud-scoring-service` `gRPC` (`<= 300ms`, `280ms` CB), `claims-ledger` `CP` writes. **Async:** Shared Enterprise Kafka (`RF=3`, `min.isr=2`, `SASL_OAUTHBEARER`, `BACKWARD_TRANSITIVE`) | `Transactional Outbox`, `Idempotency-Key` (`24–72h`), `claims-adjudication` Orchestrated Saga (`SKIP LOCKED` sweeper), downstream Kafka Choreography (`ADLS Gen2` → `Snowflake` Mesh, `Blob WORM`, HSM DEK shredding) | Explicit Eventual Consistency windows: `ETag` `Read-Your-Own-Writes` fallback masking `< 500ms` CQRS lag; `15–60m` `MEDIUM` fraud cool-down; deterministic `PAYMENT_VOIDED` Saga compensations (zero `2PC`) |

---

## 2. API Gateway Governance, Synchronous OpenAPI 3.1 Catalog & Deprecation Policy (`INT-B1`, `INT-S1`, `INT-S3`, `INT-G1`)

All external and internal frontline clients (`PER-01-Claimant`, `PER-02-Intake-Agent`, `PER-03-Claims-Adjuster`, `PER-05-Repairer-Surveyor`, `PER-06-Legal-Recovery-Partner`, AS-IS CCaaS/CRM/Broker Portals) ingress strictly through **Azure Front Door (WAF) → Azure API Management (APIM)** (`contracts/openapi-claims-v1.yaml`):
- **Authentication & Rate Limiting (`INT-S3`):** APIM validates **Microsoft Entra ID / Entra External ID** `OAuth2/OIDC` JWT tokens (or `client_credentials` + partner mTLS), enforces per-subject/partner quotas (`60 req/min` `PER-01-Claimant` + `500`-concurrent CAT elastic burst pool; `300 req/min` `PER-02-Intake-Agent`; `120 req/min` `PER-05-Repairer-Surveyor`), strips untrusted headers, injects verified `market_id` and `actor_id` claims, and forwards over **Istio `STRICT` mTLS** (`NFR-05-Zero-Trust-Security`).
- **API Lifecycle & Deprecation Policy (`INT-G1`):** URI major versioning (`/claims/v1/...`), additive-only non-breaking JSON changes within a major version, **minimum `90`-day dual-version overlap** emitting RFC 8594 `Deprecation` and `Sunset` HTTP response headers plus APIM developer-portal webhook alerts (`28`-day minimum dual-publish on companion AsyncAPI topics).

#### Table 1.1 — North-South & Internal Synchronous API Catalog (`contracts/openapi-claims-v1.yaml`)
| Operation / Endpoint | Owner Context (Squad) | Protocol / SLA | Auth & Idempotency / Consistency Control | Mapped NFR(s) |
| :--- | :--- | :--- | :--- | :--- |
| **`POST /v1/fnol`** | `claims-intake` (`Squad 1`) | HTTPS `TLS 1.3` (`202 Accepted`) | Entra JWT + mandatory `Idempotency-Key` (`idempotency_keys` 24–72h TTL) + `ETag` (`Read-Your-Own-Writes`) | `NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent` |
| **`PATCH /v1/fnol/{fnolId}`** | `claims-intake` (`Squad 1`) | HTTPS `TLS 1.3` (`202 Accepted`) | Entra JWT + `If-Match` `ETag` optimistic lock; merges `24–72h` staggered attributes into `JSONB` + `Outbox` | `NFR-02-Throughput-500-Concurrent` |
| **`GET /v1/claims/{claimId}`** | `claims-adjudication` (`Squad 2`) | HTTPS `TLS 1.3` (`<= 200ms` P95) | Reads CQRS `claim_read_view` (`< 30ms`) with short-window `claims-intake` primary fallback | `NFR-03-Read-Latency-200ms`, `NFR-05-Zero-Trust-Security` |
| **`GET /v1/policies/snapshots/{policyId}`** | `claims-intake` (`Squad 1`) | HTTPS/mTLS (`<= 25ms` P95) | Query `?dateOfLoss=` vs. bitemporal `PolicySnapshot` ODS + `60s` Redis; `<= 25 req/s` CB ExpressRoute fallback | `NFR-03-Read-Latency-200ms` |
| **`POST /v1/claims/{claimId}/documents`** | `claims-intake` (`Squad 1`) | HTTPS `TLS 1.3` (`201 Created`) | Tokenized subject check + direct **Azure Blob `WORM`** write + `SHA-256` digest | `NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption` |
| **`POST /v1/claims/{claimId}/adjudication/decisions`** | `claims-adjudication` (`Squad 2`) | HTTPS `TLS 1.3` (`202 Accepted`) | `PER-03-Claims-Adjuster` human `actor_id` RBAC/ABAC cap check → `claim_event_stream` SHA-256 append | `NFR-05-Zero-Trust-Security`, `NFR-07-Retention-10yr-Audit` |
| **`EvaluateFraud` *(Internal Sync gRPC)*** | `fraud-intelligence` (`Squad 4`) | Internal Istio `STRICT` mTLS gRPC | `claims-adjudication` → `fraud-scoring-service` (`280ms` CB; `<= 300ms` SLA; fallback `FRAUD_SCORE_PENDING_ASYNC`) | `NFR-06-Fraud-Latency-300ms` |

---

## 3. Event Backbone, Kafka Topic Registry & AsyncAPI 3.0 Contracts (`INT-B2`, `INT-S2`, `INT-S4`, `INT-G2`)

Per `ADR-001` (`4.45/5.00`) and [topic-registry.yaml](file:///Users/ashutoshsinkar/Chubb_Claims_Modernization/00-specs/topic-registry.yaml), cross-context state flows asynchronously over the **Shared Enterprise Platform Apache Kafka Cluster** (with **Dedicated Confluent Cloud Private Link** as the zero-code-change contingency fallback) over Private Link using `SASL_OAUTHBEARER` (Entra Workload Identities) and Confluent Schema Registry (`BACKWARD_TRANSITIVE` compatibility, `28`-day dual-publish on major contract changes).

- **Effectively-Once Delivery & Zero-PII Envelopes (`contracts/schemas/claim-event-envelope.v1.schema.json`):** Every producer commits domain state and `outbox_events` in one local PostgreSQL ACID transaction (`Transactional Outbox`, `INT-G2`), enables `acks=all` (`min.insync.replicas=2`, `enable.idempotence=true`), partitions by `claim_id` / `fnol_id` (never `market_id` alone), and sets `0%` plaintext PII in keys, headers, or DLQs. Consumers deduplicate via `processed_event_ids` before committing Kafka offsets.
- **Fail-Closed DLQ Strategy (`INT-S4`):** Transient failures retry `3` times (`100ms`, `500ms`, `2000ms` exponential backoff); permanent/malformed ACL or schema failures route immediately to `claims.<context>.dlq.v1` with `raw_payload_hash` (`SHA-256`) and raw encrypted payload archived to Blob WORM (`JRN-05-Litigation-Recovery` non-repudiation), triggering Prometheus/Sentinel alerts without silent truncation.

#### Table 3.1 — Registered Kafka Topics & Partitioning (`00-specs/topic-registry.yaml` & `contracts/asyncapi-events-v1.yaml`)
| Topic Name | Owner Context | Partitions & Key | Hot / WORM Retention | Published Events | DLQ Target |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`claims.intake.fnol.v1`** | `claims-intake` | `24` (`fnol_id`/`claim_id`) | `14d` / `10y` WORM | `FNOLSubmitted`, `FNOLSupplemented`, `TriageClassified`, `DocumentAttached` | `claims.intake.dlq.v1` |
| **`claims.intake.coverage.v1`** | `claims-intake` | `12` (`claim_id`/`fnol_id`) | `14d` / `10y` WORM | `CoverageVerified`, `CoverageVerificationFailed` | `claims.intake.dlq.v1` |
| **`policymaster.policy.cdc.v1`** | `claims-intake` | `12` (`policy_id`) | `30d` / `10y` WORM | `PolicyMasterSnapshotSynced`, `PolicyEndorsementRetroactivelyUpdated` | `claims.intake.dlq.v1` |
| **`claims.adjudication.lifecycle.v1`** | `claims-adjudication` | `12` (`claim_id`) | `30d` / `10y` WORM | `ClaimOpened`, `ClaimAssignedToAdjuster`, `StraightThroughApproved`, `CoverageDenied`, `AssessmentCompleted`, `ClaimSettled`, `ClaimClosed`, `ClaimReopened` | `claims.adjudication.dlq.v1` |
| **`claims.ledger.transactions.v1`** | `claims-ledger` | `12` (`claim_id`) | `30d` / `10y` WORM | `ReserveSet`, `ReserveAdjusted`, `PaymentAuthorized`, `PaymentIssued`, `PaymentFailed`, `RecoveryPosted`, `LedgerReconciled` | `claims.ledger.dlq.v1` |
| **`claims.fraud.alerts.v1`** | `fraud-intelligence` | `12` (`claim_id`) | `30d` / `10y` WORM | `FraudScored`, `FraudHighRiskFlagged`, `FraudRingAlertRaised` | `claims.fraud.dlq.v1` |
| **`claims.partner.events.v1`** | `partner-ecosystem` | `12` (`claim_id`) | `30d` / `10y` WORM | `RepairerAssigned`, `RepairEstimateReceived`, `PartnerInvoiceApproved`, `LegalNoticeReceived`, `RegulatoryReportSubmitted` | `claims.partner.dlq.v1` |
| **`claims.privacy.erasure.v1`** | `cross-cutting` | `6` (`subject_id`) | `30d` / `10y` WORM | `SubjectErasureRequested`, `SubjectErased` | `claims.privacy.dlq.v1` |

---

## 4. End-to-End Sequence Flow, Scoped Hybrid Saga & Resilience Matrix (`INT-B3`, `INT-G3`)

![STP & CAT Claim Sequence Flow](../../diagrams/rendered/sequence-stp-claim.png)

Per `ADR-002` (`Table B.1` / `Table B.2`, `4.85/5.00`), core claims progression uses **Saga Orchestration** inside `claims-adjudication-command-service` (stateless AKS pods + durable `pg-claims-adjudication` `saga_state`, post-DB-commit Kafka offset commits, and `SELECT ... FOR UPDATE SKIP LOCKED` `deadline_at` timeout sweeper), while non-blocking downstream subscribers (`CRM`, `fraud-feature-stream-processor`, `partner-ecosystem`, `ADLS Gen2` / `Snowflake` Data Mesh) attach via **Kafka Choreography**.

#### Table 4.1 — Sequence Diagram Parity & Circuit-Breaker / Retry SLA Matrix (`INT-S5`, `INT-G3`)
| Integration Step / Edge | Sync vs. Async & Protocol | Timeout / Circuit Breaker / Retry Policy | Fallback & Compensation Guarantee | Mapped NFR / Journey |
| :--- | :--- | :--- | :--- | :--- |
| **`APIM` → `fnol-intake-service`** | Sync REST `TLS 1.3` → `202 Accepted` | `1,000ms` HTTP write timeout; `Idempotency-Key` 24–72h TTL | Returns `202` + `ETag` with short-window `pg-claims-intake` Read-Your-Own-Writes fallback | `NFR-01-Availability-99.9`, `JRN-01-STP-Claims-Intake`, `JRN-02-CAT-Storm-Intake` |
| **`policymaster-acl` → `PolicyMaster` Fallback** | Async ODS normal (`0` hops); Sync ExpressRoute on missing policy | `Resilience4j` CB (`500ms` timeout, opens `30s` at `>= 50%/10` calls) + `<= 25 req/s` token cap | Degrades to `COVERAGE_VERIFICATION_PENDING` (zero dropped FNOLs); async retry worker reconciles | `NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent` |
| **`claims-adjudication` → `fraud-scoring-service`** | Sync `Istio STRICT` mTLS gRPC (`INT-B3`) | `Resilience4j` CB **`280ms` timeout** (`30s` open at `>= 50%/10` calls); `0` sync retries (`<= 300ms` budget) | Stamps `FRAUD_SCORE_PENDING_ASYNC`, pauses STP payout, routes high-value to adjuster, reconciles via Kafka | `NFR-06-Fraud-Latency-300ms`, `JRN-04-Fraud-Escalation-SIU` |
| **`claims-adjudication` ↔ `claims-ledger` (`Saga`)** | Async Kafka (`claims.adjudication.lifecycle.v1` / `claims.ledger.transactions.v1`) | `3` Kafka retries (`100ms`/`500ms`/`2000ms`) → DLQ; `15–60m` cool-down on `MEDIUM` fraud payouts | Deterministic reverse compensation via `PAYMENT_VOIDED` + `RESERVE_ADJUSTED` + `ClaimReopened` (`0` distributed `2PC`) | `NFR-07-Retention-10yr-Audit`, `JRN-05-Litigation-Recovery` |
| **Partner Webhooks & Transitional SFTP** | Async REST/Webhook + `SSH-2`/OpenPGP SFTP (`INT-B4`, `INT-S5`) | Outbound webhook CB (`2,000ms` timeout, `5` exponential retries); hourly/batch SFTP SLA alerts | Quarantines malformed CSV/XML to `inbound_sftp_quarantine` + `claims.partner.dlq.v1` with `raw_payload_hash` | `NFR-05-Zero-Trust-Security`, `NFR-08-PII-Field-Encryption` |

---

## 5. Four Purpose-Built Anti-Corruption Layers & AS-IS Enterprise Touchpoints (`INT-S6`, `INT-G5`, `INT-G6`)

1. **`PolicyMaster` ACL (`policymaster-acl-service`, `Squad 1` — Long-Lived, `ADR-003`):** Bridges z/OS COBOL `PolicyMaster` (+ Enterprise Billing grace/delinquency status) into `pg-claims-intake` bitemporal **`PolicySnapshot` ODS** (`valid_time` + `system_time` via `tstzrange` + `btree_gist`). Stage 1 transitions from Wave-1 hourly/nightly delta bridge to **`IBM CDC (IIDR)`** (noting OSS Debezium targets SQL Server/Db2 LUW rather than native z/OS VSAM/IMS); Stage 2 runs **`Kafka Streams`** decoding EBCDIC/`COMP-3` copybooks into ACORD `Policy`/`Coverage`/`BillingStatus` events.
2. **`ClaimsCore` Strangler-Fig ACL (`claimscore-strangler-acl`, `Squad 1` — Transitional `18`-Month Sunset, `ADR-006`):** Bidirectional coexistence using **OSS Debezium SQL Server 2016 CDC** (`PRN-12`) + `(origin_system, correlation_id, source_tx_seq)` echo suppression + daily `$0.00`-variance SOX `IPE` control totals (`INDEMNITY`/`ALAE`/`RESERVE_SET`), enabling `< 15 min` APIM rollback during `14`-day wave hypercare.
3. **Partner Network ACL & Transitional SFTP Integrator (`partner-gateway-acl-service`, `Squad 4 Pod B` — Permanent API / `18`-Month SFTP Bridge):** Normalizes `PER-05-Repairer-Surveyor`, `PER-06-Legal-Recovery-Partner`, and `6`-market regulator formats (APIM REST/Webhooks + transitional `SSH-2`/OpenPGP SFTP) into ACORD events on `claims.partner.events.v1`, routing repair invoices to `INDEMNITY` and external counsel/surveyor fees to `ALAE`. For legacy SFTP drops (`~70%` of Wave 1 partners retiring to REST/webhooks by Month `18`), ProtectYou uses **Azure Blob Storage Native SFTP (`v2`)** behind Azure Firewall IP allowlists + Private Endpoints rather than running `GoAnywhere`/`SFTPGo` MFT VMs or client-only Logic Apps (`D4` Section 1.2): **Defender for Storage** scans uploaded drops for malware before Event Grid triggers `partner-gateway-acl-service` (Functions/ACA) to decrypt **OpenPGP** using Key Vault HSM keys, verify `raw_payload_hash` (`SHA-256`), reject malformed payloads fail-closed to `claims.partner.dlq.v1`, and push outbound partner SFTP files/webhooks through `Azure Firewall + Static NAT Gateway` deterministic egress IPs.
4. **Legacy DMS ACL (`document-service`, `Squad 1` — Transitional):** Read-through adapter for historical API-less DMS attachments while routing `100%` of new claim artifacts straight to **Azure Blob `WORM`** (`NFR-07-Retention-10yr-Audit`).
5. **AS-IS Enterprise Touchpoints (`00-specs/market-assumptions.md`):** Contact Center (`CCaaS`/`Genesys`), CRM/Notifications, Sales/Broker Portals, Billing, Commissions, Enterprise Consent & Privacy Hub (`SubjectErasureRequested`), ERP/GL, and Enterprise Data Office (`Snowflake` Data Mesh) remain AS-IS—retrofitted onto APIM REST, Kafka topics, and Purview-cataloged Domain Data Products.
