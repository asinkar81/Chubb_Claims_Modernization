# D5 — Data Architecture (ProtectYou Insurance)

- **Document Status:** Finalized Phase 3B Submission Deliverable *(Aligned to `D1`, `ADR-001`, `ADR-003`, `ADR-004`, `ADR-005`, `00-specs/`, `nfr_data_traceability.xlsx`)*
- **Initiative:** ProtectYou Insurance — Claims Modernisation Initiative (`CECI` Take-Home Assessment)
- **Primary Rubric Coverage:** `DAT-B1`–`DAT-G5`, `APP-G2`, `SEC-G3`, `INT-G2`

---

## 1. Disciplined Polyglot Persistence, Per-Context Isolation & CAP Theorem (`DAT-B1`, `DAT-G4`)

Per `ADR-004` (`4.80/5.00`), ProtectYou standardizes across **`4` distinct storage technologies** mapped to CAP guarantees and isolates relational workloads into **`5` dedicated Azure Database for PostgreSQL Flexible Server instances** (never one monolithic database and never `24+` market-specific clusters):

#### Table 1.1 — Bounded-Context-to-Datastore & CAP Consistency Matrix (`DAT-G4`)
| Bounded Context / Tier | Primary Operational Store | Secondary / Cache / Object / Lake Store | CAP Choice & Consistency Rationale |
| :--- | :--- | :--- | :--- |
| **`claims-intake` (`Squad 1`)** | **`pg-claims-intake`** (`fnol_submissions` `JSONB`+GIN, bitemporal `policy_snapshots`, `idempotency_keys`, `outbox_events`) + Read Replica | `Blob WORM` (`ClaimDocument`), `Redis` (`60s` `PolicySnapshot`) | **`CP`** ACID writes (`Outbox` + `24–72h` `JSONB`); Primary–Replica read offloading (`PRN-05`) |
| **`claims-adjudication` (`Squad 2`)** | **`pg-claims-adjudication`** (`claim_event_stream` SHA-256 hash chain, `saga_state`, `claim_read_view`) + Read Replica | `Redis Enterprise` (hot claim summaries) | **`CP`** command/event stream; bounded **`EC` (`< 500ms` lag)** on CQRS `claim_read_view` (`NFR-03-Read-Latency-200ms`) |
| **`claims-ledger` (`Squad 3`)** | **`pg-claims-ledger`** (`ledger_entries` append-only with `zero UPDATE`/`DELETE` grants, `reserve_positions`, `payment_instructions`, `recovery_cases`, `sox_reconciliation_batches`) | `10-yr` Blob WORM archive via Kafka sink | Strict **`CP` (`SERIALIZABLE` / `REPEATABLE READ`)**; rejects conflicting writes on partition, never reads CQRS |
| **`fraud-intelligence` (`Squad 4`)** | **`Redis Enterprise`** (Online sliding-window counters `<= 55ms`) | **`ADLS Gen2 Delta Lake`** → `Snowflake` Data Mesh (`DAT-G1`) | Sub-second online reads (`NFR-06-Fraud-Latency-300ms`) + async ring/offline training (`DAT-G2`) |
| **`partner-ecosystem` (`Squad 4`)** | **`pg-partner-ecosystem`** (`partner_directory`, `partner_dispatches`, `inbound_sftp_quarantine`) | `Blob WORM` raw quarantined payloads | **`CP`** ACID dispatch state + Transactional Outbox |
| **Privacy Key Tier (`SoD`)** | **`pg-privacy-dek-registry`** (`1–2 GB` wrapped `(subject_id, claim_id)` DEKs) | `1–6` Key Vault Managed HSM KEKs + `Redis` DEK cache (`TTL`) | **`CP`** isolated under Segregation of Duties (`NFR-08-PII-Field-Encryption`) |

- **Rejected Datastores (`ADR-004`):** **MongoDB** (`Atlas`/`Cosmos Mongo` `w:majority` + `secondaryPreferred`, `3.50` — cannot join multi-context adjuster summaries without RPCs and duplicates skills); **Azure Cosmos DB `NoSQL`** (`3.15` — unpredictable CAT burst `RU/s` costs + SDK lock-in `PRN-10`); **Apache Cassandra** (`2.75` — `AP`/Last-Write-Wins unsafe for `INDEMNITY`/`ALAE` ledgers and ACID `Outbox`).

---

## 2. Market Partitioning (`DAT-S1`), Bitemporal ODS, Event Sourcing & Scoped CQRS (`DAT-S3`, `APP-G2`)

- **Composite Partitioning & Logical Segregation (`DAT-S1`, `PRN-13`):** High-write tables (`fnol_submissions`, `claim_event_stream`, `claim_read_view`, `ledger_entries`) partition declaratively by **`LIST(market_id)` → `RANGE(submitted_month)` → `HASH(claim_id)`** (`8`–`16` hash sub-partitions in `MKT-02`/`MKT-03`). Combined with PostgreSQL **Row-Level Security (`RLS`)** (`app.market_id`) and **`PgBouncer`** transaction pooling, this absorbs `500` concurrent CAT writes (`NFR-02-Throughput-500-Concurrent`) and enables lock-free partition detachment at the `2-year` Hot→Cool boundary without `6x` physical cluster spend.
- **Bitemporal `PolicySnapshot` ODS (`ADR-003`, `PRN-03`):** `policy_snapshots` uses native PostgreSQL **`tstzrange` + `btree_gist` (`EXCLUDE USING GIST`)** over `(policy_id WITH =, valid_time WITH &&, system_time WITH &&)` so coverage verification queries exact `LossEvent.date_of_loss` (`valid_time @> date_of_loss`) without overlapping window corruption, achieving `< 25ms` reads via Primary–Replica + `60s` Redis cache (`NFR-03-Read-Latency-200ms`).
- **Hash-Chained Event Sourcing + Scoped CQRS (`DAT-S3`, `INT-G2`):** `claims-adjudication-command-service` writes immutable, per-`claim_id` **SHA-256 hash-chained `claim_event_stream`** events (`audit_prev_hash` + `audit_hash` + `actor_id` + `correlation_id`). `claims-query-projection-service` materializes **`claim_read_view`** only where cross-context joins are required (`<= 30ms` lookup inside `NFR-03-Read-Latency-200ms`), while flat single-context stores (`claims-intake`, `PolicySnapshot`) use PostgreSQL Read Replicas (`PRN-05`).

---

## 3. Dual-Path Fraud Scoring & Asynchronous Blind-Index Graph Pipeline (`DAT-B4`, `DAT-S4`, `DAT-G2`)

![Dual-Path Fraud Scoring & Async Ring Pipeline](../../diagrams/rendered/fraud-dual-path-pipeline.png)

#### Table 3.1 — Dual-Path Fraud Pipeline Diagram-to-Text Parity Summary (`ADR-005`)
| Path / Component | Technology & Latency / SLA | Data Keys & Privacy Control | Business & Operational Role |
| :--- | :--- | :--- | :--- |
| **Path 1 — Online Feature Store** | `fraud-feature-stream-processor` (Kafka → **Redis Enterprise**, `<= 55ms` `MGET`) | Keyed deterministic **`HMAC-SHA256` blind indexes** (`vin_h`, `iban_h`, `phone_h`, `addr_h` — `0%` plaintext PII) | Maintains `7d`/`30d`/`90d` sliding velocity counters (`DAT-S4`), evicted on `SubjectErased` |
| **Path 1 — Sync Structured Tabular Scoring** | **Single-Stack Java 21 + `ORT` (`JNI`) on CPU AKS** (`<= 120ms`) + Git rules (`<= 40ms`) = **`<= 300ms`** | `Istio STRICT` mTLS gRPC (`280ms` CB); stamps **`model_id` + `model_version` + `model_sha256`** on `FraudScored` (`NFR-07-Retention-10yr-Audit`) | Scores velocity, duplicate claims, inception timing, repair outliers (`NFR-06-Fraud-Latency-300ms`); rules overlay guards Day-1 sparsity (`BIZ-S3`) |
| **Path 2 — Async Ring, GPU Unstructured DL & Training** | **Kafka** (`DocumentAttached`/`FNOLSupplemented`) → **ADLS Gen2** + **Quantized GPU-EP ORT (`CUDA`/`TensorRT`)** (`DAT-G2`) | Tokenized `subject_id`, blind-index graph links (`2–4` hops) & `.onnx` SHA-256 registry archive | Executes damage-photo CNNs, police/adjuster NLP, `FraudRingAlertRaised` & async consortium checks; `15–60m` `MEDIUM` cool-down (`JRN-04-Fraud-Escalation-SIU`) |

---

## 4. Kafka Topic Design, 10-Year Tiered Retention & GDPR Crypto-Shredding (`DAT-B5`, `DAT-S2`, `DAT-S5`, `DAT-G5`)

- **Topic Partitioning (`DAT-S2`, `00-specs/topic-registry.yaml`):** All business topics partition strictly by **`claim_id` / `fnol_id`** (`24` partitions on `claims.intake.fnol.v1`, `12` partitions on coverage/adjudication/ledger/fraud/partner, `6` partitions keyed by `subject_id` on `claims.privacy.erasure.v1`) rather than `market_id` alone, preventing CAT hot-partition bottlenecks in `MKT-02` (`NFR-02-Throughput-500-Concurrent`).
- **Continuous WORM Archival & Tiered 10-Year Retention (`DAT-B5`, `DAT-G5`, `ADR-001` / `ADR-004`):** Even though Kafka brokers retain hot topics for `14–30` days, Kafka Connect streams every message every `5–15` minutes (with nightly offset-to-object checksum reconciliation) into tiered storage:
  1. **Hot (`0–2 years`):** `5` PostgreSQL Flexible Servers (`<= 200ms` interactive queries & tail updates).
  2. **Cool (`2–5 years`):** **ADLS Gen2 Delta Lake / Parquet** (detached monthly partitions, ML feature backfills, Gold Data Products).
  3. **Cold Immutable Archive (`5–10+ years`):** **Azure Blob Storage `Archive` with time-based `WORM` lock** (`>= 3,650` days, `RA-GZRS`), preserving SHA-256 `raw_payload_hash` and encrypted payloads for `JRN-05-Litigation-Recovery` (`NFR-07-Retention-10yr-Audit`).
- **GDPR Crypto-Shredding (`DAT-S5`, `JRN-06-GDPR-Erasure-Retention`):** Envelope encryption via `1–6` HSM KEKs + `pg-privacy-dek-registry` (`4.90/5.00`, beating `3.95` Externalized PII Vault, `2.25` Compaction, `2.10` WORM Rewrite) guarantees DEK destruction permanently anonymizes `10-year` WORM and Delta records once `legal_hold_flag=false`, leaving non-PII `INDEMNITY`/`ALAE` accounting intact.

---

## 5. Data Mesh, Enterprise Data Office Boundary & Purview Lineage (`DAT-B3`, `DAT-G1`, `DAT-G3`)

Under ProtectYou's **Data Mesh** split (`00-specs/market-assumptions.md`), Claims squads do **not** construct a duplicate corporate data warehouse. Instead:
1. **Domain-Owned Data Products (`DAT-G1`):** Claims `Squad 2`, `Squad 3`, and `Squad 4` own Bronze (raw schema-validated Kafka events), Silver (conformed ACORD Parquet/Delta tables in `ADLS Gen2`), and **Gold Claims Domain Data Products** (`claims_stp_kpi_v1`, `claims_loss_triangle_indemnity_alae_v1`, `fraud_siu_outcomes_v1`) consumed by the **Enterprise Data Architecture Office (`Snowflake on Azure`)** via Snowpipe Streaming / Delta Sharing for corporate BI, Commissions, and actuarial reserving.
2. **End-to-End Lineage (`DAT-G3`):** **Microsoft Purview + OpenLineage** harvests metadata automatically from Kafka Schema Registry, `Kafka Connect`, `ADLS Gen2 Delta Lake`, and `Snowflake` Gold views—tagging PII vs. non-PII financial columns (`NFR-08-PII-Field-Encryption`) and tracing every `INDEMNITY`/`ALAE` metric back to `claim_event_stream` and `PolicyMaster` (`nfr_data_traceability.xlsx`).
