# ADR-002: Bounded Context Decomposition (Macro vs. Micro vs. Right-Sized), Repo Topology, Saga Pattern & Core Tech Stack

- **Status:** Accepted *(Phase 2 Human Sign-Off Complete — 2026-12-20)*
- **Date:** 2026-12-20
- **Priority:** `P0-Critical`
- **Impacted NFRs:** `NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`, `NFR-03-Read-Latency-200ms`, `NFR-05-Zero-Trust-Security`, `NFR-06-Fraud-Latency-300ms`
- **Impacted Contexts:** `claims-intake`, `claims-adjudication`, `claims-ledger`, `fraud-intelligence`, `partner-ecosystem`
- **Impacted Personas & Journeys:** `PER-01-Claimant` .. `PER-07-Finance-Compliance-Regulator` | `JRN-01-STP-Claims-Intake` .. `JRN-06-GDPR-Erasure-Retention`
- **Rubric Coverage:** `APP-B1`, `APP-S1`, `APP-S2`, `APP-S4`, `APP-G1`, `APP-G4`, `INT-G3`, `BIZ-G1`

---

## Context

ProtectYou Insurance must decompose its monolithic 2009 Java EE `ClaimsCore` platform (SQL Server 2016) into a **microservices-based Azure architecture** within **18 months** while processing **~850,000 Motor and Property claims/year** across **6 regional markets (`MKT-01`–`MKT-06`)**. The engineering organization consists of **60 engineers organized into 4 Spotify squads (~15 engineers/squad)** releasing on a **fortnightly cadence**.

Decomposition faces two opposing failure modes:
1. **Macro-Domain (Under-Decomposed Modular Monolith):** Violates the CIO microservices mandate, prevents independent scaling of `500`-concurrent CAT intake bursts (`NFR-02-Throughput-500-Concurrent`) and `<= 300ms` ML scoring (`NFR-06-Fraud-Latency-300ms`), and forces all 60 engineers through one release bottleneck.
2. **Micro-Domain (Nano-Service Sprawl):** Cutting boundaries too thin (`15+` tiny services across 4 squads) creates chatty synchronous east-west RPC chains that breach `NFR-03-Read-Latency-200ms` (`<= 200ms` P95) and `NFR-06-Fraud-Latency-300ms`, re-creates a distributed monolith, and overwhelms 4 squads with CI/CD, mTLS, and schema-drift overhead.

The chosen topology must also align with P&C domain semantics (**ACORD** entities, **80/15/5 STP** with human-attributed denials/reserves, and strict **`INDEMNITY` vs. `ALAE` vs. `ULAE_ALLOCATION`** financial separation), **SOX ITGC** change isolation, and `ADR-001` (`PRN-09` async cross-context events).

---

## Decision

We lock four cohesive structural decisions (`D2.1`–`D2.4`):

- **`D2.1` Right-Sized Domain Decomposition & 4-Squad Ownership (`APP-B1`, `APP-S1`, `APP-S4`, `APP-G1`, `BIZ-G1`):**
  Decompose `ClaimsCore` into **5 Bounded Contexts mapped 1:1 to ProtectYou's 4 Squads (`11` deployable units during migration, tapering to `10` at Month 18 when `claimscore-strangler-acl` retires)** per [bounded-contexts.yaml](file:///Users/ashutoshsinkar/Chubb_Claims_Modernization/00-specs/bounded-contexts.yaml):
  - **Squad 1 — Intake, Policy & Documents (`15` eng) → `claims-intake`:** `fnol-intake-service`, `policymaster-acl-service` (bitemporal `PolicySnapshot` ODS), `document-service` (`Blob WORM` + `Legacy DMS ACL`), and transitional `claimscore-strangler-acl`. Aggregates: `FNOLSubmission`, `PolicySnapshot`, `ClaimDocument`.
  - **Squad 2 — Adjudication & Workflow (`15` eng) → `claims-adjudication`:** `claims-adjudication-command-service` (lifecycle state machine, 80/15/5 STP routing, human-attributed `CoverageDenied` by `PER-03-Claims-Adjuster`, immutable hash-chained `claim_event_stream`), `claims-query-projection-service` (CQRS `claim_read_view` for `NFR-03-Read-Latency-200ms`). Aggregates: `Claim`, `DamageAssessment`.
  - **Squad 3 — Financial Ledger & Recoveries (`15` eng) → `claims-ledger`:** `claims-ledger-service` (append-only double-entry journal separating `RESERVE_SET`, `RESERVE_ADJUSTED`, `INDEMNITY`, `ALAE`, `ULAE_ALLOCATION`, `DEDUCTIBLE`, `SALVAGE_RECOVERY`, `SUBROGATION_RECOVERY`, `PAYMENT_VOIDED`, plus SOX reconciliation), `claims-payment-disbursement-service` (idempotent payouts + maker-checker SoD). Aggregates: `ClaimLedger`, `PaymentInstruction`, `RecoveryCase`.
  - **Squad 4 — Fraud & Partner Ecosystem (`15` eng across 2 pods) → `fraud-intelligence` + `partner-ecosystem`:** Pod A (~8 eng) owns `fraud-scoring-service` (`<= 300ms` `NFR-06-Fraud-Latency-300ms`) and `fraud-feature-stream-processor` (`Redis` + `ADLS Gen2` / Data Mesh products); Pod B (~7 eng) owns `partner-gateway-acl-service` (`PER-05-Repairer-Surveyor`, `PER-06-Legal-Recovery-Partner`, 6-market regulators, transitional SFTP). Aggregates: `FraudEvaluation`, `PartnerDispatch`.
  - **ACORD Boundary Rule:** Canonical **ACORD** semantics (`Policy`, `Coverage`, `LossEvent`/`LossOccurrence`, `Claim`, `Party`, `Vehicle`/`Property`, `DamageEstimate`, `Payment`/`LedgerEntry`) are translated inside ACLs and event contracts rather than dumping raw verbose ACORD XML into internal PostgreSQL tables.

- **`D2.2` Repository & SOX Governance Topology:**
  Adopt **Context-Aligned Multi-Repo** (**5 domain context repositories** + **1 shared `contracts-and-gitops` repository** = **6 repositories**), rejecting both a single shared Monorepo and 11+ service-per-repo sprawl. Each domain repository enforces squad-scoped `CODEOWNERS` and branch protections; `claims-ledger` (`Squad 3`) enforces heightened **SOX ITGC** two-approver / Finance-peer change controls (`SEC-S5`) independently of Squad 1 intake UI/API release velocity.

- **`D2.3` Distributed Workflow, Saga Pattern Selection & Eventual-Consistency Mechanics (`APP-S2`, `INT-G3`):**
  Select **Saga Orchestration (Process Manager) for the core claims lifecycle**, paired with **Saga Choreography exclusively for non-blocking downstream side-effects** (referred to as a **Scoped Hybrid Saga**) running on **stateless AKS compute pods backed by durable PostgreSQL Saga state**:
  - **Why Orchestration Wins for the Core Lifecycle (`claims-adjudication`):** `claims-adjudication-command-service` runs as stateless horizontally scaled AKS pods (`12-Factor App`) executing an explicit **Process Manager** whose workflow state (`saga_state`, `expected_step`, `event_version` optimistic lock, `deadline_at`) is persisted durably in `claims_adjudication` PostgreSQL (zone-redundant HA) alongside `claim_event_stream` and `outbox_events`. It orchestrates sequential state gates and compensations across `FNOLSubmitted` → `CoverageVerified` → sync `fraud-scoring-service` (`280ms` CB) → `ClaimOpened` → `ReserveSet`/`PaymentIssued` → `ClaimClosed` (`JRN-01-STP-Claims-Intake`, `JRN-03-Adjuster-Adjudication`, `JRN-05-Litigation-Recovery`).
  - **Where Choreography Applies (`Kafka` Downstream Fan-Out):** Non-blocking subscribers—`fraud-feature-stream-processor`, `partner-ecosystem` dispatches, AS-IS Enterprise CRM alerts, and `ADLS Gen2`/Snowflake Data Mesh sinks—react via **Choreography** to published domain events without coupling back into `claims-adjudication` (`PRN-09`).
  - **Pod Loss & Retry Recovery Mechanics:** (1) *Before DB commit:* Kafka offsets are committed **only after** the PostgreSQL transaction commits; if a pod crashes/evicts/loses an AZ mid-request, Kafka rebalances that `claim_id` partition to a healthy pod which re-consumes the uncommitted event cleanly. (2) *After DB commit / pre-offset-commit:* The surviving pod hits the `processed_event_ids` idempotency guard, skips duplicate mutation, and commits the offset. (3) *Downstream timeout / lost reply:* A durable **Saga Sweeper** polling `deadline_at` via `SELECT ... FOR UPDATE SKIP LOCKED` across stateless pods re-emits idempotent commands or escalates stalled claims to `adjuster_task_queue`.
  - **Workflow Eventual-Consistency Guarantees:** (1) *Causal ordering* via `claim_id` Kafka partition key (`ADR-001`) + monotonic `event_version` checks; (2) *Read-Your-Own-Writes UX* returning `202 Accepted` + `fnol_id` + `ETag` with short-window `claims-intake` primary fallback for `PER-01-Claimant`/`PER-02-Intake-Agent` queries before CQRS materializes; (3) *Saga Compensations* via ordered `PAYMENT_VOIDED` ledger reversals and `ClaimReopened` (`JRN-05-Litigation-Recovery`)—never distributed 2PC.

- **`D2.4` Core Application Runtime & Embedded Declarative Rules *(Amended via `D7-26` Human Override to Single-Stack Java 21)*:**
  Standardize **all `10–11` runtime microservices across Squads 1–4** (`claims-intake`, `claims-adjudication`, `claims-ledger`, `fraud-intelligence`, `partner-ecosystem`) on a single runtime: **JVM / Java 21 + Spring Boot 3** (Virtual Threads, native `Kafka Streams` for `policymaster-acl-service`, `Resilience4j` circuit breakers, `ONNX Runtime Java` JNI for `fraud-scoring-service`, and `ArchUnit` fitness functions)—maximizing `ClaimsCore` Java engineering reuse across all 60 engineers. *(Offline batch ML model training remains in Python on ADLS Gen2 Delta Lake exporting `.onnx` artifacts per `ADR-005`.)* Implement 80/15/5 STP monetary caps, adjuster authority tiers, and fraud hard-rules as **Git-versioned declarative rule sets** embedded inside `claims-adjudication` and `fraud-intelligence`—rejecting standalone enterprise BRMS procurement (`Drools`/`IBM ODM`) per [market-assumptions.md](file:///Users/ashutoshsinkar/Chubb_Claims_Modernization/00-specs/market-assumptions.md#L53).

---

## Alternatives Considered

### Table A — Domain Granularity & Repo Topology (`D2.1` + `D2.2`)
| Option | Strengths | Concrete Rejection / Trade-Off Rationale |
| :--- | :--- | :--- |
| **1. Right-Sized Domain (5 Contexts / 4 Squads, 11→10 Units) + Context-Aligned Multi-Repo *(Selected)*** | Eliminates chatty cross-context RPCs; keeps 2–4 cohesive units per 15-engineer squad; physical repo isolation prevents hidden coupling and isolates SOX `claims-ledger` `CODEOWNERS`. | Requires cross-repo coordination (`contracts-and-gitops` + `BACKWARD_TRANSITIVE` schemas) when shared API/event contracts change. |
| **2. Micro-Domain / Fine-Grained Nano-Services (15+ Services & 15+ Repos)** | Maximum independent deployability per micro-capability. | Chatty east-west RPCs breach `NFR-03-Read-Latency-200ms` & `NFR-06-Fraud-Latency-300ms`; 4+ services per squad creates severe CI/CD, mTLS, and cognitive overload for 60 engineers. |
| **3. Macro-Domain / Modular Monolith on AKS + Monorepo** | Zero network hops inside claims; atomic cross-module refactoring; lowest runtime footprint. | Violates CIO microservices mandate; couples `500`-concurrent CAT intake bursts (`NFR-02-Throughput-500-Concurrent`) and ML model scoring (`NFR-06-Fraud-Latency-300ms`) into one process; fails `NFR-05-Zero-Trust-Security` service-to-service isolation and SOX blast-radius containment. |

### Table A.1 — Weighted Decision Matrix (MCDA — Architecture Pattern & Team Topology, `D2.1` + `D2.2`)
`[ASSUMPTION: Weighted 1–5 evaluation rubric (1 = Poor, 3 = Adequate, 5 = Strong) using criteria tailored specifically to structural decomposition & Conway's Law rather than software-vendor selection: 60 engineers / 4 squads, latency/burst NFRs, P&C aggregate cohesion, and SOX blast-radius containment.]`

| Evaluation Criterion | Weight | Right-Sized (5 Contexts, 6 Repos) | Macro-Domain (Modular Monolith) | Micro-Domain (15+ Nano-Services) |
| :--- | :---: | :---: | :---: | :---: |
| **1. Conway's Law & 4-Squad Autonomy (Fortnightly Velocity, `APP-S4`)** | **25%** | **5** (`1.25`) | 2 (`0.50`) | 2 (`0.50`) |
| **2. Latency & CAT-Burst Isolation (`NFR-02-Throughput-500-Concurrent`, `NFR-03-Read-Latency-200ms`, `NFR-06-Fraud-Latency-300ms`)** | **20%** | **5** (`1.00`) | 2 (`0.40`) | 2 (`0.40`) |
| **3. Domain Cohesion & P&C Aggregate Integrity (`APP-S1`, `BIZ-G1`)** | **20%** | **5** (`1.00`) | 3 (`0.60`) | 2 (`0.40`) |
| **4. Operational, CI/CD & Tracing Overhead (`60` Engineers)** | **15%** | 4 (`0.60`) | **5** (`0.75`) | 1 (`0.15`) |
| **5. SOX Blast-Radius & Zero-Trust Containment (`NFR-05-Zero-Trust-Security`, `SEC-S5`)** | **10%** | **5** (`0.50`) | 2 (`0.20`) | 3 (`0.30`) |
| **6. 18-Month Strangler Evolvability (`APP-B3`)** | **10%** | **5** (`0.50`) | 2 (`0.20`) | 2 (`0.20`) |
| **Weighted Total (`max 5.00`)** | **100%** | **4.85** | **2.65** | **1.95** |

### Table B — Core Sub-Decision Alternatives (`D2.2`–`D2.4`)
| Sub-Decision | Chosen Pattern | Rejected Alternative & Why Rejected |
| :--- | :--- | :--- |
| **`D2.2` Repo Strategy** | Context-Aligned Multi-Repo (`6` repos) | **Single Monorepo:** Enables accidental compile-time imports across contexts (distributed monolith drift) and forces uniform SOX approvals across non-financial intake code. **11+ Service Repos:** Excessive PR/versioning churn for 4 squads. |
| **`D2.3` Saga Style** | Scoped Hybrid (Orchestrated Core + Choreographed Downstream, see `Table B.1` & `B.2`) | **Pure Choreography:** Obscures global claim state across 6+ steps (`JRN-01-STP-Claims-Intake`–`JRN-05-Litigation-Recovery`) and lacks deterministic timeout/compensation control. **Pure End-to-End Orchestration / Heavy BPMN (Camunda/Temporal):** Couples `claims-adjudication` to every downstream subscriber or adds stateful BPMN cluster licensing/ops overhead for 4 squads. |
| **`D2.4` Primary Runtime** | Single-Stack Java 21 / Spring Boot 3 (+ `ONNX Runtime Java` JNI, `D7-26`) | **Dual JVM + Python FastAPI Runtime (`D7-26` Rejected):** Adds 2nd CI/CVE/OTel stack and Python GIL/worker RAM overhead under CAT bursts when `ONNX Runtime` runs natively via JNI (`ADR-005`). **.NET 8 / Node.js:** Re-skilling 60 Java engineers risks the 18-month migration. **Standalone BRMS (Drools/ODM):** Unnecessary licensing & hop latency. |

### Table B.1 — Saga Pattern Side-by-Side Comparison (`D2.3`: Orchestration vs. Choreography vs. Scoped Hybrid)
| Decisioning Dimension | Option 1: Pure Saga Orchestration *(All Flows)* | Option 2: Pure Saga Choreography *(Zero Coordinator)* | Option 3: Scoped Hybrid *(Orchestrated Core + Choreographed Downstream — Selected)* |
| :--- | :--- | :--- | :--- |
| **Control & Flow Mechanism** | Central Process Manager emits explicit commands (`ReserveSet`, `DisbursePayment`) and awaits replies. | No coordinator; each context listens to domain events and emits the next event independently. | `claims-adjudication` orchestrates core claim gates/payouts; non-blocking consumers subscribe to domain events via Kafka. |
| **Where State & Progress Live** | Single durable `saga_state` table inside `claims_adjudication` PostgreSQL (`1` query shows exact step). | Scattered across `5` context DBs and Kafka topics; reconstructing status requires trace stitching. | Core lifecycle state lives in `saga_state`; downstream projection/notification lag stays observable via Kafka consumer lag. |
| **Compensation & Financial Safety** | Deterministic reverse-order rollback (`PAYMENT_VOIDED` → `RESERVE_ADJUSTED` → `ClaimReopened`). | Decentralized rollback chains risk race conditions, out-of-order voids, or cyclic event loops. | Financial & adjudication compensations execute deterministically inside the Orchestrated Core (`claims-ledger` / `claims-adjudication`). |
| **Timeout & SLA Escalation** | Single `SELECT ... FOR UPDATE SKIP LOCKED` sweeper escalates breached `deadline_at` to `PER-03-Claims-Adjuster`. | No single timeout owner; missed replies sit silently unless every service builds timers. | Single sweeper guards core SLA deadlines; downstream consumers rely on standard `ADR-001` retry/DLQ topics (`3` retries → DLQ). |
| **Coupling & Squad Autonomy** | Risks "God Orchestrator" drift if CRM, Analytics, and Partner alerts also force changes to `Squad 2`. | Maximum decoupling for new subscribers, at the cost of implicit workflow coupling across `4` squads. | Core adjudication stays owned by `Squad 2`; `Squad 4` & Enterprise Data Office add/change downstream subscribers with zero `Squad 2` deploys. |

### Table B.2 — Weighted Decision Matrix (MCDA — Saga Pattern Selection, `D2.3`)
| Saga Decisioning Criterion | Weight | Scoped Hybrid *(Orchestrated Core + Choreographed Downstream)* | Pure Orchestration *(All Flows)* | Pure Choreography *(Zero Coordinator)* |
| :--- | :---: | :---: | :---: | :---: |
| **1. Global Claim Visibility & SLA Escalation (`PER-03-Claims-Adjuster`)** | **25%** | **5** (`1.25`) | **5** (`1.25`) | 1 (`0.25`) |
| **2. Financial Compensation Safety (`PAYMENT_VOIDED` / `JRN-05-Litigation-Recovery`)** | **25%** | **5** (`1.25`) | **5** (`1.25`) | 2 (`0.50`) |
| **3. Downstream Extensibility & Loose Coupling (CRM, Fraud Features, Data Mesh)** | **20%** | **5** (`1.00`) | 2 (`0.40`) | **5** (`1.00`) |
| **4. Bounded-Context Cohesion & Zero "God-Service" Drift (`APP-S1`)** | **15%** | **5** (`0.75`) | 3 (`0.45`) | 3 (`0.45`) |
| **5. Timeout Recovery & CAT-Burst Operational Simplicity (`NFR-02-Throughput-500-Concurrent`)** | **15%** | **4** (`0.60`) | **4** (`0.60`) | 2 (`0.30`) |
| **Weighted Total (`max 5.00`)** | **100%** | **4.85** | **3.95** | **2.50** |

---

## Consequences & Trade-Offs (1:1 Mapped to Decisions)

| Decision | Positive Outcomes & NFRs Satisfied | Accepted Negative Consequence / Cost / Penalty | Mitigation Control |
| :--- | :--- | :--- | :--- |
| **`D2.1` Right-Sized Contexts (5 / 4 Squads)** | Matches Conway's Law (`15` eng/squad, 2–3 units/squad); prevents chatty RPC latency failures (`NFR-03-Read-Latency-200ms`, `NFR-06-Fraud-Latency-300ms`); protects `INDEMNITY`/`ALAE` and human-attributed denials (`PER-03-Claims-Adjuster`). | Squad 4 manages two pods (`fraud-intelligence` + `partner-ecosystem`); `claims-intake` carries 4 units during the 18-month migration until `claimscore-strangler-acl` sunsets. | Explicit pod split inside Squad 4 (`8` eng Fraud / `7` eng Partner); Month-18 sunset milestone for `claimscore-strangler-acl` (`ADR-006`). |
| **`D2.2` Context-Aligned Multi-Repo (`6` Repos)** | Physical repository boundaries prevent cross-context entity imports and isolate strict SOX `CODEOWNERS` approvals to `claims-ledger`. | Cross-cutting schema/contract updates require PRs in `contracts-and-gitops` plus consuming context repos, slightly slowing atomic multi-service refactors vs. a Monorepo. | Versioned `contracts-and-gitops` package publishing + `BACKWARD_TRANSITIVE` schemas (`ADR-001`) so producer/consumer deploys remain decoupled. |
| **`D2.3` Hybrid Saga & Eventual Consistency** | Maintains `NFR-01-Availability-99.9` and `NFR-02-Throughput-500-Concurrent` without distributed 2PC locks; gives clear state visibility in `claims-adjudication`. | Introduces projection lag between write acceptance and `claim_read_view` updates; requires explicit `PAYMENT_VOIDED` and `ClaimReopened` compensation handlers. | `202 Accepted` + `ETag`/primary read fallback for Read-Your-Own-Writes; monotonic `event_version` ordering checks. |
| **`D2.4` Single-Stack Java 21 / Spring Boot 3 + `ONNX JNI` + Embedded Rules** | Reuses existing Java talent across all 4 squads (`0` dual-runtime CI/CVE/GIL overhead), supports `Kafka Streams` and `ONNX Runtime` JNI natively, and avoids BRMS licensing/hop latency. | Offline Python ML training (`ADLS Gen2`) must export preprocessing inside `.onnx` pipelines; Git-embedded STP rules require PR release rather than business-user UI edits. | CI parity tests verifying Python vs. `.onnx` Java JNI outputs; single Golden CI/Helm template (`contracts-and-gitops`); GitOps config reloads for hot caps. |

---

## Resulting Architecture Principles & Guidelines *(Graduated to `D1_ArchitectureOverview`)*

1. **`PRN-04` Right-Sized Bounded Contexts & Context-Aligned Repos:** Maintain 5 bounded contexts across 4 squads (physical 6-repo isolation, zero shared domain JARs, heightened SOX `CODEOWNERS` on `claims-ledger`).
2. **`PRN-06` 80/15/5 Automation & Human-Attributed Authority:** Straightforward claims clear via STP; `CoverageDenied` and above-cap reserves MUST carry an authenticated `PER-03-Claims-Adjuster` `actor_id`, with `INDEMNITY`, `ALAE`, and `ULAE_ALLOCATION` strictly separated.
3. **`PRN-11` Workflow Eventual-Consistency & Saga Compensation (`New`):** Cross-context workflows MUST use Hybrid Saga orchestration/choreography, causal `event_version` checks, Read-Your-Own-Writes fallback on intake reads, and compensating ledger entries (`PAYMENT_VOIDED`)—never distributed 2PC.

---

## Architectural Fitness Functions (`APP-G4`)

| Fitness Function | Execution Stage | Pass/Fail Gate |
| :--- | :--- | :--- |
| **1. `ArchUnit` Boundary Enforcement** | CI Build (Java services) | Fails build if any package imports domain entities outside its bounded context or invokes cross-schema DB queries. |
| **2. Contract & Pact Verification** | CI/CD (`contracts-and-gitops` + Context PRs) | OpenAPI 3.1 + AsyncAPI 3.0 consumer-driven contract tests block breaking API/event merges across the 6 repos. |
| **3. SOX `CODEOWNERS` & Protected Branch Check** | GitHub Repo Policy (Continuous) | `claims-ledger` PRs fail without >= 2 authorized approvals (`Squad 3` lead + Finance/SOX peer) and passing CI checks. |
| **4. End-to-End Read & Saga Latency Gate** | Pre-Prod (`k6`) | `GET /v1/claims/*` P95 MUST remain `<= 200ms` (`NFR-03-Read-Latency-200ms`), including Read-Your-Own-Writes fallback under CAT load. |

---

## Revisit When

1. **Squad Scaling:** Engineering headcount expands beyond `90` engineers (`> 6` squads), enabling clean split of Squad 4 into independent `Fraud` and `Partner` squads or carving `policymaster-acl-service` into its own platform squad.
2. **Multi-Repo Contract Friction:** Cross-context contract changes delay fortnightly sprint releases across `>= 2` consecutive sprints despite `BACKWARD_TRANSITIVE` schemas → evaluate consolidating into a path-filtered Monorepo with `ArchUnit` + `CODEOWNERS`.
3. **Complex Long-Running Legal Workflows:** Multi-month litigated/subrogation state machines (`JRN-05-Litigation-Recovery`) exceed `claims-adjudication` saga complexity → evaluate introducing a dedicated workflow engine (e.g., Temporal) strictly inside `claims-adjudication`.
4. **Business-Owned Rule Agility:** Frequent regulatory STP threshold changes across `MKT-01`–`MKT-06` require non-engineering daily rule authoring → evaluate lightweight decision-table tooling (e.g., DMN/OPA bundle service) behind a `<= 10ms` in-process cache.
