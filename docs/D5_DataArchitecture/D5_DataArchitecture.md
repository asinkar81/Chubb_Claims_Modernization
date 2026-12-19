# D5 — Data Architecture (ProtectYou Insurance)

> `[WORKING DRAFT — Phase 1 Seed | Finalized in Phase 3B after ADR-001..ADR-007]`  
> Captures Phase 1 polyglot persistence, CAP theorem, Primary–Replica vs. CQRS, sharding, fraud pipeline, and retention seeds prior to Phase 3B/3C authoring.

---

## 1. Disciplined Polyglot Persistence & CAP Theorem Seeds (`ADR-004`)
- `[WORKING DRAFT — Store Matrix & CAP]`:
  - **Azure Database for PostgreSQL Flexible Server (isolated schemas per context):** Strict **`CP`** ACID for `claims-ledger` (`INDEMNITY`/`ALAE`/`ULAE_ALLOCATION`/`DEDUCTIBLE`/`SALVAGE_RECOVERY`/`SUBROGATION_RECOVERY`/`PAYMENT_VOIDED`), `claims-intake` (`idempotency_keys`, `outbox_events`, `policy_snapshots` bitemporal ODS), and `claims-adjudication` (`claim_event_stream` append-only audit log); `JSONB` supports staggered 24–72h FNOL payloads.
  - **Alternatives Evaluated in `ADR-004`:** **MongoDB (Atlas/Cosmos DB for MongoDB)** replica sets (`w:majority` + `secondaryPreferred`) and **Apache Cassandra** (`AP`, Last-Write-Wins—rejected for ACID financial claims/adjudication).
  - **Azure Cache for Redis Enterprise:** Sub-millisecond Online Feature Store (`NFR-06 <= 300ms`) + hot claim summary / bounded-TTL DEK cache (`NFR-03 <= 200ms`).
  - **Azure Blob Storage (Cool/Archive + WORM):** Unstructured evidence & 10-year immutable archives (`NFR-07`).
  - **ADLS Gen2 + Delta Lake (Medallion Lakehouse):** Offline ML training, ring scans, and Corporate EDW downstream Gold data products (`DAT-G1`, `DAT-G2`).

---

## 2. Primary–Replica Read Offloading vs. Scoped CQRS & Sharding Keys (`ADR-004`)
- `[WORKING DRAFT — Primary–Replica vs. CQRS]`: Use **PostgreSQL Read Replicas** (no CQRS overhead) for same-shape single-context reads (`claims-intake`, `PolicySnapshot` ODS). Apply **CQRS (`claim_read_view`)** strictly in `claims-adjudication` because `PER-03-Claims-Adjuster` (`JRN-03-Adjuster-Adjudication`) requires a unified `<= 200ms` P95 projection folding event-sourced state with `PolicySnapshot`, `FraudScored`, `DamageEstimate`, and `ClaimLedger` summaries. Never use stale CQRS reads in `claims-ledger`.
- `[WORKING DRAFT — Sharding & Segregation]`: Logical `market_id` segregation via PostgreSQL declarative **range/hash partitioning (`market_id`, `submitted_month`, `claim_id`) + Row-Level Security (RLS)** vs. 6 separate DB clusters (`ADR-004`). Kafka high-volume topics partition by `claim_id` / `fnol_id` (not `market_id` alone) to prevent 6-partition CAT bottlenecks.

---

## 3. Real-Time Fraud Pipeline, 10-Year Retention & Lineage (`ADR-001`, `ADR-004`, `ADR-005`)
- `[WORKING DRAFT — Dual-Path Fraud (NFR-06)]`: Streaming feature hydration (`fraud-feature-stream-processor` → Redis) + offline ADLS/Delta Lake batch training + synchronous ML inference & rules overlay (`<= 300ms`, `280ms` CB fallback) + async deep-graph ring detection (`FraudRingAlertRaised`) & optional async 3rd-party consortium checks.
- `[WORKING DRAFT — 10-Yr Retention & GDPR in Kafka (NFR-07/08)]`: Tiered retention (Hot DB `0–2y` → Cool Parquet `2–5y` → Blob Archive WORM `5–10y+`); Crypto-Shredding reconciles GDPR erasure (`JRN-06-GDPR-Erasure-Retention`) with immutable Kafka/WORM logs and non-PII `INDEMNITY`/`ALAE` ledger rows.
- `[WORKING DRAFT — Lineage & Artifacts (Phase 3B/3C)]`: **Microsoft Purview + OpenLineage** (`DAT-G3`), `00-specs/topic-registry.yaml`, `diagrams/src/domain-model-cardinality.mmd`, and `nfr_data_traceability.xlsx`.
