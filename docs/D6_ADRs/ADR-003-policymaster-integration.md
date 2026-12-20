# ADR-003: PolicyMaster Mainframe Integration, CDC Tooling (`IBM CDC` vs. `Debezium` vs. `Kafka Streams`) & Bitemporal `PolicySnapshot` ODS

- **Status:** Proposed *(Phase 2 Draft — Pending Human Review & `D7` Sign-Off)*
- **Date:** 2026-12-20
- **Priority:** `P0-Critical`
- **Impacted NFRs:** `NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`, `NFR-03-Read-Latency-200ms`, `NFR-05-Zero-Trust-Security`, `NFR-07-Retention-10yr-Audit`
- **Impacted Contexts:** `claims-intake`, `claims-adjudication`
- **Impacted Personas & Journeys:** `PER-01-Claimant`, `PER-02-Intake-Agent`, `PER-03-Claims-Adjuster`, `PER-07-Finance-Compliance-Regulator` | `JRN-01-STP-Claims-Intake`, `JRN-02-CAT-Storm-Intake`, `JRN-03-Adjuster-Adjudication`, `JRN-05-Litigation-Recovery`
- **Rubric Coverage:** `INT-S6`, `INT-G5`, `INT-G6`, `BIZ-G1`

---

## Context

`PolicyMaster` is ProtectYou's legacy COBOL mainframe system of record for policies, coverages, limits, endorsements, and Enterprise Billing grace-period status across **6 regional markets (`MKT-01`–`MKT-06`)**. Today `PolicyMaster` runs nightly batch ETL into `ClaimsCore`, creating up to **24 hours of coverage staleness** on same-day policy inceptions or mid-term endorsements. Simultaneously, `PolicyMaster` mainframe MIPS capacity is cost-constrained and experiences planned batch maintenance windows.

Calling `PolicyMaster` synchronously over ExpressRoute on every FNOL or read request would:
1. Violate **`NFR-01-Availability-99.9`** (`99.9%` claims intake availability) whenever mainframe batch windows or ExpressRoute jitter occur.
2. Overload z/OS MIPS and spike CPU licensing costs under **`NFR-02-Throughput-500-Concurrent`** (`500` concurrent CAT storm FNOL bursts + `5x` status-read amplification).
3. Breach **`NFR-03-Read-Latency-200ms`** (`<= 200ms` P95 at APIM, leaving only `80ms` for data lookup after gateway, mTLS, and service compute budgets).

Furthermore, P&C insurance compliance (`BIZ-G1`) mandates **Date-of-Loss bitemporal accuracy**: coverage, deductibles, and billing status MUST be verified against terms active on `LossEvent.date_of_loss` rather than the FNOL submission date or today's date, while preserving point-in-time auditability (`system_time`) if endorsements arrive retroactively after a claim opens.

---

## Decision

We lock four cohesive integration and data-projection decisions (`D3.1`–`D3.4`):

- **`D3.1` Event-Driven Hybrid Mainframe ACL & Circuit-Broken Fallback (`INT-S6`, `INT-G5`, `INT-G6`):**
  Adopt an **Event-Driven Anti-Corruption Layer (`policymaster-acl-service`, Squad 1)** decoupling `claims-intake` and `claims-adjudication` from `PolicyMaster` via an Azure-local **`PolicySnapshot` Operational Data Store (ODS)** backed by a strictly budgeted synchronous fallback:
  - **Normal & CAT Path (`~99.5%+` of traffic):** Coverage checks read exclusively from the Azure-local `PolicySnapshot` PostgreSQL ODS (plus Primary–Replica read offloading), executing zero mainframe ExpressRoute hops (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`).
  - **Same-Day Inception Fallback (`POLICY_NOT_FOUND_IN_SNAPSHOT`):** If an incoming `LossEvent` references a policy number absent from `PolicySnapshot` (or within a configurable CDC lag window since midnight batch/CDC watermark), `policymaster-acl-service` issues **at most one** CICS/IMS lookup over ExpressRoute protected by a `Resilience4j` **Circuit Breaker** (`500ms` socket timeout, opens for `30s` at `>= 50%` failure rate across `10` sliding calls) and a **token-bucket rate limiter (`<= 25 req/s` cap)** to protect mainframe MIPS during CAT bursts.
  - **Graceful Degradation on Circuit-Open:** Rather than failing FNOL intake (`HTTP 5xx`), `claims-intake` accepts the FNOL (`202 Accepted` + `COVERAGE_VERIFICATION_PENDING`), holds downstream STP payout (`JRN-01-STP-Claims-Intake`), and retries asynchronously until `PolicySnapshot` catches up or routes to `PER-03-Claims-Adjuster`.

- **`D3.2` Two-Stage CDC & Translation Tooling (`IBM CDC` vs. `Debezium` vs. `Kafka Streams`):**
  Separate mainframe log capture from EBCDIC-to-ACORD domain transformation:
  - **Stage 1 — Mainframe Capture (`Wave-1 ETL Bridge → Target IBM CDC / IIDR`):** `[ASSUMPTION: PolicyMaster stores policy/billing records on z/OS COBOL VSAM/IMS or Db2 for z/OS.]` Open-source **Debezium** supports distributed RDBMS engines (SQL Server 2016 — selected for `ClaimsCore` in `ADR-006` — and Db2 LUW), **not** native z/OS VSAM/IMS or Db2 for z/OS without paid mainframe log-reader middleware. Therefore, **Wave 1 (`MKT-01` pilot)** bridges via an **hourly/sub-daily delta + nightly ETL feed** (preventing mainframe CDC procurement from blocking Month 1–4 delivery), transitioning to **IBM CDC (`InfoSphere Data Replication / IIDR` for z/OS)** streaming near-real-time commits (`<= 1–5s` target lag) into Shared Enterprise Kafka (`ADR-001`) via mTLS over ExpressRoute.
  - **Stage 2 — Stream Translation (`Kafka Streams` inside `policymaster-acl-service`):** `policymaster-acl-service` runs **`Kafka Streams` (`Java 21`, `ADR-002`)** consuming raw mainframe change topics, decoding EBCDIC/packed-decimal (`COMP-3`) COBOL copybooks into canonical **ACORD** `Policy`, `Coverage`, and `BillingStatus` records, validating `SHA-256` `raw_payload_hash` (`ADR-001`), archiving raw encrypted payloads to Blob WORM, and fail-closing unparseable copybook layouts to a quarantine DLQ without silent truncation.

- **`D3.3` Bitemporal `PolicySnapshot` Data Model & Storage Engine Choice (`PRN-03`, `BIZ-G1`):**
  Store `PolicySnapshot` in `claims_intake` **Azure Database for PostgreSQL Flexible Server** (`policy_snapshots` partitioned by `market_id`) using native `tstzrange` + `btree_gist` `EXCLUDE USING GIST (policy_id WITH =, valid_time WITH &&, system_time WITH &&)` constraints—avoiding the operational cost of introducing a separate dedicated bitemporal DB engine for `[ASSUMPTION: ~3M–8M active policies producing ~10M–30M snapshot rows/year (~5–15 GB/year) at ~850,000 claims/year]`:
  - **`valid_time` (`effective_from`, `effective_to`):** Real-world interval during which policy coverages, limits, perils, deductibles, and Billing grace/delinquency flags were in force. Adjudication queries match `valid_time @> LossEvent.date_of_loss`.
  - **`system_time` (`recorded_from`, `recorded_to`):** Ingestion interval recording when ProtectYou learned of an endorsement or retroactive cancellation (`NFR-07-Retention-10yr-Audit`). Preserves deterministic SOX/litigation replay (`JRN-05-Litigation-Recovery`), while emitting `PolicyEndorsementRetroactivelyUpdated` whenever a late mainframe endorsement changes coverage for an already-open `Claim`.

- **`D3.4` Read-Path Architecture, Redis Hot Cache & Billing Coupling Boundary (`NFR-03-Read-Latency-200ms`):**
  Serve `GET /v1/policies/snapshots/{policy_id}` and coverage verification via **PostgreSQL Primary–Replica read offloading** (no separate CQRS projection needed for same-shape policy lookups, `PRN-05`) fronted by a **`60s` bounded-TTL Azure Cache for Redis** entry invalidated on `PolicySnapshotUpdated` CDC events—sustaining `< 25ms` P95 snapshot lookups within `NFR-03-Read-Latency-200ms`'s `80ms` data budget. Enterprise Billing delinquency and grace-period status are consumed via the `PolicySnapshot` feed (`market-assumptions.md`), prohibiting direct cross-database queries from claims microservices into AS-IS Billing.

---

## Alternatives Considered

### Table A — `PolicyMaster` Integration Pattern Options
| Option | Strengths | Concrete Rejection / Trade-Off Rationale |
| :--- | :--- | :--- |
| **1. Event-Driven Hybrid ACL (`Wave-1 Delta → IBM CDC IIDR + Kafka Streams → Bitemporal PolicySnapshot ODS + CB Fallback`) *(Selected)*** | Isolates mainframe MIPS from `500`-concurrent CAT bursts (`NFR-02-Throughput-500-Concurrent`); achieves `< 25ms` local reads (`NFR-03-Read-Latency-200ms`); satisfies `99.9%` intake availability (`NFR-01-Availability-99.9`); delivers full `valid_time`/`system_time` bitemporal auditability. | Accepts IBM IIDR licensing OpEx, z/OS systems-programmer dependency, Wave-1 interim freshness gap (`<= 1–24h` until IIDR activates), and `COVERAGE_VERIFICATION_PENDING` deferral when CB opens. |
| **2. Open-Source Debezium Direct Capture** | Zero CDC license fee (`Apache 2.0`) and aligns cleanly with `ClaimsCore` SQL Server 2016 (`ADR-006`). | Does **not** natively capture z/OS COBOL VSAM/IMS or Db2 for z/OS without proprietary mainframe log-reader adapters; attempting custom flat-file polling hacks risks silent missed updates and schema corruption. |
| **3. Synchronous ExpressRoute Gateway (`CICS`/`IMS` API on Every FNOL)** | Zero ODS staleness and zero duplicated snapshot storage in Azure. | Fails `NFR-02-Throughput-500-Concurrent` (`500` concurrent CAT calls spike mainframe MIPS costs and CICS thread pools), breaches `NFR-01-Availability-99.9` during batch windows, and breaks `NFR-03-Read-Latency-200ms` over WAN ExpressRoute hops. |
| **4. Pure Nightly Batch ETL Only (Status Quo)** | Zero new CDC licenses (`IIDR`), zero mainframe agent changes, minimal initial effort. | Leaves up to `24h` coverage and Billing delinquency staleness on every FNOL, causing invalid STP payouts on newly cancelled policies or false denials on same-day inceptions (`BIZ-G1`). |

### Table A.1 — Weighted Decision Matrix (MCDA — Mainframe Integration & CDC Strategy)
`[ASSUMPTION: Weighted 1–5 evaluation rubric (1 = Poor, 3 = Adequate, 5 = Strong) tailored specifically to mainframe legacy integration, MIPS isolation, z/OS source compatibility, and P&C bitemporal accuracy.]`

| Evaluation Criterion | Weight | Hybrid CDC ACL (`IIDR + Kafka Streams + ODS`) | Nightly Batch ETL Only | OSS Debezium Direct | Sync ExpressRoute (`CICS/IMS`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **1. Mainframe MIPS Protection & CAT-Burst Isolation (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`)** | **25%** | **5** (`1.25`) | **5** (`1.25`) | 4 (`1.00`) | 1 (`0.25`) |
| **2. Read Latency & Coverage Freshness (`NFR-03-Read-Latency-200ms`, `BIZ-G1`)** | **20%** | **5** (`1.00`) | 1 (`0.20`) | 4 (`0.80`) | 2 (`0.40`) |
| **3. Mainframe Source Compatibility (COBOL VSAM/IMS/Db2 z/OS & EBCDIC)** | **20%** | **5** (`1.00`) | 4 (`0.80`) | 1 (`0.20`) | 4 (`0.80`) |
| **4. Bitemporal Auditability & Billing Grace-Period Accuracy (`PRN-03`, SOX)** | **15%** | **5** (`0.75`) | 2 (`0.30`) | 4 (`0.60`) | 2 (`0.30`) |
| **5. Wave-1 Velocity & 18-Month Decoupling** | **10%** | 4 (`0.40`) | **5** (`0.50`) | 2 (`0.20`) | 4 (`0.40`) |
| **6. CDC Licensing OpEx & ExpressRoute / Z-Series Run Cost** | **10%** | 3 (`0.30`) | **5** (`0.50`) | 4 (`0.40`) | 2 (`0.20`) |
| **Weighted Total (`max 5.00`)** | **100%** | **4.70** | **3.55** | **3.20** | **2.35** |

### Table B — Sub-Decision Alternatives (`D3.2`–`D3.4`)
| Sub-Decision | Chosen Pattern | Rejected Alternative & Why Rejected |
| :--- | :--- | :--- |
| **`D3.2` Stream Translation** | `Kafka Streams` inside `policymaster-acl-service` | **Separate ETL Tooling (Azure Data Factory / Informatica):** Adds `>= 1–5 min` batch hops and splits copybook translation ownership away from `Squad 1` domain contracts. |
| **`D3.3` Bitemporal Storage Engine** | PostgreSQL `tstzrange` + `btree_gist` | **Single Current-State Row Overwrite:** Destroys Date-of-Loss terms. **Dedicated Bitemporal DB (`XTDB` / `IBM Db2 LUW` / `Azure SQL` / `MarkLogic`):** Unjustified licensing/ops sprawl for `~5–15 GB/yr` (see `Table B.1`). |
| **`D3.4` ODS Read Strategy** | PostgreSQL Read Replica + `60s` Redis Hot Cache | **Dedicated Elasticsearch / CQRS Projector:** Policy snapshots share a flat query shape by `(policy_id, date_of_loss)`, so a separate CQRS projection adds duplicate sync complexity without value (`PRN-05`). |

### Table B.1 — Bitemporal Storage Engine Comparison (`D3.3`: PostgreSQL vs. Dedicated Bitemporal Databases)
| Storage Option | Native Bitemporal Capability | Why Selected or Rejected for ProtectYou (`ADR-003`) |
| :--- | :--- | :--- |
| **PostgreSQL `tstzrange` + `btree_gist` *(Selected)*** | Storage-enforced `EXCLUDE USING GIST` non-overlapping `(valid_time, system_time)` ranges + ACID SQL/`JSONB`. | Consolidates `PolicySnapshot` inside `claims_intake` managed PaaS (`NFR-04-DR-RTO4h-RPO1h`, RLS, Entra ID) with zero 4th-DB ops overhead. **Trade-off:** Requires explicit `tstzrange` conventions rather than SQL:2011 syntax sugar. |
| **XTDB *(Dedicated Immutable Bitemporal DB)*** | Purpose-built native `(valid_time, system_time)` across every transaction. | No native Azure PaaS (requires self-hosting on AKS + Kafka/Blob), niche Clojure/Datalog ops burden for `60` Java/Python engineers, and extra DR complexity. |
| **IBM Db2 LUW *(Native SQL:2011 Bitemporal)*** | Built-in `BUSINESS_TIME` + `SYSTEM_TIME` (`FOR PORTION OF`). | Heavy commercial license OpEx, proprietary DBA skills, and violates open-standard cloud portability (`PRN-10`). |
| **Azure SQL Database / SQL Server** | Built-in SQL:2011 `SYSTEM_VERSIONED` (`system_time`) temporal tables. | Native syntax handles `system_time` only (`valid_time` still requires manual constraints/triggers), while adding a separate RDBMS engine alongside PostgreSQL. |
| **MarkLogic** | Native bitemporal XML/JSON collections. | Disproportionate enterprise licensing and specialized operational overhead for `~10–30M` rows/year. |

---

## Consequences & Trade-Offs (1:1 Mapped to Decisions)

| Decision | Positive Outcomes & NFRs Satisfied | Accepted Negative Consequence / Cost / Penalty | Mitigation Control |
| :--- | :--- | :--- | :--- |
| **`D3.1` Hybrid ACL + CB Fallback** | Protects `NFR-01-Availability-99.9` & `NFR-02-Throughput-500-Concurrent` (`0` normal mainframe hops) while covering same-day policy inceptions (`PER-01-Claimant`, `PER-02-Intake-Agent`). | Under mainframe outage or CAT surge exceeding `25 req/s` fallback cap, new same-day policies temporarily defer STP (`COVERAGE_VERIFICATION_PENDING`), delaying instant payout. | Async retry worker reconciles pending claims once `PolicySnapshot` syncs or CB half-opens; `claims-intake` never rejects FNOL (`202 Accepted`). |
| **`D3.2` Wave-1 Bridge → `IBM IIDR` + `Kafka Streams`** | Eliminates Debezium z/OS compatibility risk, shields downstream contexts from COBOL copybook/`COMP-3` changes, and unblocks Wave-1 `MKT-01` delivery before IIDR rollout completes. | Dual delivery cost (`IIDR` mainframe licensing + Wave-1 delta bridge) and copybook schema changes still require coordinated test fixtures with the mainframe team. | Pin copybook versions in `contracts-and-gitops`; quarantine copybook mismatches to DLQ with `raw_payload_hash` and replay after mapping patch (`ADR-001`). |
| **`D3.3` Bitemporal `PolicySnapshot`** | Guarantees exact `LossEvent.date_of_loss` verification (`PRN-03`) and immutable SOX/litigation replay (`NFR-07-Retention-10yr-Audit`) even after retroactive endorsements. | Larger PostgreSQL index footprint (`tstzrange` GiST indexes) and extra handler logic when retroactive endorsements contradict an already-triaged claim. | Partition `policy_snapshots` by `market_id`, auto-emit `PolicyEndorsementRetroactivelyUpdated` to `claims-adjudication` for adjuster review. |
| **`D3.4` Replica + `60s` Redis Cache** | Delivers `< 25ms` lookup inside `NFR-03-Read-Latency-200ms` (`80ms` data budget) and keeps Billing coupled strictly inside `PolicySnapshot`. | Up to `60s` worst-case Redis staleness if a `PolicySnapshotUpdated` invalidation event lags, plus replica lag monitoring responsibility. | Publish CDC invalidation immediately on `PolicySnapshotUpdated`; bypass Redis for `COVERAGE_VERIFICATION_PENDING` fallback verification and `PER-03-Claims-Adjuster` denials. |

---

## Resulting Architecture Principles & Guidelines *(Graduated to `D1_ArchitectureOverview`)*

1. **`PRN-03` Bitemporal Date-of-Loss Coverage Verification *(Refined)*:** `PolicySnapshot` ODS MUST persist both `valid_time` (`LossEvent.date_of_loss` match) and `system_time` (SOX/litigation replay), emit `PolicyEndorsementRetroactivelyUpdated` on retroactive changes, and isolate mainframe MIPS behind `<= 25 req/s` circuit-broken ExpressRoute fallbacks.
2. **`PRN-12` Purpose-Fit CDC Selection (`Mainframe z/OS vs. Distributed RDBMS`) *(New)*:** Select CDC tooling strictly by source engine capabilities—**IBM CDC (`IIDR`)** for z/OS COBOL VSAM/IMS/Db2-for-z/OS (`PolicyMaster`, `ADR-003`) vs. **Debezium** for distributed SQL Server 2016 (`ClaimsCore`, `ADR-006`)—always decoupled behind an `ACL` + `Kafka` stream translator (`Kafka Streams`).

---

## Architectural Fitness Functions (`APP-G4`, `INT-G5`, `INT-G6`)

| Fitness Function | Execution Stage | Pass/Fail Gate |
| :--- | :--- | :--- |
| **1. Bitemporal Date-of-Loss & Retroactive Endorsement Test** | CI Integration (`policymaster-acl-service`) | Automated test suite fails PR if querying a past `LossEvent.date_of_loss` returns post-loss endorsement terms instead of point-in-time `valid_time`/`system_time` coverage. |
| **2. Copybook Round-Trip & Zero-Truncation Parity** | CI Contract Gate (`contracts-and-gitops`) | Fails build if `COMP-3`/EBCDIC-to-ACORD translation alters monetary precision (`INDEMNITY`/`DEDUCTIBLE`) or fails to preserve `raw_payload_hash`. |
| **3. Mainframe Blackout & Fallback Rate-Limit Chaos Drill** | Pre-Prod / GameDay (`k6` + Toxiproxy) | Under simulated ExpressRoute blackout + `500` concurrent FNOLs, `POST /v1/claims/fnol` maintains `>= 99.9%` `202 Accepted`, fallback calls stay `<= 25 req/s`, and `GET /v1/policies/snapshots/*` stays `<= 200ms` P95 (`NFR-03-Read-Latency-200ms`). |
| **4. CDC Replication Lag & Snapshot Completeness SLI** | Continuous (Azure Managed Prometheus) | Alerts PagerDuty (`Squad 1`) if `IBM IIDR` → `PolicySnapshot` lag exceeds `60s` (`Wave 2+`) or nightly Wave-1 control-total count diverges from `PolicyMaster` active policy count. |

---

## Revisit When

1. **`PolicyMaster` Platform Migration:** ProtectYou replaces or migrates `PolicyMaster` off z/OS onto an Azure RDBMS/SaaS policy admin core → retire `IBM IIDR` and re-point `policymaster-acl-service` to native Kafka/Debezium events with zero changes to downstream `claims-adjudication`.
2. **Mainframe CDC Delay Beyond Wave 1:** Mainframe `IBM IIDR` procurement/deployment slips past **Month 6** (`Wave 2` high-CAT `MKT-02`) → evaluate temporary CICS event-trigger MQ bridge or more frequent `15-min` incremental delta extracts to keep `COVERAGE_VERIFICATION_PENDING` deferral `< 1%`.
3. **Excessive ExpressRoute Fallback Rate:** `POLICY_NOT_FOUND_IN_SNAPSHOT` fallback triggers on `> 2%` of daily FNOL volume after IIDR activation → expand real-time Billing delinquency CDC tables into `IIDR` scope and tighten Redis invalidation SLAs.
4. **High-Volume Retroactive Endorsement Contention:** Retroactive policy changes conflict with `> 5%` of open claims → add automated STP pause rules before payout settlement (`24h` settlement cool-down window on freshly bound policies `<= 48h` old).
5. **Extreme Bitemporal Write Amplification:** If scope expands beyond claims into full policy-admin underwriting history generating `> 100M` bitemporal policy mutations/year where `btree_gist` index maintenance degrades writes → evaluate offloading historical immutable temporal queries to a dedicated bitemporal store (`XTDB` or partitioned append-only Parquet/Iceberg time-travel).
