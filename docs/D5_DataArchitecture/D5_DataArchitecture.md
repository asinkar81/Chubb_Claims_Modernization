# D5 — Data Architecture (ProtectYou Insurance)

> `[WORKING DRAFT — Phase 1 Seed | Finalized in Phase 3B after ADR-001..ADR-007]`  
> Captures Phase 1 polyglot persistence, CAP theorem, Primary–Replica vs. CQRS, sharding, fraud pipeline, and retention seeds prior to Phase 3B/3C authoring.

---

## 1. Disciplined Polyglot Persistence & CAP Theorem Seeds (`ADR-004`)
- `[WORKING DRAFT — Store Matrix & CAP]`:
  - **Azure Database for PostgreSQL Flexible Server (isolated schemas per context):** Strict **`CP`** ACID for `claims-ledger` (`INDEMNITY`/`ALAE`/`ULAE_ALLOCATION`/`DEDUCTIBLE`/`SALVAGE_RECOVERY`/`SUBROGATION_RECOVERY`/`PAYMENT_VOIDED`), `claims-intake` (`idempotency_keys`, `outbox_events`, `policy_snapshots` bitemporal ODS), and `claims-adjudication` (`claim_event_stream` append-only audit log); `JSONB` supports staggered 24–72h FNOL payloads.
  - **Alternatives Evaluated in `ADR-004`:** **MongoDB (Atlas/Cosmos DB for MongoDB)** replica sets (`w:majority` + `secondaryPreferred`) and **Apache Cassandra** (`AP`, Last-Write-Wins—rejected for ACID financial claims/adjudication).
  - **Azure Cache for Redis Enterprise:** Sub-millisecond Online Feature Store (`NFR-06-Fraud-Latency-300ms <= 300ms`) + hot claim summary / bounded-TTL DEK cache (`NFR-03-Read-Latency-200ms <= 200ms`).
  - **Azure Blob Storage (Cool/Archive + WORM):** Unstructured evidence & 10-year immutable archives (`NFR-07-Retention-10yr-Audit`).
  - **ADLS Gen2 + Delta Lake Staging / Enterprise Data Platform (`Snowflake on Azure` or `Enterprise Fabric/Databricks`):** Claims lands immutable Kafka events to ADLS Gen2 Parquet/Delta (`2–5y` analytical staging + ML training extracts) and publishes **Data Mesh Claims Domain Data Products** (`DAT-G1`, `DAT-G2`) into the **Enterprise Data Architecture Office's** central warehouse (e.g., Snowflake on Azure via Snowpipe Streaming / Delta Sharing) rather than rebuilding a separate corporate EDW. Explicitly compare Azure-native Delta Lake vs. Enterprise Snowflake credit/egress trade-offs in `D5`.

---

## 2. Primary–Replica Read Offloading vs. Scoped CQRS & Sharding Keys (`ADR-004`)
- `[WORKING DRAFT — Primary–Replica vs. CQRS]`: Use **PostgreSQL Read Replicas** (no CQRS overhead) for same-shape single-context reads (`claims-intake`, `PolicySnapshot` bitemporal `valid_time`/`system_time` `tstzrange` + `btree_gist` `EXCLUDE USING GIST` ODS—avoiding dedicated `XTDB`/`IBM Db2`/MarkLogic engine sprawl for `~5–15 GB/yr`—fronted by `60s` bounded-TTL Redis hot cache invalidated on `PolicySnapshotUpdated`, achieving `< 25ms` lookups inside `NFR-03-Read-Latency-200ms`). Apply **CQRS (`claim_read_view`)** strictly in `claims-adjudication` because `PER-03-Claims-Adjuster` (`JRN-03-Adjuster-Adjudication`) requires a unified `<= 200ms` P95 projection folding event-sourced state with `PolicySnapshot`, `FraudScored`, `DamageEstimate`, and `ClaimLedger` summaries. Never use stale CQRS reads in `claims-ledger`.
- `[WORKING DRAFT — Sharding & Segregation]`: Logical `market_id` segregation via PostgreSQL declarative **range/hash partitioning (`market_id`, `submitted_month`, `claim_id`) + Row-Level Security (RLS)** vs. 6 separate DB clusters (`ADR-004`). Per `ADR-001`, Kafka high-volume topics partition by `claim_id` / `fnol_id` (`24` partitions on `claims.intake.fnol.v1`, `12` on downstream topics; `14–30d` hot broker retention + continuous `5–15 min` Kafka Connect streaming sink to `claim_event_stream`, `ADLS Gen2` Delta Lake, and `Blob WORM` with nightly offset-to-archive reconciliation for 10-year `NFR-07-Retention-10yr-Audit`).

---

## 3. Real-Time Fraud Pipeline, 10-Year Retention & Lineage (`ADR-001`, `ADR-004`, `ADR-005`)
- `[WORKING DRAFT — Dual-Path Fraud (NFR-06-Fraud-Latency-300ms)]`: Streaming feature hydration (`fraud-feature-stream-processor` → Redis) + offline ADLS/Delta Lake batch training + synchronous ML inference & rules overlay (`<= 300ms`, `280ms` CB fallback) + async deep-graph ring detection (`FraudRingAlertRaised`) & optional async 3rd-party consortium checks.
- `[WORKING DRAFT — 10-Yr Retention & GDPR in Kafka (NFR-07-Retention-10yr-Audit / NFR-08-PII-Field-Encryption)]`: Tiered retention (Hot DB `0–2y` → Cool Parquet `2–5y` → Blob Archive WORM `5–10y+`). Even though Kafka brokers expire topics after 14–30 days, continuous sinks archive events into 10-year immutable WORM/Delta Lake; **`1–6` Key Vault KEKs + `(subject_id, claim_id)` wrapped DEKs in `subject_dek_registry`** (re-wrapped on KEK rotation without rewriting WORM; compared against Externalized PII Vault in `ADR-004`) reconcile GDPR erasure (`SubjectErasureRequested` from AS-IS Enterprise Consent Hub) with WORM and non-PII `INDEMNITY`/`ALAE` ledgers. `raw_payload_hash` (`SHA-256`) + DEK-encrypted raw WORM archival preserve non-repudiation for tail litigation (`JRN-05-Litigation-Recovery`).
- `[WORKING DRAFT — Lineage & Data Mesh Boundary (Phase 3B/3C)]`: **Microsoft Purview + OpenLineage** (`DAT-G3`) spans both Claims Domain Data Products (Bronze/Silver event conformance + Gold Data Products owned by Claims `Squad 2/3/4`) and downstream consumption by the **Enterprise Data Architecture Office** (Snowflake/Corporate EDW), keeping streaming fraud pipelines (`Kafka` → `Redis`) owned by `Squad 4`. Artifacts: `00-specs/topic-registry.yaml`, `diagrams/src/domain-model-cardinality.mmd`, and `nfr_data_traceability.xlsx`.
