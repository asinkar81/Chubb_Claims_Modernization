# ADR-006: Strangler-Fig Migration, Pilot Scope & 6-Market 18-Month Rollout Strategy

- **Status:** Accepted *(Phase 2 Human Sign-Off Complete — 2026-12-21)*
- **Date:** 2026-12-21
- **Priority:** `P0-Critical`
- **Impacted NFRs:** `NFR-01-Availability-99.9`, `NFR-03-Read-Latency-200ms`, `NFR-04-DR-RTO4h-RPO1h`, `NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`
- **Impacted Contexts:** `claims-intake`, `claims-adjudication`, `claims-ledger`, `partner-ecosystem`
- **Impacted Personas & Journeys:** `PER-01-Claimant`, `PER-02-Intake-Agent`, `PER-03-Claims-Adjuster`, `PER-05-Repairer-Surveyor`, `PER-07-Finance-Compliance-Regulator` | `JRN-01-STP-Claims-Intake`, `JRN-02-CAT-Storm-Intake`, `JRN-03-Adjuster-Adjudication`, `JRN-05-Litigation-Recovery`
- **Rubric Coverage:** `APP-B3`, `APP-S5`, `APP-G5`, `BIZ-G3`

---

## Context

ProtectYou must migrate **~850,000 Motor and Property claims/year** off the 2009 Java EE `ClaimsCore` platform (SQL Server 2016), Legacy API-less DMS, and legacy SFTP partner drops across **6 regional markets (`MKT-01`–`MKT-06`)** within a fixed **18-month horizon** using **60 engineers across 4 squads** on a fortnightly release cadence.

Migration strategy must prevent three systemic failure modes:
1. **Big-Bang Cutover Failure:** Holding all value until Month 18 leaves `PolicyMaster`, DMS, SFTP partners, and `500`-concurrent CAT scaling unvalidated in production until full-estate cutover.
2. **Simultaneous 6-Market Blast Radius:** Rolling out across all `6` regional statutory/language/partner ecosystems (`MKT-01`–`MKT-06`) simultaneously multiplies regulatory reporting and Legacy SFTP failure exposure (`BIZ-G3`).
3. **Open-Claim Mid-Flight Ledger Corruption:** Bulk-migrating partially settled open claims mid-adjudication risks splitting reserves, `INDEMNITY`, and `ALAE` totals across `ClaimsCore` SQL Server and `pg-claims-ledger`, violating SOX ITGC completeness (**IPE**) and `NFR-07-Retention-10yr-Audit`.

---

## Decision

We lock four cohesive migration and coexistence decisions (`D6.1`–`D6.4`):

- **`D6.1` Strangler-Fig Architecture & Phased Market-by-Market Rollout (`APP-B3`, `BIZ-G3`):**
  Reject both Month-18 Big-Bang cutover and All-6-Markets Simultaneous Canary rollout. Execute incremental **Strangler-Fig routing at Azure APIM** segmented **Market-by-Market and Journey-First**:
  - **Months 1–4 (Backbone & Dark-Launch Shadow):** Stand up Hub-Spoke/AKS/Kafka foundation (`ADR-001`, `ADR-007`), `PolicySnapshot` Wave-1 ETL bridge (`ADR-003`), and shadow ingestion parity tests (comparing `ClaimsCore` vs. Azure target-platform calculations with zero customer traffic).
  - **Months 5–6 (`Wave 1 Pilot — MKT-01` Motor STP New FNOLs):** Route `MKT-01` (~14% volume, low-moderate CAT, mature repairer APIs per [market-assumptions.md](file:///Users/ashutoshsinkar/Chubb_Claims_Modernization/00-specs/market-assumptions.md#L14)) **new Motor STP FNOLs** (`JRN-01-STP-Claims-Intake`) to the new platform while Property and complex claims remain in `ClaimsCore`; expand `MKT-01` full LOB by Month 7.
  - **Months 8–10 (`Wave 2 — MKT-02` CAT Stress Validation):** Activate `IBM IIDR` (`ADR-003`) before cutting over `MKT-02` (~25% volume, coastal CAT storm market), validating `NFR-02-Throughput-500-Concurrent` in production.
  - **Months 11–16 (`Waves 3–6 — MKT-03`, `MKT-04`, `MKT-05`, `MKT-06`):** Cut over one market per `6`–`8` week release wave (`MKT-03` 24h ack/tax split, `MKT-04` heavy legal `ALAE`/`SUBROGATION_RECOVERY`, `MKT-05` phased SFTP-to-REST partner cutover via `partner-gateway-acl-service`, `MKT-06` scoped privacy partitions).
  - **Months 17–18 (Legacy Drain, Final Tail Sweep & Sunset):** Lock `ClaimsCore` read-only, archive historical records for `10-year` compliance, and **decommission `claimscore-strangler-acl` (`11 -> 10` deployable units per `ADR-002`)**.

- **`D6.2` New-FNOL-First Cutover & Natural Open-Claim Drain (`APP-S5`):**
  For every market wave cutover, route **only newly submitted FNOLs (`FNOLSubmitted`)** to the modernized platform. Existing open claims already inside `ClaimsCore` **drain naturally** in `ClaimsCore` through closure (majority Motor claims settle within `60`–`120` days). Only rare long-tail open litigation/bodily-injury claims still active at **Month 17** undergo a controlled, human-audited SOX batch extraction into `pg-claims-adjudication` / `pg-claims-ledger` (`JRN-05-Litigation-Recovery`). Rejects risky day-one bulk conversion of in-flight reserves.

- **`D6.3` Transitional Strangler ACLs (`Debezium` SQL Server 2016 + Legacy DMS) vs. Long-Lived `PolicyMaster` ACL (`ADR-003`):**
  Distinguish explicitly between **temporary migration coexistence bridges** owned by `ADR-006` and **long-lived enterprise ACLs** retained post-Month `18`:
  - **Long-Lived `PolicyMaster` ACL (`policymaster-acl-service`, `Squad 1` — Governed by `ADR-003`, Retained Post-Month `18`):** Because COBOL `PolicyMaster` stays AS-IS outside replacement scope, `policymaster-acl-service` (Wave-1 incremental delta → Wave-2 **`IBM CDC / IIDR`** + `Kafka Streams` → bitemporal `PolicySnapshot` ODS + `<= 25 req/s` ExpressRoute CB fallback) remains active permanently after `ClaimsCore` shuts down.
  - **Transitional `ClaimsCore` Strangler ACL (`claimscore-strangler-acl`, `Squad 1` — `18`-Month Lifespan Only):** Runs **open-source Debezium for SQL Server 2016 CDC** (`PRN-12`, unlike `PolicyMaster` z/OS which requires `IBM IIDR` in `ADR-003`) to mirror legacy-drained open claims and keep `claim_read_view` consistent during Waves `1`–`6`, before retiring cleanly at Month `18` (`11 -> 10` units).
  - **Echo Suppression:** Every mirrored write/event carries `(origin_system, correlation_id, source_tx_seq)`. Events stamped `origin_system=MODERN_CLAIMS` synced back to `ClaimsCore` for Wave-1 rollback readiness are explicitly ignored when echoed back through Debezium SQL Server CDC, preventing infinite update loops.
  - **Legacy DMS Coexistence:** `document-service` (`Squad 1`) reads historical attachments via the Legacy DMS read-through adapter for legacy claims while writing `100%` of new claim photos/evidence directly to **Azure Blob Storage (`WORM`)** (`NFR-07-Retention-10yr-Audit`).

- **`D6.4` SOX Migration Completeness (`IPE`) & `< 15 min` Rollback Gates (`APP-S5`, `APP-G5`, `SEC-S5`):**
  Enforce automated daily SOX Information Produced by Entity (**IPE**) control-total jobs in `claims-ledger` (`sox_reconciliation_batches`) verifying `0` discrepancy (`$0.00` minor-unit tolerance) across `RESERVE_SET`, `RESERVE_ADJUSTED`, `INDEMNITY`, `ALAE`, `DEDUCTIBLE`, `SALVAGE_RECOVERY`, and `SUBROGATION_RECOVERY` between `ClaimsCore` and `pg-claims-ledger`.
  - **Wave Go/No-Go Thresholds (`APP-G5`):** Promotion requires `(1)` `>= 99.9%` intake availability (`NFR-01-Availability-99.9`), `(2)` `<= 200ms` P95 read (`NFR-03-Read-Latency-200ms`), `(3)` `500`-concurrent `k6` CAT pass, `(4)` Debezium lag `< 60s`, `(5)` `0` cross-market RLS leaks, and `(6)` `0` SOX IPE variance over `7` consecutive shadow days.
  - **Instant APIM Rollback (`< 15 min`):** During the first `14` days of a wave, if HTTP 5xx exceeds `1%` for `5` consecutive minutes or SOX reconciliation drifts, Ops flips the Azure APIM `market_id` routing flag back to `ClaimsCore` (`< 15 min` cutback) with zero lost Wave-1 claims because `claimscore-strangler-acl` continuously mirrors new Wave-1 state into `ClaimsCore` during the pilot window.

---

## Alternatives Considered

### Table A — Enterprise Migration Strategy Options
| Option | Strengths | Concrete Rejection / Trade-Off Rationale |
| :--- | :--- | :--- |
| **1. Strangler-Fig + Market-by-Market Waves + New-FNOL-First Natural Drain *(Selected)*** | Delivers measurable business value in Month 5–6 (`MKT-01`); bounds regulatory/partner blast radius to one market at a time (`BIZ-G3`); avoids mid-flight financial reserve corruption; enables `< 15 min` APIM cutback. | Requires `18`-month dual-run infrastructure + `claimscore-strangler-acl` Debezium echo-suppression maintenance and delays `ClaimsCore` license decommissioning until Month 18. |
| **2. Simultaneous 6-Market Policy-Tranche Canary + Bulk Open-Claim Migration** | Exercises all 6 markets' edge cases early across small policy tranches. | Forces `6` local statutory reporting rules, `6` partner SFTP transitions (`MKT-05`), and complex in-flight `INDEMNITY`/`ALAE` open-claim ledger conversions on Day 1—ballooning SOX IPE error risk across `4` squads. |
| **3. Month-18 Big-Bang Cutover (All 6 Markets & All Claims at Once)** | Zero `claimscore-strangler-acl` bidirectional sync code and zero dual-run coexistence. | Unacceptable `18`-month delivery risk: first real production validation of `500`-concurrent CAT intake, `PolicyMaster` CDC, SFTP partners, and adjuster workflows happens all on one weekend with no safe rollback path. |

### Table A.1 — Weighted Decision Matrix (MCDA — Migration & Rollout Strategy)
`[ASSUMPTION: Weighted 1–5 evaluation rubric (1 = Poor, 3 = Adequate, 5 = Strong) tailored specifically to migration financial integrity, multi-market regulatory blast radius, rollback safety, and 18-month delivery cadence.]`

| Evaluation Criterion | Weight | Strangler-Fig + Market Waves + Natural Drain | 6-Market Canary + Bulk Open Migration | Month-18 Big-Bang Cutover |
| :--- | :---: | :---: | :---: | :---: |
| **1. SOX Ledger & Open-Claim Integrity (`IPE` Zero Variance, `NFR-07-Retention-10yr-Audit`)** | **25%** | **5** (`1.25`) | 2 (`0.50`) | 1 (`0.25`) |
| **2. 6-Market Regulatory & Partner Blast-Radius Containment (`BIZ-G3`)** | **20%** | **5** (`1.00`) | 2 (`0.40`) | 1 (`0.20`) |
| **3. Rollback Speed (`< 15 min`) & Availability Safety (`APP-S5`, `NFR-01-Availability-99.9`)** | **20%** | **5** (`1.00`) | 3 (`0.60`) | 1 (`0.20`) |
| **4. 18-Month Fortnightly Cadence Fit (`60` Engineers / `4` Squads)** | **15%** | **5** (`0.75`) | 3 (`0.45`) | 2 (`0.30`) |
| **5. Legacy SFTP (`70%`) & API-less DMS Transition Realism** | **10%** | **5** (`0.50`) | 2 (`0.20`) | 2 (`0.20`) |
| **6. Coexistence ACL Build & Dual-Run Infrastructure FinOps Cost** | **10%** | 3 (`0.30`) | 3 (`0.30`) | **5** (`0.50`) |
| **Weighted Total (`max 5.00`)** | **100%** | **4.80** | **2.45** | **1.65** |

### Table B — Sub-Decision Alternatives (`D6.2`–`D6.4`)
| Sub-Decision | Chosen Pattern | Rejected Alternative & Why Rejected |
| :--- | :--- | :--- |
| **`D6.2` Open Claims Handling** | Natural Drain in `ClaimsCore` (+ Month-17 tail cutover) | **Day-1 Bulk In-Flight Migration:** Converting partial reserve adjustments, pending partner cheques, and unclosed subrogation workflows mid-lifecycle causes high SOX reconciliation mismatch rates. |
| **`D6.3` `ClaimsCore` Sync Mechanism** | OSS Debezium SQL Server 2016 CDC + `origin_system` Echo Suppression | **Trigger-Based Polling Tables on SQL Server 2016:** Adds synchronous write-lock overhead on `ClaimsCore`'s already constrained `< 120` concurrent SQL Server engine (`market-assumptions.md`). |
| **`D6.4` Traffic Cutover Control** | Azure APIM `market_id` + LOB Routing Flag | **DNS / BGP Whole-Estate Cutover:** Cannot selectively pilot `MKT-01` Motor STP (`JRN-01-STP-Claims-Intake`) or roll back one market in `< 15 min` without disturbing healthy markets. |

---

## Consequences & Trade-Offs (1:1 Mapped to Decisions)

| Decision | Positive Outcomes & NFRs Satisfied | Accepted Negative Consequence / Cost / Penalty | Mitigation Control |
| :--- | :--- | :--- | :--- |
| **`D6.1` Market-by-Market Waves (`MKT-01`..`MKT-06`)** | Delivers `MKT-01` STP in Month 5–6, limits regulatory/partner risk to 1 market per wave (`BIZ-G3`), and confirms `NFR-02-Throughput-500-Concurrent` before `MKT-02`. | Total legacy retirement takes full `18` months; during Waves 1–5, `PER-03-Claims-Adjuster` handling multi-market claims work across legacy UI + new Azure workbench. | Unified CQRS `claim_read_view` aggregates Debezium-mirrored `ClaimsCore` summaries so adjusters gain a single read-only search pane during coexistence. |
| **`D6.2` Natural Open-Claim Drain** | Eliminates risky mid-flight `INDEMNITY`/`ALAE` ledger migration and preserves exact SOX `IPE` integrity (`NFR-07-Retention-10yr-Audit`). | A small tail (`< 3–5%`) of complex multi-year bodily-injury claims (`JRN-05-Litigation-Recovery`) stays open past Month 16. | Scheduled Month-17 SOX-audited batch migration extracts remaining long-tail open claims cleanly once steady-state new FNOL load is `100%` on Azure. |
| **`D6.3` `Debezium` + Echo Suppression** | Zero application locks added to legacy `ClaimsCore` SQL Server 2016 and prevents infinite CDC update ping-pong. | Requires SQL Server Agent / CDC log retention tuning on legacy DB and strict header discipline across `claimscore-strangler-acl`. | Automated integration chaos test injecting simulated mirrored round-trips in staging; scheduled Month-18 sunset removes `claimscore-strangler-acl` permanently (`ADR-002`). |
| **`D6.4` SOX IPE & `< 15 min` Rollback** | Gives Finance/Regulators (`PER-07-Finance-Compliance-Regulator`) mathematical `$0.00` variance assurance and fast cutback during `Wave 1`–`6`. | Pilot-window rollback readiness requires dual-writing new Wave-1 claims back into `ClaimsCore` for the `14`-day hypercare window per market. | Time-box reverse `ClaimsCore` sync strictly to the `14`-day market hypercare window (`APIM` switch locks forward once `7`-day stability & SOX gates clear). |

---

## Resulting Architecture Principles & Guidelines *(Graduated to `D1_ArchitectureOverview`)*

1. **`PRN-15` Incremental Strangler-Fig Coexistence & Natural Drain *(New)*:** Legacy `ClaimsCore` retirement MUST proceed via market-by-market APIM waves (`MKT-01` Motor STP pilot first), natural drain of in-flight legacy claims, `Debezium` SQL Server CDC with `origin_system` echo suppression, and `$0.00`-tolerance SOX `IPE` Go/No-Go gates—never bulk open-claim conversion or big-bang cutover.

---

## Architectural Fitness Functions (`APP-G4`, `APP-S5`, `APP-G5`)

| Fitness Function | Execution Stage | Pass/Fail Gate |
| :--- | :--- | :--- |
| **1. Echo-Suppression Loop & Idempotency Test** | CI Integration (`claimscore-strangler-acl`) | Writing a `MODERN_CLAIMS` event mirrored to staging SQL Server CDC MUST produce `0` re-ingested duplicate Kafka events on `claims.*`. |
| **2. Daily SOX `IPE` Control-Total Gate** | Automated Daily Batch + Pre-Wave Gate | Compares transaction count and `INDEMNITY`/`ALAE`/`RESERVE_SET` minor-unit sums across `ClaimsCore` and `pg-claims-ledger`; fails promotion on any non-zero variance. |
| **3. Rollback & Cutback Latency Drill** | Pre-Wave GameDay (`Staging`/`Pre-Prod`) | Toggling APIM `market_id` routing flag restores `100%` `ClaimsCore` routing within `<= 15 min` with `0` dropped in-flight HTTP `POST /v1/claims/fnol` requests. |

---

## Revisit When

1. **Partner SFTP Readiness Lag (`MKT-05`):** Repairer API onboarding in `MKT-05` slips behind schedule at Month 12 → allow `MKT-05` cutover to proceed cleanly using `partner-gateway-acl-service`'s permanent SFTP-to-ACORD bridge rather than holding back `ClaimsCore` retirement.
2. **Wave-1 Rollback Triggered:** `MKT-01` experiences `> 1%` HTTP 5xx or `PolicySnapshot` staleness mismatch `> 0.5%` → pause `MKT-02` by `1` sprint (`2` weeks), inspect root cause via `D7`, and re-pass the `7`-day shadow Go/No-Go gate before resuming.
3. **Long-Tail Claims Above Forecast at Month 16:** Open `ClaimsCore` inventory exceeds `10,000` claims at Month 16 → execute `2` staggered pre-Month-18 SOX batch extractions rather than a single Month-17 sweep.
