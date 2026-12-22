# ADR-001: Event Backbone Selection, Topic Partitioning, Zero-PII Envelopes & Schema Governance

- **Status:** Accepted *(Phase 2 Human Sign-Off Complete — 2026-12-20)*
- **Date:** 2026-12-19
- **Priority:** `P0-Critical`
- **Impacted NFRs:** `NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`, `NFR-04-DR-RTO4h-RPO1h`, `NFR-05-Zero-Trust-Security`, `NFR-06-Fraud-Latency-300ms`, `NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`
- **Impacted Contexts:** `claims-intake`, `claims-adjudication`, `claims-ledger`, `fraud-intelligence`, `partner-ecosystem`
- **Impacted Personas & Journeys:** `PER-01-Claimant` .. `PER-07-Finance-Compliance-Regulator` | `JRN-01-STP-Claims-Intake` .. `JRN-06-GDPR-Erasure-Retention`
- **Rubric Coverage:** `INT-B2`, `INT-S2`, `INT-S4`, `INT-G3`, `INT-G4`, `DAT-B2`, `DAT-S2`, `APP-G4`

---

## Context

ProtectYou Insurance processes **~850,000 Motor and Property claims/year** (~2,329 claims/day steady-state) across **6 regional markets (`MKT-01`–`MKT-06`)**, supported by **60 engineers across 4 Spotify squads** on a fortnightly release cadence within an **18-month Azure migration horizon**.

Legacy `ClaimsCore` relies on monolithic JDBC writes, nightly `PolicyMaster` batch ETL, SFTP partner polling, and overnight batch reporting—failing on three binding target constraints:
1. **CAT Storm Buffering (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`):** `claims-intake` must absorb **`500` concurrent FNOL submissions** (`[ASSUMPTION: ~500–1,000 req/s burst]`) without dropping claims or overloading `PolicyMaster` COBOL MIPS or downstream databases.
2. **Read & Fraud SLAs (`NFR-03-Read-Latency-200ms`, `NFR-06-Fraud-Latency-300ms`):** `claims-adjudication` requires ordered async events to materialize CQRS workbench views (`<= 200ms` P95 read at APIM), while `fraud-feature-stream-processor` requires continuous streams to hydrate Redis online features supporting `<= 300ms` scoring.
3. **Zero-Trust, Audit Immutability & Privacy (`NFR-05-Zero-Trust-Security`, `NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`):** Every cross-context stream must authenticate service identities (`no implicit network trust`), preserve 10-year non-repudiable audit history (`JRN-05-Litigation-Recovery`), and allow GDPR erasure (`JRN-06-GDPR-Erasure-Retention`).

Per [market-assumptions.md](file:///Users/ashutoshsinkar/Chubb_Claims_Modernization/00-specs/market-assumptions.md#L61-L65), ProtectYou's Enterprise Platform Engineering team operates a shared multi-tenant Kafka backbone, creating a FinOps-versus-capacity trade-off during CAT storms.

---

## Decision

We lock four tightly coupled decisions (`D1.1`–`D1.4`) governing ProtectYou's event backbone:

- **`D1.1` Backbone Platform & Tenancy:** Adopt the **Shared Enterprise Platform Apache Kafka Cluster** (Enterprise-operated Managed Kafka on Azure over Azure Private Link) using dedicated `claims.*` topic namespaces, **Entra ID Workload Identity (`SASL_OAUTHBEARER`)** service authentication, per-topic/group Kafka ACLs (`NFR-05-Zero-Trust-Security`), and contractually earmarked client quotas (**`25 MB/s` ingress / `50 MB/s` egress** floor; see *Appendix*). Retain a **Dedicated Claims Confluent Cloud cluster on Azure (Private Link)** as a zero-code-change contingency fallback. Physical broker count (`3–6` brokers across 3 AZs), `unclean.leader.election.enable = false`, and FinOps SKU math (`INF-G5`) are governed in `ADR-007` and `D4_InfrastructureDesign`.
- **`D1.2` Partitioning, Durability & Sync/Async Boundary (`DAT-S2`, `INT-B3`, `INT-G3`):** Partition all claim-lifecycle topics (`claims.intake.fnol.v1`, `claims.adjudication.lifecycle.v1`, `claims.ledger.transactions.v1`, `claims.fraud.alerts.v1`, `claims.partner.events.v1`) by **`claim_id`** (or **`fnol_id`** pre-claim), **never by `market_id` alone** (which caps parallelism at 6 partitions during single-market storms). Size **`24` partitions** on `claims.intake.fnol.v1` and **`12` partitions** on downstream topics (`replication.factor = 3`, `min.insync.replicas = 2`, `acks = all`). Cross-context progression and ACL syncs (`PolicyMaster` CDC, `ClaimsCore` strangler, `Partner` dispatches) flow **asynchronously via Kafka**; synchronous **REST/gRPC** is restricted strictly to north-south client APIs (`NFR-03-Read-Latency-200ms`), `claims-adjudication` → `fraud-scoring-service` (`NFR-06-Fraud-Latency-300ms`, `280ms` circuit breaker), and `CP` validations inside `claims-ledger`.
- **`D1.3` Schema Governance, Effectively-Once Processing & DLQs (`INT-S2`, `INT-S4`, `INT-G2`, `INT-G4`):** Enforce **Confluent Schema Registry** (`Avro`; `JSON Schema`/`Protobuf` where needed) with **`BACKWARD_TRANSITIVE`** compatibility (optional additive fields only; breaking changes require `.v2` topic + `28`-day dual-publish deprecation). Achieve end-to-end **effectively-once business processing** by pairing **At-Least-Once Transactional Outbox** (`outbox_events` in PostgreSQL ACID commits) + Kafka producer idempotence (`enable.idempotence = true`) with **Idempotent Consumers** (`processed_event_ids` / `PaymentInstruction.idempotency_key`). Failed messages retry **3 times** (`100ms`, `500ms`, `2,000ms` backoff) before routing to context-owned DLQs (`claims.<context>.dlq.v1`) without blocking partition consumption.
- **`D1.4` Zero-PII Envelopes, Continuous WORM Archival & ACL Non-Repudiation (`NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`):** Enforce **zero plaintext PII** in Kafka keys, headers, and DLQ metadata (`claim_id`, `fnol_id`, `subject_id`, `market_id`, `correlation_id`, W3C `traceparent`, `raw_payload_hash`, and tokenized business `actor_id` only). Envelope-encrypt sensitive PII inside payloads using **`1–6` Azure Key Vault Managed HSM KEKs** wrapping long-lived (`10-yr`) **`(subject_id, claim_id)` AES-256-GCM DEKs in an isolated `~1–2 GB` `subject_dek_registry`** (`JRN-06-GDPR-Erasure-Retention` triggered by the AS-IS Enterprise Consent Hub). Retain topics **`14–30 days`** hot on brokers while a **continuous `5–15 min` Kafka Connect sink** archives events to `ADLS Gen2` Delta Lake and **10-year time-locked `Azure Blob WORM`**, verified nightly by offset-to-archive count reconciliation. Ingress ACLs compute a **`SHA-256` `raw_payload_hash`**, archive the DEK-encrypted raw payload to WORM, and **fail closed to DLQ** on any schema/truncation mismatch (`JRN-05-Litigation-Recovery`).

---

## Alternatives Considered

### Table A — Backbone Platform Options (`D1.1`)
| Option | Strengths | Concrete Rejection / Trade-Off Rationale |
| :--- | :--- | :--- |
| **1. Shared Enterprise Platform Kafka *(Selected)*** | Zero duplicated control-plane/SRE ops for 4 squads; native Kafka Streams (`policymaster-acl-service`), Kafka Connect (`IBM CDC`/`Debezium`), `BACKWARD_TRANSITIVE` Schema Registry, Private Link, open Apache Kafka portability; lowest base FinOps spend. | Dependency on Enterprise Platform Ops for upgrades and strict `NFR-02-Throughput-500-Concurrent` client quota enforcement (`25/50 MB/s`) to prevent noisy-neighbor throttling. |
| **2. Dedicated Confluent Cloud *(Contingency Fallback)*** | Single-tenant isolation, guaranteed throughput, Tiered Storage, Private Link, full Schema Registry parity, cloud-agnostic Kafka protocol. | Higher fixed monthly base commit (`~1.6x–2.0x` Shared Kafka allocation; exact SKU comparison tracked in `finops_model.xlsx`) and duplicate platform ops; retained as zero-code-change fallback. |
| **3. Azure Event Hubs for Kafka + Azure Schema Registry** | Native Azure PaaS billing, Entra ID integration, Azure geo-DR pairing. | Lacks native Kafka Streams/Connect parity and mature `BACKWARD_TRANSITIVE` Confluent tooling; Azure Schema Registry SDK quirks reduce cloud portability; Standard/Premium TUs/PUs risk `429` throttling under sudden `500`-concurrent CAT bursts unless over-provisioned on Dedicated tier. |
| **4. Azure Service Bus Premium + Event Grid** | Native Azure queues/topics, sessions, built-in DLQs. | **Not an immutable, replayable log** and **high cloud lock-in:** messages delete on consumption, breaking `ADLS Gen2`/CQRS rebuilds, Kafka Streams/Connect, and cloud-agnostic portability. |
| **5. Self-Managed Kafka (Strimzi) on AKS** | Full broker tuning control, cloud-agnostic open source, zero SaaS markup. | Unacceptable SRE burden on 60 product engineers across 4 squads (KRaft quorums, disk rebalancing, `RTO <= 4h` MirrorMaker2 failover), threatening `NFR-01-Availability-99.9`. |

### Table A.1 — Weighted Decision Matrix (MCDA, `D1.1`)
`[ASSUMPTION: Weighted 1–5 evaluation rubric (1 = Poor, 3 = Adequate, 5 = Strong) calibrated for ProtectYou's 4-squad operating model, 18-month migration, NFRs, and EU DORA cloud-exit portability.]`

| Evaluation Criterion | Weight | Shared Enterprise Kafka | Dedicated Confluent Cloud | Azure Event Hubs (Kafka) | Self-Managed Strimzi (AKS) | Azure Service Bus + Event Grid |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Capabilities, Flexibility & Scale (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`)** | **25%** | 4 (`1.00`) | **5** (`1.25`) | 3 (`0.75`) | 4 (`1.00`) | 2 (`0.50`) |
| **2. Portability & Cloud-Agnostic (Cloud-Native / DORA Exit)** | **15%** | **5** (`0.75`) | **5** (`0.75`) | 3 (`0.45`) | **5** (`0.75`) | 1 (`0.15`) |
| **3. Operating Model, Ownership & Ease of Use (4 Squads)** | **15%** | **5** (`0.75`) | 4 (`0.60`) | 4 (`0.60`) | 1 (`0.15`) | 4 (`0.60`) |
| **4. TCO: License OpEx & Initial CapEx Investment** | **15%** | **5** (`0.75`) | 2 (`0.30`) | 3 (`0.45`) | 2 (`0.30`) | 3 (`0.45`) |
| **5. Enterprise Alignment, Shared Tenancy & Existing Skills** | **15%** | 4 (`0.60`) | 3 (`0.45`) | 4 (`0.60`) | 2 (`0.30`) | 3 (`0.45`) |
| **6. Zero-Trust Security, Audit & DR (`NFR-04-DR-RTO4h-RPO1h`, `NFR-05-Zero-Trust-Security`, `NFR-07-Retention-10yr-Audit`)** | **15%** | 4 (`0.60`) | **5** (`0.75`) | 4 (`0.60`) | 3 (`0.45`) | 4 (`0.60`) |
| **Weighted Total (`max 5.00`)** | **100%** | **4.45** | **4.10** | **3.45** | **2.95** | **2.75** |

*Scoring Takeaway:* Managed Apache Kafka (`4.45` Shared / `4.10` Dedicated) decisively outscores Azure-native proprietary messaging (`3.45` Event Hubs / `2.75` Service Bus) on **cloud-native portability**, **full Kafka Streams/Connect capabilities**, and **4-squad operating-model simplicity**—while Shared Enterprise Kafka beats Dedicated Confluent Cloud strictly on **CapEx/OpEx (`5` vs. `2`)** and **Enterprise alignment**, establishing Dedicated Confluent Cloud as the objective `#2` fallback.

### Table B — Core Sub-Decision Alternatives (`D1.2`–`D1.4`)
| Sub-Decision | Chosen Pattern | Rejected Alternative & Why Rejected |
| :--- | :--- | :--- |
| **`D1.2` Partition Key** | `claim_id` / `fnol_id` (`24`/`12` partitions) | **`market_id`-only key:** Caps parallelism at 6 consumers (`MKT-01`–`MKT-06`), causing severe single-partition queueing during regional storms. |
| **`D1.3` Delivery Guarantee** | At-Least-Once Outbox + Idempotent Consumers | **Kafka EOS (`transactions`) alone:** Only spans Kafka-to-Kafka, failing across PostgreSQL + Kafka + external banking/ERP payout rails. |
| **`D1.4` 10-Yr WORM Sync** | Continuous `5–15 min` Sink + Nightly Recon | **Day-29 Batch Dump prior to expiry:** Single failed batch window loses unarchived events permanently when `14–30d` broker retention purges. |
| **`D1.4` ACL Integrity** | `raw_payload_hash` + Fail-Closed DLQ | **Lenient truncation/default coercion:** Silently drops COBOL/SFTP fields, destroying non-repudiation in tail litigation (`JRN-05-Litigation-Recovery`). |

---

## Consequences & Trade-Offs (1:1 Mapped to Decisions)

| Decision | Positive Outcomes & NFRs Satisfied | Accepted Negative Consequence / Cost / Penalty | Mitigation Control |
| :--- | :--- | :--- | :--- |
| **`D1.1` Platform & Tenancy** | Lowers base FinOps & SRE overhead for 4 squads; guarantees zero-trust `SASL_OAUTHBEARER` + Private Link (`NFR-05-Zero-Trust-Security`) and `NFR-02-Throughput-500-Concurrent` storm capacity. | Shared-tenancy noisy-neighbor contention risk and governance dependency on Enterprise Platform Ops. | Hard client quotas (`25/50 MB/s`), pre-prod CAT load verification, and zero-code-change Confluent Cloud fallback (`Revisit When #1`). |
| **`D1.2` Partitioning, Durability & Sync/Async** | Evenly distributes CAT spikes across `24` intake pods (`NFR-02-Throughput-500-Concurrent`), preserves per-claim causal order, and avoids `PolicyMaster`/`ClaimsCore` lock-up (`NFR-01-Availability-99.9`). | `acks = all` + `min.insync.replicas = 2` across 3 AZs adds **`~5–12ms` produce latency** vs. `acks = 1`; async boundary introduces eventual consistency across contexts. | Strict sync/async split keeps reads (`NFR-03-Read-Latency-200ms`) and fraud (`NFR-06-Fraud-Latency-300ms`) off Kafka; `ADR-002`/`D2` handle Read-Your-Own-Writes & Saga compensations. |
| **`D1.3` Schemas, Outbox & DLQs** | Eliminates dual-write data loss (`INT-G2`), enables independent fortnightly releases without consumer breakage (`INT-G4`), and isolates poison pills (`INT-S4`). | Every squad must maintain `outbox_events`, `processed_event_ids`, DLQ replay runbooks, and `28`-day dual-publish discipline for breaking changes. | Standardized Outbox/Idempotency starter module across Squads 1–4 + CI Schema Registry gate. |
| **`D1.4` Zero-PII, WORM & Non-Repudiation** | Reconciles `10`-year WORM/audit immutability (`NFR-07-Retention-10yr-Audit`) with GDPR erasure (`NFR-08-PII-Field-Encryption`) without storing millions of Key Vault keys, and protects litigation evidence (`JRN-05-Litigation-Recovery`). | Keeping broker retention at `14–30d` (saving NVMe cost) makes downstream sink health critical; fail-closed ACLs require active DLQ operations for malformed legacy partner SFTP files. | Continuous `5–15 min` WORM sink + nightly offset-count reconciliation + automated DLQ triage alerts (`dlq_messages_total > 0`). |

---

## Resulting Architecture Principles & Guidelines *(Graduated to `D1_ArchitectureOverview`)*

This ADR establishes four durable cross-squad guidelines surfaced in **`D1_ArchitectureOverview`** (`PRN-01`, `PRN-09`, `PRN-10`):
1. **Async-First Cross-Context Events vs. Strict-SLA Sync Gate (`PRN-09`):** Cross-context state progression MUST flow asynchronously via Kafka (`Outbox` + `Idempotent Consumer`); synchronous REST/gRPC is permitted *only* for north-south client reads (`NFR-03-Read-Latency-200ms`), bounded real-time fraud scoring (`NFR-06-Fraud-Latency-300ms`, `280ms` CB), and `claims-ledger` `CP` financial checks.
2. **Cloud-Native Portability & Open-Standard Exit Readiness (`PRN-10`):** Prefer open wire protocols and formats (Apache Kafka API, Avro, PostgreSQL, OpenTelemetry, Kubernetes/CNCF) over proprietary cloud-locked messaging/SDKs so workloads remain portable across Azure, multi-cloud, or DORA exit targets with zero application rewrite.
3. **Zero-Plaintext-PII Envelopes (`PRN-01`):** Topic keys, headers, logs, and DLQs MUST never contain plaintext PII; sensitive payload fields use `subject_dek_registry` envelope encryption (`1–6` Key Vault KEKs).
4. **Fail-Closed ACL Non-Repudiation:** ACLs MUST hash (`raw_payload_hash`) and archive raw inbound payloads before transformation and reject malformed/truncated records to DLQ rather than silently coercing data.

---

## Architectural Fitness Functions (`APP-G4`)

| Fitness Function | Execution Stage | Pass/Fail Gate |
| :--- | :--- | :--- |
| **1. Schema Compatibility Gate** | CI/CD (PR merge) | `AsyncAPI 3.0` + Schema Registry `BACKWARD_TRANSITIVE` dry-run fails build on breaking field removal/type change. |
| **2. Zero-PII Envelope & Key Lint** | CI/CD & Staging Consumer | Automated payload/header scanner fails build if plaintext PII attributes appear in Kafka keys, headers, or unencrypted fields. |
| **3. CAT Burst & Quota Gate** | Pre-Prod (`k6` / Azure Load Testing) | `500` concurrent FNOLs sustained `>= 30 min` must yield produce P95 `< 50ms`, `0` broker `429`/quota throttles, and consumer lag drain `< 5 min`. |
| **4. DLQ & WORM Offset Reconciliation** | Production Runtime (Prometheus / Daily Job) | Alert immediately on `dlq_messages_total > 0`; nightly reconciliation between Kafka high-watermarks and WORM Blob manifests must equal `0` missing events prior to 14–30d expiry. |

---

## Revisit When

Re-open and amend `ADR-001` immediately if any of the following objective triggers occur:
1. **Shared Quota / Isolation Breach Pre-Pilot:** Enterprise Platform team cannot contractually commit `25 MB/s` ingress / `50 MB/s` egress quotas, Private Link, or `BACKWARD_TRANSITIVE` Schema Registry before `MKT-01` Wave 1 staging sign-off → **activate Dedicated Claims Confluent Cloud fallback (`D1.1`)**.
2. **Noisy-Neighbor Latency Violation:** Shared-cluster produce P95 exceeds `50ms` across two consecutive fortnightly sprints despite client quotas → **migrate `claims.*` namespaces to Dedicated Confluent Cloud**.
3. **Partition Saturation:** Peak CAT burst exceeds `4,000 msgs/s` or `24` intake partitions bottleneck AKS HPA consumer scaling → **re-partition to `48` partitions (or major-versioned topic `.v2`)**.
4. **In-Country Residency Mandate:** Any market (`MKT-01`–`MKT-06`) enacts hard in-country Kafka broker residency blocking shared regional brokers → **provision market-isolated regional Kafka cluster**.

---

## Appendix: Throughput & Quota Sizing Rationale (`NFR-02-Throughput-500-Concurrent`)

| Parameter | Sizing Basis / Calculation | Result |
| :--- | :--- | :--- |
| **Steady-State Load** | `850,000` claims/year ÷ `365` ≈ `2,329` claims/day (~`97`/hr; `< 0.1` claims/sec avg, ~`0.5–1` event/sec across lifecycle). | `< 10 KB/s` avg |
| **Peak CAT Intake Burst** | `500` concurrent in-flight FNOL submissions at `~0.5–1.0s` write latency (`[ASSUMPTION: AMB-01]`) = **`500–1,000` FNOL/s**. | `500–1,000` FNOL/s |
| **Peak Event Fan-Out** | Each FNOL triggers ~`4` rapid pipeline events (`FNOLSubmitted`, `CoverageVerified`, `FraudScored`, `ClaimOpened` / `ReserveSet`) + `PolicyMaster`/`ClaimsCore` ACL syncs. | **`2,000–4,000` msgs/s** |
| **Ingress Quota (`25 MB/s`)** | `4,000 msgs/s × ~4 KB` avg Avro envelope (incl. encrypted PII block + headers) = `~16 MB/s` peak + `~50%` headroom for storm replay & strangler catch-up. | **`25 MB/s` ingress floor** |
| **Egress Quota (`50 MB/s`)** | Core topics consumed simultaneously by `~2.5` consumer groups on average (`claims-adjudication`, `fraud-feature-stream-processor`, `ADLS Gen2`/WORM sink, `claimscore-strangler-acl`) = `~40 MB/s` + lag catch-up headroom. | **`50 MB/s` egress floor** |
