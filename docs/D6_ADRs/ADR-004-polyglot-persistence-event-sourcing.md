# ADR-004: Polyglot Persistence, CAP Theorem, Primary–Replica vs. CQRS, Sharding Keys & Immutable 10-Yr Audit/Retention

- **Status:** Accepted *(Phase 2 Human Sign-Off Complete — 2026-12-20)*
- **Date:** 2026-12-20
- **Priority:** `P0-Critical`
- **Impacted NFRs:** `NFR-02-Throughput-500-Concurrent`, `NFR-03-Read-Latency-200ms`, `NFR-04-DR-RTO4h-RPO1h`, `NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`
- **Impacted Contexts:** `claims-intake`, `claims-adjudication`, `claims-ledger`, `fraud-intelligence`, `partner-ecosystem`
- **Impacted Personas & Journeys:** `PER-01-Claimant` .. `PER-07-Finance-Compliance-Regulator` | `JRN-01-STP-Claims-Intake` .. `JRN-06-GDPR-Erasure-Retention`
- **Rubric Coverage:** `APP-G2`, `DAT-B1`, `DAT-B5`, `DAT-S1`, `DAT-S3`, `DAT-S5`, `DAT-G4`, `DAT-G5`, `INT-G2`, `SEC-B4`, `SEC-S3`, `SEC-G3`

---

## Context

ProtectYou's claims modernization introduces sharply conflicting data requirements across **6 regional markets (`MKT-01`–`MKT-06`)** and **~850,000 claims/year**:
1. **Strict Financial Accuracy vs. CAT Burst Scale:** `claims-ledger` MUST enforce double-entry accounting across `INDEMNITY`, `ALAE`, `ULAE_ALLOCATION`, `DEDUCTIBLE`, `SALVAGE_RECOVERY`, `SUBROGATION_RECOVERY`, and `PAYMENT_VOIDED` with zero dirty reads or lost updates, while `claims-intake` absorbs `500` concurrent CAT FNOL writes (`NFR-02-Throughput-500-Concurrent`) and `claims-adjudication` serves unified workbench reads within `<= 200ms` P95 (`NFR-03-Read-Latency-200ms`).
2. **Same-Shape Reads vs. Cross-Context Projections:** Determine where simple Primary–Replica read offloading (`MongoDB` / `PostgreSQL`) eliminates CQRS complexity and where CQRS is genuinely mandatory.
3. **10-Year Immutability vs. GDPR Right to Erasure:** `NFR-07-Retention-10yr-Audit` requires `10-year` immutable audit logs (`claim_event_stream`, `Blob WORM`, `ADLS Gen2` archives) and SOX financial retention, whereas `NFR-08-PII-Field-Encryption` (`JRN-06-GDPR-Erasure-Retention`) mandates verifiable PII erasure upon `SubjectErasureRequested` from the AS-IS Enterprise Consent & Privacy Hub—without corrupting tail-litigation admissibility (`JRN-05-Litigation-Recovery`).
4. **6-Market Data Segregation:** Isolate tenant/market records logically (`MKT-06` heightened privacy rules) without multiplying database HA/DR costs by `6x`.

---

## Decision

We lock five cohesive data-architecture decisions (`D4.1`–`D4.5`):

- **`D4.1` Disciplined Polyglot Store Selection, Per-Context Instance Isolation & CAP Alignment (`DAT-B1`, `DAT-G4`):**
  Standardize across **4 distinct storage technologies** matched to workload consistency (CAP) and access pattern—and enforce **Database-per-Bounded-Context isolation** using dedicated **Azure Database for PostgreSQL Flexible Server instances** per transactional context (never one shared monolithic PostgreSQL instance across all contexts, and never `6x` market-specific clusters per context):
  - **Per-Context PostgreSQL Flexible Servers (Strict `CP`, Zero Cross-DB Joins):**
    1. **`pg-claims-intake` (`claims_intake`, Squad 1):** Stores `fnol_submissions` (`JSONB` + GIN for `24–72h` staggered FNOLs), bitemporal `policy_snapshots` (`ADR-003`), `document_metadata`, `idempotency_keys`, and `outbox_events` (`INT-G2`) + dedicated Read Replica. Isolated physically so `500`-concurrent CAT FNOL bursts (`NFR-02-Throughput-500-Concurrent`) cannot starve ledger CPU/IOPS.
    2. **`pg-claims-adjudication` (`claims_adjudication`, Squad 2):** Stores SHA-256 hash-chained `claim_event_stream`, `saga_state`, `adjuster_task_queue`, `outbox_events`, and CQRS `claim_read_view` (with Read Replica offloading for `NFR-03-Read-Latency-200ms`).
    3. **`pg-claims-ledger` (`claims_ledger`, Squad 3 — Dedicated SOX `CP` Financial Tier):** Isolated Flexible Server enforcing `SERIALIZABLE`/`REPEATABLE READ` isolation, zero `UPDATE`/`DELETE` DB grants on `ledger_entries`, `reserve_positions`, `payment_instructions`, `recovery_cases`, and `sox_reconciliation_batches`, locked down via SOX Entra IAM (`SEC-S5`). Under network partitions (`P`), `claims-ledger` rejects conflicting writes rather than sacrificing balance consistency (`C`).
    4. **`pg-partner-ecosystem` (`partner_ecosystem`, Squad 4):** Stores `partner_directory`, `partner_dispatches`, and `inbound_sftp_quarantine`.
    5. **`pg-privacy-dek-registry` (`subject_dek_registry`, Cross-Cutting Privacy/Security):** Isolated Flexible Server holding wrapped `(subject_id, claim_id)` DEKs under Segregation of Duties (`SoD`), preventing application DBAs or WORM storage admins from accessing wrapping keys (`NFR-08-PII-Field-Encryption`).
  - **Azure Cache for Redis Enterprise (Bounded-TTL Read/Feature Store):** Sub-millisecond online fraud feature store (`fraud-intelligence`, `NFR-06-Fraud-Latency-300ms <= 300ms`), `60s` `PolicySnapshot` cache (`ADR-003`), hot claim summary cache, and bounded-TTL DEK cache evicted on `SubjectErased`.
  - **Azure Blob Storage (`Cool`/`Archive` with Time-Based `WORM` Immutability Lock):** Immutable `10-year` claim documents (`ClaimDocument`), encrypted raw ACL audit payloads (`raw_payload_hash`), and long-term audit snapshots (`NFR-07-Retention-10yr-Audit`).
  - **ADLS Gen2 (`Delta Lake`/`Parquet` Staging) → Enterprise Data Architecture Office (`Snowflake` / Data Mesh `DAT-G1`):** Claims lands immutable Kafka events via `5–15 min` Kafka Connect into ADLS Gen2 Delta/Parquet (`2–5y` analytical staging + ML training sets) and publishes governed **Claims Domain Data Products** (`Microsoft Purview` + `OpenLineage`, `DAT-G3`) into the Enterprise Data Office platform (`market-assumptions.md`).

  #### Table A.0 — Bounded-Context-to-Datastore Isolation Matrix *(Synced with `00-specs/bounded-contexts.yaml`)*
  | Bounded Context / Tier | Primary Operational Store & Instance | Secondary / Cache / Object Store | CAP / Consistency Profile |
  | :--- | :--- | :--- | :--- |
  | **`claims-intake` (`Squad 1`)** | `pg-claims-intake` (`claims_intake`) + Read Replica | Azure Blob WORM (`ClaimDocument`), Redis (`60s` `PolicySnapshot`) | `CP` writes + ACID Outbox; Replica reads |
  | **`claims-adjudication` (`Squad 2`)** | `pg-claims-adjudication` (`claims_adjudication`) + Read Replica | Redis Enterprise (hot claim summaries) | `CP` command/event stream; bounded `EC` (`< 500ms`) CQRS read view |
  | **`claims-ledger` (`Squad 3`)** | `pg-claims-ledger` (`claims_ledger`, dedicated SOX tier) | Immutable ledger archives via Kafka → WORM | Strict **`CP`** ACID only (zero stale/CQRS reads) |
  | **`fraud-intelligence` (`Squad 4`)** | Azure Cache for Redis Enterprise (Online Feature Store) | ADLS Gen2 Delta Lake + Microsoft Purview (`DAT-G1`/`DAT-G3`) | Low-latency online reads (`<= 55ms`) + async ring/batch |
  | **`partner-ecosystem` (`Squad 4`)** | `pg-partner-ecosystem` (`partner_ecosystem`) | Blob WORM quarantine payloads | `CP` dispatch state + Transactional Outbox |
  | **Privacy Key Tier (`Cross-Cutting`)** | `pg-privacy-dek-registry` (`subject_dek_registry`) | `1–6` Key Vault Managed HSM KEKs + Redis DEK cache (`TTL`) | Strict `CP` + SoD separation from WORM & context DBs |

- **`D4.2` Primary–Replica Read Offloading vs. Scoped CQRS & Event Sourcing (`DAT-S3`, `INT-G2`, `NFR-03-Read-Latency-200ms`):**
  Reject blanket CQRS across every service *and* reject Primary–Replica-only everywhere:
  - **PostgreSQL Read Replicas (`Primary–Replica` Offloading, `PRN-05`):** Applied to `claims-intake` (`fnol_submissions`, `PolicySnapshot` ODS) and `partner-ecosystem` where reads share the write model's shape by primary key (`fnol_id`, `policy_id`). Avoids redundant event-projection pipelines.
  - **Scoped CQRS + Append-Only Event Sourcing (`claims-adjudication`):** `claims-adjudication-command-service` persists an append-only, per-`claim_id` **SHA-256 hash-chained `claim_event_stream`** (`NFR-07-Retention-10yr-Audit`, `INT-G2`), while `claims-query-projection-service` materializes `claim_read_view` (joining claim lifecycle state, `PolicySnapshot` summary, `FraudScored` reason codes, `DamageEstimate`, and `ClaimLedger` reserve/payout totals). Accepts bounded **Eventual Consistency (`EC`, `< 500ms` target lag)** on workbench dashboards so `GET /v1/claims/*` hits a single indexed row in `< 30ms` (`NFR-03-Read-Latency-200ms <= 200ms` P95) without scatter-gather RPCs—while `claims-ledger` never reads from CQRS (`CP` primary reads only).

- **`D4.3` Partitioning, Sharding Keys & 6-Market Segregation (`DAT-S1`, `MKT-01`–`MKT-06`):**
  Adopt **Logical Market Segregation inside each Context-Dedicated Multi-AZ PostgreSQL Flexible Server** rather than multiplying into `6x` physical DB clusters per market (`24+` clusters):
  - **Composite Partitioning (`DAT-S1`):** Partition high-write tables (`fnol_submissions`, `claim_event_stream`, `claim_read_view`, `ledger_entries`) declaratively by **`LIST(market_id)` → `RANGE(submitted_month)` → `HASH(claim_id)`** (`8`–`16` hash sub-partitions for hot markets like `MKT-02` and `MKT-03`). Pair with `PgBouncer` transaction-mode pooling to absorb `500` concurrent CAT writes (`NFR-02-Throughput-500-Concurrent`) and `10-year` partition archival detachment without vacuum/index bloat.
  - **Mandatory Enforcement:** Enforce PostgreSQL **Row-Level Security (`RLS`)** bound to session `app.market_id` claims + schema-level isolation, keeping `MKT-06` PII logically segregated under scoped DEKs (`NFR-08-PII-Field-Encryption`) while preserving `NFR-04-DR-RTO4h-RPO1h` single-control-plane regional failover (`3` AZ HA + Paired-Region async replica).

- **`D4.4` 10-Year Immutability vs. GDPR Erasure — Envelope Crypto-Shredding (`NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`, `SEC-G3`, `DAT-S5`):**
  Adopt **Operationalized Envelope Crypto-Shredding** (`PRN-01`) over Externalized PII Vault, Kafka Log Compaction, and Topic/WORM Rewriting:
  - **Bounded-Growth Key Registry Architecture:** Store **`1–6` Customer-Managed KEKs** (per market/privacy tier) in **Azure Key Vault Managed HSM**, wrapping **`(subject_id, claim_id)` AES-256-GCM DEKs** inside an isolated, access-controlled **`subject_dek_registry` PostgreSQL store (`~1–2 GB` across `10M` records)**—never storing millions of raw DEK objects directly inside Key Vault. Annual KEK rotation re-wraps `subject_dek_registry` entries in minutes without rewriting `10-year` WORM blobs or Delta Lake files.
  - **GDPR Erasure Flow (`JRN-06-GDPR-Erasure-Retention`):** Upon receiving authoritative `SubjectErasureRequested` from the AS-IS **Enterprise Consent & Privacy Hub**, Claims verifies `legal_hold_flag` (`PER-04-SIU-Investigator` fraud hold or `PER-06-Legal-Recovery-Partner` active litigation). If clear, Claims irreversibly deletes the subject's DEK row in `subject_dek_registry`, emits `SubjectErased` to evict bounded-TTL consumer Redis DEK caches, and leaves all `10-year` WORM archives, SHA-256 `claim_event_stream` hash chains, and non-PII `INDEMNITY`/`ALAE` ledger journals completely intact (`NFR-07-Retention-10yr-Audit`).

- **`D4.5` 10-Year Tiered Retention Lifecycle (`DAT-B5`, `DAT-G5`):**
  Enforce automated lifecycle transitions per partition/claim age: **Hot Operational DB (`0–2 yrs`, PostgreSQL)** → **Cool Analytical Staging (`2–5 yrs`, ADLS Gen2 Parquet/Delta)** → **Cold Immutable Archive (`5–10+ yrs`, Azure Blob Archive with time-based `WORM` lock)**—detaching aged monthly partitions from PostgreSQL once archived and verified via nightly offset/checksum reconciliation (`ADR-001`).

---

## Alternatives Considered

### Table A — Operational Database Options (`D4.1`–`D4.3`)
| Option | Strengths | Concrete Rejection / Trade-Off Rationale |
| :--- | :--- | :--- |
| **1. Disciplined Polyglot: PostgreSQL (`JSONB` + Read Replicas + `LIST/RANGE/HASH` + RLS) + Scoped CQRS + Redis + WORM/Delta *(Selected)*** | Combines strict `CP` ACID ledger + Transactional Outbox with `JSONB` document flexibility, native `tstzrange` bitemporal constraints (`ADR-003`), open-standard portability (`PRN-10`), and predictable PaaS TCO. | Requires operating `5` context-dedicated Flexible Server instances (`pg-claims-*` + `pg-privacy-dek-registry`), explicit `claim_read_view` projection operations, and `PgBouncer` connection tuning under CAT bursts. |
| **2. MongoDB (`Atlas on Azure` / `Cosmos DB for MongoDB`) Replica Sets (`w:majority` + `secondaryPreferred`)** | Natural JSON storage for staggered `24–72h` FNOLs; `secondaryPreferred` handles same-shape read offloading natively. | Single-context replica reads still cannot join `Claim`, `PolicySnapshot`, `FraudScored`, and `ClaimLedger` without cross-service RPCs (`NFR-03-Read-Latency-200ms`); adds MongoDB operational/licensing stack outside ProtectYou's Java SQL expertise and weakens relational bitemporal/SOX ledger guarantees. |
| **3. Azure Cosmos DB (`NoSQL`) + Change Feed** | Turnkey horizontal partitioning, `< 10ms` single-item reads, and native Change Feed for CQRS projections. | Unbounded `RU/s` burst pricing under `500`-concurrent CAT surges + `5x` read polling spikes (`NFR-02-Throughput-500-Concurrent`), `16 MB` logical partition / cross-partition query penalties for ledger reporting, and proprietary Azure SDK lock-in (`PRN-10`). |
| **4. Single Shared Azure SQL DB / SQL Server (All Contexts)** | Familiar RDBMS ACID semantics and native SQL tooling. | Shared physical database risks cross-context schema coupling (`ADR-002`) and table-lock contention; high-tier Hyperscale/Enterprise vCore licensing plus proprietary T-SQL lock-in (`PRN-10`). |
| **5. Apache Cassandra (`AP` Ring)** | Linear write throughput across commodity nodes for high-ingestion event capture. | `AP` tunable consistency + Last-Write-Wins violates strict double-entry financial safety (`INDEMNITY`/`ALAE` reserves) and prevents local ACID `Outbox` commits without costly Paxos (`LWT`) latency spikes. |

### Table A.1 — Weighted Decision Matrix (MCDA — Operational Persistence Architecture, `D4.1`–`D4.3`)
`[ASSUMPTION: Weighted 1–5 evaluation rubric (1 = Poor, 3 = Adequate, 5 = Strong) tailored to P&C CAP requirements, CAT throughput/read SLAs, 6-market segregation, portability, and FinOps predictability.]`

| Evaluation Criterion | Weight | PostgreSQL Polyglot + Scoped CQRS + Redis | Single Shared Azure SQL | MongoDB Replica Sets (`w:majority`) | Cosmos DB (`NoSQL`) + Change Feed | Apache Cassandra (`AP`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. CAP Alignment (`CP` Financial Ledger + Local ACID Outbox)** | **25%** | **5** (`1.25`) | **5** (`1.25`) | 3 (`0.75`) | 3 (`0.75`) | 1 (`0.25`) |
| **2. CAT Write Burst & P95 Read SLA (`NFR-02-Throughput-500-Concurrent`, `NFR-03-Read-Latency-200ms`)** | **20%** | 4 (`0.80`) | 3 (`0.60`) | 4 (`0.80`) | **5** (`1.00`) | **5** (`1.00`) |
| **3. Staggered `24–72h` Flexibility + Relational/Bitemporal Fit** | **15%** | **5** (`0.75`) | 3 (`0.45`) | 4 (`0.60`) | 3 (`0.45`) | 2 (`0.30`) |
| **4. 6-Market Segregation, Multi-AZ HA & DR (`NFR-04-DR-RTO4h-RPO1h`)** | **15%** | **5** (`0.75`) | 3 (`0.45`) | 4 (`0.60`) | 4 (`0.60`) | 4 (`0.60`) |
| **5. Cloud-Native Portability (`PRN-10`) & 60-Eng SQL Skill Fit** | **15%** | **5** (`0.75`) | 4 (`0.60`) | 3 (`0.45`) | 1 (`0.15`) | 2 (`0.30`) |
| **6. CAT Burst FinOps Predictability & Total Cost** | **10%** | **5** (`0.50`) | 3 (`0.30`) | 3 (`0.30`) | 2 (`0.20`) | 3 (`0.30`) |
| **Weighted Total (`max 5.00`)** | **100%** | **4.80** | **3.65** | **3.50** | **3.15** | **2.75** |

### Table B.1 — 10-Yr Immutability vs. GDPR Erasure Options (`D4.4`, `SEC-G3`, `DAT-S5`)
| Mechanism | How GDPR Erasure Works | Concrete Rejection / Selection Rationale |
| :--- | :--- | :--- |
| **1. Envelope Crypto-Shredding (`1–6` HSM KEKs + `subject_dek_registry`) *(Selected)*** | Destroy `(subject_id, claim_id)` DEK row after verifying `legal_hold_flag=false`; emit `SubjectErased`. | Preserves `10-yr` Blob WORM locks, SHA-256 audit hash chains, and offline litigation replay while rendering erased PII mathematically unrecoverable. **Trade-off:** Requires operating `subject_dek_registry` + Redis cache invalidation. |
| **2. Externalized PII Vault (Zero-PII-in-Events/WORM)** | Store only `subject_id` tokens in claims/Kafka/WORM; delete customer record in central PII Vault on DSAR. | Every claim read (`<= 200ms`), fraud check (`<= 300ms`), and litigation replay must call the central Vault synchronously (SPOF + latency penalty). Worse, mutating current addresses/names in the Vault corrupts historical *"what was declared at FNOL"* audit evidence unless Vault history is also 10-year append-only—recreating the same erasure problem. |
| **3. Kafka Log Compaction (`cleanup.policy=compact`)** | Produce null-payload Kafka tombstones by key so Kafka deletes older values on compaction. | Violates `NFR-07-Retention-10yr-Audit` by discarding intermediate audit state transitions, compaction timing is non-deterministic, and downstream WORM/Delta archives retain pre-tombstone records anyway. |
| **4. Topic / WORM File Rewriting** | Filter/rewrite Kafka topics or overwrite WORM archives without erased subjects. | Physically blocked by Azure Blob immutable WORM time-locks, breaks SHA-256 audit hash chains (`SOX`), and introduces outage/corruption risk across `10-yr` archives. |

### Table B.2 — Weighted Decision Matrix (MCDA — Immutability vs. GDPR Erasure, `D4.4`)
| Erasure Decisioning Criterion | Weight | Envelope Crypto-Shredding (`KEKs + DEK Registry`) | Externalized PII Vault (`Zero-PII Events`) | Kafka Log Compaction | Destructive WORM/Topic Rewrite |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **1. 10-Yr WORM & Hash-Chain Audit Integrity (`NFR-07-Retention-10yr-Audit`, SOX)** | **30%** | **5** (`1.50`) | **5** (`1.50`) | 1 (`0.30`) | 1 (`0.30`) |
| **2. Verifiable GDPR Erasure + Legal-Hold Gate (`JRN-06-GDPR-Erasure-Retention`)** | **25%** | **5** (`1.25`) | **5** (`1.25`) | 2 (`0.50`) | 3 (`0.75`) |
| **3. P95 Read SLA & Historical Point-in-Time Replay (`JRN-05-Litigation-Recovery`)** | **20%** | **5** (`1.00`) | 2 (`0.40`) | 2 (`0.40`) | 1 (`0.20`) |
| **4. Key Registry Scalability & KEK Rotation Blast-Radius (`5M–15M` Subjects)** | **15%** | **5** (`0.75`) | 4 (`0.60`) | **5** (`0.75`) | **5** (`0.75`) |
| **5. Cross-Service Coupling & Operational Simplicity** | **10%** | 4 (`0.40`) | 2 (`0.20`) | 3 (`0.30`) | 1 (`0.10`) |
| **Weighted Total (`max 5.00`)** | **100%** | **4.90** | **3.95** | **2.25** | **2.10** |

---

## Consequences & Trade-Offs (1:1 Mapped to Decisions)

| Decision | Positive Outcomes & NFRs Satisfied | Accepted Negative Consequence / Cost / Penalty | Mitigation Control |
| :--- | :--- | :--- | :--- |
| **`D4.1` Disciplined Polyglot + `CP` Ledger** | Prevents double-entry ledger drift (`INDEMNITY`/`ALAE`), avoids Cosmos `RU/s` CAT cost spikes (`PRN-10`), isolates SOX/CAT blast radius across context-dedicated servers, and meets `< 300ms` Redis fraud lookups (`NFR-06-Fraud-Latency-300ms`). | Operating `4` storage technologies plus `5` dedicated PostgreSQL Flexible Server instances (`pg-claims-*` + `pg-privacy-dek-registry`) adds base PaaS VM/Private Endpoint cost vs. one giant DB. | Shared Terraform/IaC PostgreSQL module (`D4`/`ADR-007`), `ArchUnit` boundary gates, and Entra Managed Identities scoped 1:1 to each context instance. |
| **`D4.2` Read Replicas + Scoped CQRS** | Eliminates redundant CQRS plumbing in `claims-intake` while guaranteeing `<= 200ms` P95 adjuster workbench reads (`NFR-03-Read-Latency-200ms`) and immutable `claim_event_stream` (`INT-G2`). | Introduces `< 500ms` projection lag between command acceptance and `claim_read_view` updates; requires projection-rebuild tooling if schema versions evolve. | `202 Accepted` + `ETag`/primary read fallback for intake (`ADR-002`) + versioned blue-green CQRS table re-indexing from `claim_event_stream`. |
| **`D4.3` `LIST/RANGE/HASH` + `RLS` Segregation** | Cuts DB infrastructure spend by ~`5x` vs. `6` separate clusters while enforcing `market_id` isolation (`MKT-01`–`MKT-06`) and simplifying `NFR-04-DR-RTO4h-RPO1h` DR. | Cross-market schema/vacuum maintenance must respect shared cluster resource limits; noisy CAT storms in `MKT-02` share underlying IOPS unless throttled. | Independent `LIST(market_id)` sub-partitions, `PgBouncer` per-context pool caps, and `ResourceGovernor`/IOPS sizing in `ADR-007`. |
| **`D4.4` Envelope Crypto-Shredding** | Reconciles `NFR-07-Retention-10yr-Audit` WORM/SOX immutability with GDPR erasure (`JRN-06-GDPR-Erasure-Retention`), scales to `15M+` subjects (`~1–2 GB` registry), and supports minute-scale KEK rotation. | Encrypted historical event blobs remain stored as ciphertext (requires legal sign-off that DEK destruction = anonymized under GDPR) and adds `subject_dek_registry` HA/backup criticality. | Zone-redundant HA + geo-replicated `subject_dek_registry` backups separated from ciphertext WORM permissions (`SoD`), plus `legal_hold_flag` enforcement. |
| **`D4.5` Hot / Cool / Archive WORM Tiering** | Contains PostgreSQL hot-storage FinOps growth across `10` years (`DAT-G5`) while guaranteeing tamper-evident archival (`NFR-07-Retention-10yr-Audit`). | Queries spanning claims `> 2` years old (tail litigation `JRN-05-Litigation-Recovery`) incur cold hydration latency rather than `< 200ms` hot reads. | `claims-adjudication` triggers async rehydration from Blob WORM/ADLS upon `ClaimReopened` (`SLA <= 15 min` cool / `<= 4h` archive). |

---

## Resulting Architecture Principles & Guidelines *(Graduated to `D1_ArchitectureOverview`)*

1. **`PRN-01` Immutability-by-Design & PII Crypto-Shredding *(Finalized via `ADR-004`)*:** Envelope encryption (`1–6` Key Vault HSM KEKs + `(subject_id, claim_id)` DEKs in `subject_dek_registry`) MUST isolate reversible PII from `10-year` immutable WORM/ledger/hash-chain records; zero plaintext PII in Kafka keys, headers, or DLQs.
2. **`PRN-05` Strict `CP` ACID Financial Ledger vs. Scoped CQRS *(Finalized via `ADR-004`)*:** `claims-ledger` MUST enforce strict `CP` ACID reads/writes; single-context flat reads use PostgreSQL Read Replicas; CQRS (`claim_read_view`) is scoped exclusively to multi-context adjuster/claimant read projections (`NFR-03-Read-Latency-200ms`).
3. **`PRN-13` Logical Market Segregation via Partitioning + RLS *(New)*:** Segregate `MKT-01`–`MKT-06` via `LIST(market_id)` → `RANGE(submitted_month)` → `HASH(claim_id)` partitioning + PostgreSQL `RLS` + market-scoped encryption keys rather than `6x` physical DB cluster proliferation.

---

## Architectural Fitness Functions (`APP-G4`, `DAT-S1`, `SEC-G3`)

| Fitness Function | Execution Stage | Pass/Fail Gate |
| :--- | :--- | :--- |
| **1. Crypto-Shredding & Hash-Chain Verification** | CI Integration + Quarterly Audit | Simulated `SubjectErasureRequested` renders PII undecipherable (`0` plaintext PII tokens recoverable), preserves `claim_event_stream` SHA-256 chain validity, and blocks erasure if `legal_hold_flag=true`. |
| **2. RLS Cross-Market Isolation Penetration Test** | CI Security Gate (`claims-*`) | Automated test querying `MKT-01` claim/ledger IDs under an `MKT-02` session `app.market_id` MUST return `0` rows at the PostgreSQL engine layer. |
| **3. Double-Entry & `UPDATE/DELETE` Denial Gate** | DB Migration + CI (`claims-ledger`) | Migration fails if `claims-ledger` application role holds `UPDATE` or `DELETE` grants on `ledger_entries`, or if `RESERVE_SET`/`INDEMNITY`/`ALAE` debits ≠ credits. |
| **4. Projection Lag & Read Latency Under CAT Load** | Pre-Prod (`k6`) | Under `500` concurrent FNOL writes + `5x` polling (`NFR-02-Throughput-500-Concurrent`), `GET /v1/claims/*` P95 stays `<= 200ms` (`NFR-03-Read-Latency-200ms`) and `claim_read_view` lag stays `< 1,000ms`. |

---

## Revisit When

1. **In-Country Physical Residency Legislation (`MKT-06` or New Market):** A national regulator mandates physically isolated sovereign database servers or in-country storage → detach the market's `LIST(market_id)` partition into a dedicated market-regional PostgreSQL cluster (`1` config/routing change via `market_id`).
2. **Sustained CQRS Lag Above SLA:** `claim_read_view` projection lag exceeds `2s` at `P95` during CAT bursts despite partition indexing → promote hot active-claim summaries into Azure Cache for Redis Enterprise write-through cache ahead of PostgreSQL.
3. **Regulatory Prohibition of Ciphertext Retention Under Erasure:** A regional Data Protection Authority rules that encrypted residual PII on WORM media does not satisfy erasure even after DEK destruction → transition future closed claims to **Externalized PII Vault** (`zero-PII-in-WORM`) for newly generated archives.
4. **Tiered Cold Rehydration SLA Breach:** Tail-litigation reopenings (`JRN-05-Litigation-Recovery`) exceed `5%` of closed volume between years `2–5` → extend hot PostgreSQL retention from `2` to `3` years for `MKT-04` bodily-injury partitions.
