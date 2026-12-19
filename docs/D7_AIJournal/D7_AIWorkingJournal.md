# D7 — AI Working Journal: ProtectYou Insurance Claims Modernisation

> **Living Artifact (Drafted Incrementally Across Phases 0–4)**  
> Purpose: Captures every significant AI interaction, accepted default, **human challenge/override**, and business & engineering rationale across the AI-DLC lifecycle (`BIZ-S4`, `BIZ-G4`).

---

## Summary of Architectural Governance & Human Interventions

| Phase | Entry | Topic | Key Human Override / Challenge | Artifacts Updated |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 0** | `D7-01` | Personas, Journeys & Readable IDs | Added `PER-*` / `JRN-*` lens; rejected opaque codes (`PER-01`, `JRN-03`) in favor of self-documenting IDs (`PER-01-Claimant`, `JRN-01-STP-Claims-Intake`). | `00-specs/personas-and-journeys.yaml`, `AGENTS.md`, `00-specs/bounded-contexts.yaml`, `00-specs/rubric-checklist.yaml` |
| **Phase 0** | `D7-02` | Anti-Slop Rigor & Encryption Boundaries | Tightened `AGENTS.md` buzzword ban, trade-off mandate, and `verify_submission.py` gates; evaluated PGP vs. KEK/DEK and fixed `NFR-08` SSH-2 vs. TLS 1.2 protocol precision. | `AGENTS.md`, `00-specs/nfr-matrix.yaml` |
| **Phase 0 → 1** | `D7-03` | AI-DLC Phase Restructure & P&C Domain Model | Overrode AI phase order to mirror real Solution Architect practice (Current/Target C4 + ADR Register → ADRs → `D1` first → `D2`–`D5` → detailed contracts/visuals); validated P&C ACORD taxonomy vs. Health insurance and mandated a Domain Relationship & Cardinality diagram (`Phase 3C`). | `AGENTS.md`, `00-specs/rubric-checklist.yaml` |
| **Phase 1** | `D7-04` | Enterprise Ecosystem Scope, Rules Engine & Observability | Bounded CCaaS (Genesys), CRM, Billing, Sales/Broker Portal, Commissions & Corporate EDW as **AS-IS out-of-scope** with retrofitted claims touchpoints; rejected standalone BRMS procurement as scope creep; elevated Observability & Tech Stack. | `00-specs/market-assumptions.md`, `diagrams/src/c4-l1-system-context.mmd` |
| **Phase 1** | `D7-05` | Fraud Runtime Scrutiny (`ADR-006`) & Granularity/Repo Topology (`ADR-002`) | Challenged unbacked ONNX default (mandating build-vs-SaaS comparison in `ADR-006`); expanded `ADR-002` to debate Macro vs. Micro vs. Right-Sized domains and Monorepo vs. Context-Aligned Multi-Repo. | `00-specs/adr-register.yaml` |
| **Phase 1** | `D7-06` | `PolicyMaster` Bitemporal ODS & CDC Tooling (`ADR-003` / `ADR-007`) | Added explicit `PolicySnapshot` ODS framing and CDC tooling debate (`IBM CDC/IIDR` vs. `Debezium` vs. `Kafka Streams` role) to `ADR-003`, contrasting z/OS mainframe capture against SQL Server 2016 Debezium in `ADR-007`. | `00-specs/adr-register.yaml` |
| **Phase 1** | `D7-07` | MongoDB/Cassandra, Primary-Replica vs. CQRS, CAP & Eventual Consistency (`ADR-004` / `ADR-002`) | Challenged `ADR-004` to evaluate Primary-Replica read offloading (`MongoDB` / `Cassandra` / `PostgreSQL` replicas) against CQRS, apply CAP Theorem (`CP` vs. `AP`), and explicitly split storage vs. workflow eventual-consistency mechanics across `ADR-004` & `ADR-002`. | `00-specs/adr-register.yaml` |
| **Phase 1** | `D7-08` | Pruning `ADR-005` & Establishing `D1` Architecture Principles | Rejected standalone `ADR-005` as overly implementation-detailed and outside Chubb's core ADR ask; consolidated to 7 ADRs (`ADR-001`–`ADR-007`), moving the irreversible immutability-vs-erasure choice into `ADR-004`/`ADR-001`, operational crypto-shredding into `D3`/`D5`, and overarching direction into a TOGAF-style `Architecture Principles & Guidelines` section in `D1`. | `00-specs/adr-register.yaml`, `AGENTS.md`, `00-specs/nfr-matrix.yaml`, `00-specs/rubric-checklist.yaml`, `00-specs/market-assumptions.md` |
| **Phase 1** | `D7-09` | Hybrid Compute (AKS vs. Serverless) & Shared Platform Tenancy (`ADR-007`) | Challenged 24/7 AKS-only compute cost; scoped `ADR-007` to evaluate Hybrid AKS (earmarked pools for intake/fraud/ledger) + Serverless Functions/ACA (or Spot) for async/SFTP/batch, added Enterprise Platform shared-tenancy assumptions (cost vs. CAT noisy-neighbor trade-off), and mandated AKS-vs-Serverless guidelines in `D1` Architecture Principles. | `00-specs/market-assumptions.md`, `00-specs/adr-register.yaml`, `AGENTS.md` |

---

## Detailed Chronological Log

### Entry `D7-01` (Phase 0): Persona-Centric Journey Lens & Self-Documenting Identifiers
- **Prompt / Task Objective:** Ground Phase 0 baseline (`AGENTS.md`, `nfr-matrix.yaml`, `rubric-checklist.yaml`, `bounded-contexts.yaml`) and incorporate user personas and end-to-end claims journeys as a first-class evaluation lens.
- **Summary of AI Output:** Created the 4 baseline Phase 0 files, then added `00-specs/personas-and-journeys.yaml` defining 7 personas (`PER-01`..`PER-07`) and 6 claims journeys (`JRN-01`..`JRN-06`) mapped to contexts and NFRs.
- **Accepted As-Is:**
  - 5 Bounded Contexts (`claims-intake`, `claims-adjudication`, `claims-ledger`, `fraud-intelligence`, `partner-ecosystem`) aligned to ProtectYou's 4 Spotify squads (~15 engineers/squad).
  - P&C financial ledger separation (`INDEMNITY`, `ALAE`, `ULAE_ALLOCATION`, `DEDUCTIBLE`, `SALVAGE_RECOVERY`, `SUBROGATION_RECOVERY`, `PAYMENT_VOIDED`) and human-attributed adjuster authority for `CoverageDenied` and above-cap reserves (`80/15/5` STP rule).
- **Challenged / Overridden:**
  1. Initial Phase 0 baseline omitted an explicit Persona/Journey SSOT spec; challenged to add `personas-and-journeys.yaml` and a mandatory **Persona-Centric Journey Lens** rule in `AGENTS.md`.
  2. Rejected opaque IDs (`PER-01`, `JRN-03`) as unreadable across dense technical documents; overrode all 4 specs and `AGENTS.md` to use descriptive identifiers (`PER-01-Claimant` .. `PER-07-Finance-Compliance-Regulator` and `JRN-01-STP-Claims-Intake` .. `JRN-06-GDPR-Erasure-Retention`).
- **Business & Engineering Reasoning:** Reviewers and ArchEval evaluators should not have to cross-reference a lookup table to understand who owns a workflow step or RBAC policy. Self-documenting IDs preserve automated SSOT validation (`verify_submission.py`) while making `D1`–`D6` immediately readable.

---

### Entry `D7-02` (Phase 0): Anti-Slop Enforcement & Encryption Protocol Precision
- **Prompt / Task Objective:** Audit `AGENTS.md` against the 5-category Anti-Slop framework and evaluate whether OpenPGP encryption belongs alongside Azure Key Vault KEK/DEK envelope encryption (`NFR-08`).
- **Summary of AI Output:** Verified existing partial Anti-Slop coverage in `AGENTS.md`, proposed closing 4 gaps, and analyzed OpenPGP vs. KEK/DEK envelope encryption + TLS 1.3/mTLS.
- **Accepted As-Is:**
  - Excluded PGP from internal microservices, Kafka payloads, and field-level PII encryption (preserving per-subject DEK crypto-shredding and `<= 200ms`/`<= 300ms` latency budgets).
  - Scoped file-level PGP strictly as a transitional boundary control for legacy SFTP partner drops inside `partner-ecosystem` (`D2`/`D3`), omitting it from binding `NFR-08` core mandates.
- **Challenged / Overridden:**
  1. Tightened `AGENTS.md` Section 3 to ban additional unbacked terms (`resilient`, `leverage`, `ensure`, `holistic`, `synergy`, `optimal`), mandate `>= 1` concrete trade-off per major decision, ban generic executive intros/outros, require `[UNVERIFIED]` resolution before Phase 4, and codify 3 automated `scripts/verify_submission.py` build gates.
  2. Corrected `NFR-08` `in_transit` wording in `00-specs/nfr-matrix.yaml` so legacy partner HTTPS/webhooks (`min TLS 1.2`) are accurately distinguished from transitional SFTP (`SSH-2`).
- **Business & Engineering Reasoning:** SFIA 9 Level 4/5 scoring rewards mechanism-plus-limit engineering rigor and protocol accuracy; automated build gates prevent unverified placeholders or buzzwords from reaching `dist/`.

---

### Entry `D7-03` (Phase 0 → Phase 1): AI-DLC Phase Restructuring & P&C Domain Cardinality
- **Prompt / Task Objective:** Align the AI-DLC delivery phases to real-world Solution Architect workflow and verify P&C ACORD domain taxonomy (`LossEvent`, `Coverage`, `DamageEstimate`, `Payment`) vs. Health insurance concepts.
- **Summary of AI Output:** Initially structured Phase 1 as "ADRs First" and Phase 2 as "Contracts & Visuals (scattering `.mmd` files)" prior to `D1`–`D5`.
- **Accepted As-Is:**
  - Confirmed ProtectYou's domain vocabulary is strictly P&C (`Coverage`, `Peril`, `Limit`, `Deductible`, `Reserve`, `INDEMNITY`/`ALAE`, `SALVAGE_RECOVERY`/`SUBROGATION_RECOVERY`) rather than Health insurance ("Benefits Management / Benefits Erosion"), and confirmed bitemporal Date-of-Loss (`valid_time` + `system_time`) evaluation.
- **Challenged / Overridden:**
  1. **Restructured AI-DLC Phase Order (`AGENTS.md`):** Overrode the AI's initial phase ordering to enforce: **Phase 1** (Current-State C4 + Target-State Concept C4 L1/L2 + ADR Register) → **Phase 2** (ADR Finalization `D6_ADRs`) → **Phase 3A** (`D1_ArchitectureOverview` brought to life first from locked ADRs) → **Phase 3B** (Downstream `D2`–`D5`) → **Phase 3C** (Detailed OpenAPI/AsyncAPI contracts, `.mmd` diagrams, IaC, FinOps).
  2. **Added Explicit Domain Relationship & Cardinality Diagram:** Added `diagrams/src/domain-model-cardinality.mmd` (calling out bounded context boundaries and ACORD entity parent-child cardinalities such as `LossOccurrence 1:* Claim`, `Claim 1:* DamageEstimate`, `Claim 1:* LedgerEntry`) as a mandatory Phase 3C artifact paired with a text summary table (`APP-G1`, `BIZ-G1`).
- **Business & Engineering Reasoning:** A Solution Architect first aligns stakeholders on current-state pain points, target concept, and *which* decisions need to be made (`Phase 1`), resolves those key trade-offs in ADRs (`Phase 2`), synthesizes the anchor architecture narrative (`D1` in `Phase 3A`), and then cascades into detailed domain/integration/infra specs (`Phase 3B–3C`).

---

### Entry `D7-04` (Phase 1): Enterprise Ecosystem Boundaries, Rules Engine & Observability
- **Prompt / Task Objective:** Define Phase 1 `market-assumptions.md` and C4 Level 1/Level 2 diagrams (`c4-current-state.mmd`, `c4-l1-system-context.mmd`, `c4-l2-containers.mmd`), and clarify boundaries with adjacent enterprise systems and rules engines.
- **Summary of AI Output:** Drafted `MKT-01`–`MKT-06` assumptions (`850k` claims/yr, `MKT-01` pilot), C4 diagrams (rendered via `mmdc 12.2.0`), and initial enterprise neighbor boundaries (`PolicyMaster`, `ClaimsCore`, `CRM`, `ERP/GL`).
- **Accepted As-Is:**
  - Single-region Azure + Paired-Region DR framing (`AMB-02`), 500 concurrent CAT burst sizing (`AMB-01`), and elevated Observability Plane (OpenTelemetry → Azure Monitor / Managed Prometheus & Grafana + Microsoft Sentinel SIEM + DORA metrics).
- **Challenged / Overridden:**
  1. **Enterprise Ecosystem Scope:** Flagged missing enterprise systems (**Contact Center CCaaS/Genesys**, **Billing**, **Sales/Broker Portals**, **Commissions**, and **existing Corporate EDW/BI**). Explicitly documented in `market-assumptions.md` and `c4-l1-system-context.mmd` that these platforms remain **AS-IS and out of replacement scope**, with only their claims-facing touchpoints retrofitted behind `APIM`, `Kafka` status feeds, and Purview-cataloged Medallion Gold data products so `ClaimsCore` retires cleanly at Month 18.
  2. **No Standalone Rules Engine (BRMS):** Explicitly ruled out procuring a separate BRMS (e.g., Drools/IBM ODM) as scope creep; 80/15/5 STP caps and fraud hard-rules stay as Git-versioned declarative rule sets embedded inside `claims-adjudication` and `fraud-intelligence`.
- **Business & Engineering Reasoning:** Protects the 18-month migration timeline and 4-squad capacity by preventing enterprise-wide CRM/Billing/EDW/BRMS sprawl while preserving clean integration seams.

---

### Entry `D7-05` (Phase 1): Fraud Runtime Scrutiny (`ADR-006`) & Domain Granularity / Repo Topology (`ADR-002`)
- **Prompt / Task Objective:** Review and refine `00-specs/adr-register.yaml` before committing and entering Phase 2.
- **Summary of AI Output:** Registered `ADR-001` through `ADR-008` with proposed alternatives and NFR/rubric mappings.
- **Accepted As-Is:**
  - `ADR-001` (Event backbone + `claim_id` partitioning avoiding `market_id` 6-partition hot-key bottleneck), `ADR-004` (`market_id` sharding/segregation + scoped CQRS), `ADR-005` (crypto-shredding + legal hold), `ADR-007` (Strangler-Fig + `MKT-01` Motor STP pilot vs. policy-tranche rollout), `ADR-008` (Hub-spoke AKS + Spot async pools + Active-Passive DR).
- **Challenged / Overridden:**
  1. **Fraud Engine Origin (`ADR-006`):** Challenged where `"ONNX runtime + rules overlay"` originated (confirming Chubb's brief specified `<= 300ms` ML inference `NFR-06` and feature store `DAT-S4`, not a specific vendor/runtime). Scoped `ADR-006` to compare in-cluster AKS ML vs. Azure ML Managed Endpoints vs. external 3rd-party SaaS fairly (keeping external consortium checks async if used).
  2. **Macro vs. Micro vs. Right-Sized Domain & Repo Strategy (`ADR-002`):** Added explicit comparison of **Macro-Domain (Modular Monolith) vs. Micro-Domain (15+ Nano-Services) vs. Right-Sized Domain (5 contexts / 4 squads)** to eliminate chatty east-west RPCs, plus **Context-Aligned Multi-Repo (5 context repos + 1 contracts/GitOps repo) vs. Monorepo** for physical boundary enforcement and SOX `CODEOWNERS` governance.
- **Business & Engineering Reasoning:** Prevents cutting domain boundaries too thin (distributed monolith latency failures under `NFR-03`/`NFR-06`) and avoids unexamined vendor or runtime assumptions.

---

### Entry `D7-06` (Phase 1): `PolicyMaster` Bitemporal ODS & CDC Tooling (`ADR-003` / `ADR-007`)
- **Prompt / Task Objective:** Refine `ADR-003` in `00-specs/adr-register.yaml` to cover ODS materialization and CDC tooling selection (`IBM CDC` vs. `Debezium` vs. `Kafka Streams`).
- **Summary of AI Output:** Initially framed `ADR-003` around the high-level Event-Driven Hybrid ACL vs. Synchronous Adapter vs. Nightly ETL without distinguishing specific mainframe CDC capture tools from stream-processing engines.
- **Challenged / Overridden:**
  - Challenged `ADR-003` to define `PolicySnapshot` explicitly as a **bitemporal Operational Data Store (ODS)** and evaluate CDC capture vs. stream translation:
    - **Capture:** **IBM CDC (InfoSphere Data Replication / IIDR)** / commercial mainframe CDC vs. **Debezium** (explicitly noting OSS Debezium targets distributed SQL/Db2 LUW—not raw COBOL VSAM/IMS or Db2 for z/OS—making Debezium the right tool for `ClaimsCore`'s **SQL Server 2016** in `ADR-007`, while IBM CDC/IIDR + interim nightly ETL bridge fit `PolicyMaster` in `ADR-003`).
    - **Translation & ODS Materialization:** Positioned **Kafka Streams** (or `policymaster-acl-service` consumers) in its accurate downstream role—translating COBOL/EBCDIC records into ACORD-aligned `PolicySnapshot` ODS rows.
- **Business & Engineering Reasoning:** Demonstrates production mainframe-to-cloud integration rigor instead of proposing unsupported open-source connectors against COBOL/z/OS systems.

---

### Entry `D7-07` (Phase 1): Primary-Replica vs. CQRS, MongoDB/Cassandra, CAP Theorem & Eventual Consistency (`ADR-004` / `ADR-002`)
- **Prompt / Task Objective:** Challenge `ADR-004` polyglot persistence choices—specifically whether MongoDB or Cassandra Master/Replica read offloading eliminates the need for CQRS, how CAP Theorem governs store selection, and where eventual-consistency mechanics are resolved.
- **Summary of AI Output:** Initial `ADR-004` baseline evaluated PostgreSQL Flexible Server vs. Cosmos DB vs. Azure SQL without explicitly comparing MongoDB Replica Sets, Apache Cassandra, CAP Theorem (`CP` vs. `AP`), or Primary-Replica read offloading as an alternative to CQRS.
- **Accepted As-Is:**
  - Confirmed `claims-ledger` (`INDEMNITY`/`ALAE` reserves/payouts) and `idempotency_keys` require strict **`CP`** ACID guarantees, while `claims-adjudication` `claim_read_view` and `fraud-intelligence` online features accept bounded eventual consistency.
  - Confirmed splitting eventual-consistency mechanics cleanly without creating a redundant 9th ADR: storage/replication consistency (`CAP`, replica lag vs. projection lag, Transactional Outbox) in `ADR-004`, and workflow/UX consistency (causal `claim_id` ordering, Read-Your-Own-Writes, Saga compensations) in `ADR-002`/`D2`.
- **Challenged / Overridden:**
  1. Added **MongoDB (Atlas/Cosmos DB for MongoDB)** and **Apache Cassandra** alongside PostgreSQL Flexible Server in `ADR-004` with explicit **CAP Theorem** trade-offs (rejecting Cassandra `AP`/Last-Write-Wins for ACID financial claims and comparing MongoDB Replica Sets against PostgreSQL + `JSONB` + Read Replicas).
  2. Refined CQRS justification: proved Primary-Replica routing eliminates CQRS for same-shape single-context reads (`claims-intake`, `PolicySnapshot`), while CQRS remains necessary strictly for `claims-adjudication` (`claim_read_view`) due to cross-context/event-sourced shape transformation required for `<= 200ms` P95 (`NFR-03`).
- **Business & Engineering Reasoning:** Avoids dogmatic "CQRS everywhere" complexity while grounding database selection in CAP guarantees, SOX financial correctness, and 4-squad operational simplicity.

---

### Entry `D7-08` (Phase 1): Pruning Standalone `ADR-005` & Establishing `D1` Architecture Principles & Guidelines
- **Prompt / Task Objective:** Evaluate whether `ADR-005` (GDPR Erasure in Immutable Event Logs) belongs as a standalone ADR or should be pruned/consolidated before finalizing the Phase 1 ADR Register.
- **Summary of AI Output:** Initially proposed 8 ADRs including a dedicated `ADR-005` for operationalized crypto-shredding, Key Vault DEKs, and legal-hold separation.
- **Accepted As-Is:**
  - Confirmed the structural trade-off (*Envelope Crypto-Shredding vs. Kafka Log Compaction vs. Topic Rewriting* to reconcile `NFR-07` 10-year immutability with `NFR-08` GDPR erasure) is irreversible and must remain governed before schemas are built.
- **Challenged / Overridden:**
  1. **Pruned Standalone `ADR-005`:** Overrode the AI's 8-ADR list because Chubb requires >= 3 ADRs (targeting `APP`/`INT` multipliers) and explicitly places Kafka GDPR erasure mechanics in `D5` (`DAT-S5`) and `D3` (`SEC-G3`) rather than `D6`. Renumbered the register to **7 high-impact ADRs (`ADR-001`–`ADR-007`)**.
  2. **Added TOGAF `Architecture Principles & Guidelines` to `D1` (`AGENTS.md`):** Mandated an upfront Architecture Principles section in `D1_ArchitectureOverview` to anchor irreversible platform-wide directions (including *Immutability-by-Design & PII Crypto-Shredding*), while formally locking the structural trade-off inside `ADR-004` + `ADR-001` and delegating Key Vault/cache/DEK operational details to `D3` and `D5`.
- **Business & Engineering Reasoning:** Keeps `D6` focused on high-leverage architectural decisions (`APP`/`INT` multiplier) without diluting reviewer attention with security/LLD implementation details, while ensuring irreversible cross-squad principles are still enforced from Day 1.

---

### Entry `D7-09` (Phase 1): Hybrid Compute (AKS vs. Serverless) & Enterprise Shared-Tenancy Trade-Off (`ADR-007`)
- **Prompt / Task Objective:** Challenge `ADR-007` on why Kubernetes/AKS is needed everywhere vs. cheaper serverless options (Azure Functions / Container Apps), and introduce realistic Enterprise Platform shared-tenancy assumptions for AKS and Kafka.
- **Summary of AI Output:** Initial `ADR-007` baseline centered on a dedicated Multi-AZ AKS cluster with Spot node pools vs. pure serverless or active-active multi-region compute.
- **Accepted As-Is:**
  - Confirmed latency-critical and CAT-burst-sensitive services (`fnol-intake-service` `NFR-01`/`NFR-02`, `claims-adjudication` `NFR-03`, `claims-ledger`, and `fraud-scoring-service` `NFR-06 <= 300ms`) require pre-warmed AKS pods to avoid serverless cold starts and guarantee `Istio STRICT mTLS`.
- **Challenged / Overridden:**
  1. **Hybrid Compute & `D1` Guidelines:** Expanded `ADR-007` to evaluate **Hybrid AKS + Serverless (Azure Functions / Container Apps for async, SFTP, and batch workloads)** alongside Spot pools, and updated `AGENTS.md` to require an explicit **"When to Use AKS vs. Serverless (Functions/ACA)"** guideline inside `D1`'s `Architecture Principles & Guidelines` section.
  2. **Enterprise Platform Shared-Tenancy Assumption:** Added `[ASSUMPTION]` in `00-specs/market-assumptions.md` that an Enterprise Platform team operates shared multi-tenant AKS control-plane and Kafka infrastructure—explicitly weighing major FinOps cost reductions against `NFR-02` CAT-storm noisy-neighbor risk (mitigated via earmarked Claims node pools, `ResourceQuotas`, `NetworkPolicies`, and Kafka client quotas).
- **Business & Engineering Reasoning:** Prevents over-provisioning expensive 24/7 AKS nodes for asynchronous/batch work while protecting strict latency/throughput NFRs and SOX workload isolation.

---

## Upcoming Phases (Placeholders Updated Incrementally)
- **Phase 2 (`D6_ADRs`):** Individual human-challenge entries for `ADR-001` through `ADR-007` as each ADR is drafted and reviewed.
- **Phase 3 (`D1`–`D5` + Contracts & Visuals):** Deliverable synthesis challenges, FinOps Azure Calculator verification overrides, and diagram/schema refinements.
- **Phase 4 (Shadow ArchEval & Packaging):** Adversarial rubric audit findings (`scripts/verify_submission.py`) and final remediation log.
