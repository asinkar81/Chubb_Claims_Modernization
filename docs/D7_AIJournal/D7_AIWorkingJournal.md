# D7 — AI Working Journal: ProtectYou Insurance Claims Modernisation

> **Living Artifact (Drafted Incrementally Across Phases 0–4)**  
> Purpose: Captures every significant AI interaction, accepted default, **human challenge/override**, and business & engineering rationale across the AI-DLC lifecycle (`BIZ-S4`, `BIZ-G4`).

---

## Summary of Architectural Governance & Human Interventions

| Phase | Entry | Topic | Key Human Override / Challenge | Artifacts Updated |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 0** | `D7-01` | Personas, Journeys & Readable IDs | Added `PER-*` / `JRN-*` lens; rejected opaque codes (`PER-01`, `JRN-03`) in favor of self-documenting IDs (`PER-01-Claimant`, `JRN-01-STP-Claims-Intake`). | `00-specs/personas-and-journeys.yaml`, `AGENTS.md`, `00-specs/bounded-contexts.yaml`, `00-specs/rubric-checklist.yaml` |
| **Phase 0** | `D7-02` | Anti-Slop Rigor & Encryption Boundaries | Tightened `AGENTS.md` buzzword ban, trade-off mandate, and `verify_submission.py` gates; evaluated PGP vs. KEK/DEK and fixed `NFR-08-PII-Field-Encryption` SSH-2 vs. TLS 1.2 protocol precision. | `AGENTS.md`, `00-specs/nfr-matrix.yaml` |
| **Phase 0 → 1** | `D7-03` | AI-DLC Phase Restructure & P&C Domain Model | Overrode AI phase order to mirror real Solution Architect practice (Current/Target C4 + ADR Register → ADRs → `D1` first → `D2`–`D5` → detailed contracts/visuals); validated P&C ACORD taxonomy vs. Health insurance and mandated a Domain Relationship & Cardinality diagram (`Phase 3C`). | `AGENTS.md`, `00-specs/rubric-checklist.yaml` |
| **Phase 1** | `D7-04` | Enterprise Ecosystem Scope, Rules Engine & Observability | Bounded CCaaS (Genesys), CRM, Billing, Sales/Broker Portal, Commissions & Corporate EDW as **AS-IS out-of-scope** with retrofitted claims touchpoints; rejected standalone BRMS procurement as scope creep; elevated Observability & Tech Stack. | `00-specs/market-assumptions.md`, `diagrams/src/c4-l1-system-context.mmd` |
| **Phase 1** | `D7-05` | Fraud Runtime Scrutiny (`ADR-006`) & Granularity/Repo Topology (`ADR-002`) | Challenged unbacked ONNX default (mandating build-vs-SaaS comparison in `ADR-006`); expanded `ADR-002` to debate Macro vs. Micro vs. Right-Sized domains and Monorepo vs. Context-Aligned Multi-Repo. | `00-specs/adr-register.yaml` |
| **Phase 1** | `D7-06` | `PolicyMaster` Bitemporal ODS & CDC Tooling (`ADR-003` / `ADR-007`) | Added explicit `PolicySnapshot` ODS framing and CDC tooling debate (`IBM CDC/IIDR` vs. `Debezium` vs. `Kafka Streams` role) to `ADR-003`, contrasting z/OS mainframe capture against SQL Server 2016 Debezium in `ADR-007`. | `00-specs/adr-register.yaml` |
| **Phase 1** | `D7-07` | MongoDB/Cassandra, Primary-Replica vs. CQRS, CAP & Eventual Consistency (`ADR-004` / `ADR-002`) | Challenged `ADR-004` to evaluate Primary-Replica read offloading (`MongoDB` / `Cassandra` / `PostgreSQL` replicas) against CQRS, apply CAP Theorem (`CP` vs. `AP`), and explicitly split storage vs. workflow eventual-consistency mechanics across `ADR-004` & `ADR-002`. | `00-specs/adr-register.yaml` |
| **Phase 1** | `D7-08` | Pruning `ADR-005` & Establishing `D1` Architecture Principles | Rejected standalone `ADR-005` as overly implementation-detailed and outside Chubb's core ADR ask; consolidated to 7 ADRs (`ADR-001`–`ADR-007`), moving the irreversible immutability-vs-erasure choice into `ADR-004`/`ADR-001`, operational crypto-shredding into `D3`/`D5`, and overarching direction into a TOGAF-style `Architecture Principles & Guidelines` section in `D1`. | `00-specs/adr-register.yaml`, `AGENTS.md`, `00-specs/nfr-matrix.yaml`, `00-specs/rubric-checklist.yaml`, `00-specs/market-assumptions.md` |
| **Phase 1** | `D7-09` | Hybrid Compute (AKS vs. Serverless) & Shared Platform Tenancy (`ADR-007`) | Challenged 24/7 AKS-only compute cost; scoped `ADR-007` to evaluate Hybrid AKS (earmarked pools for intake/fraud/ledger) + Serverless Functions/ACA (or Spot) for async/SFTP/batch, added Enterprise Platform shared-tenancy assumptions (cost vs. CAT noisy-neighbor trade-off), and mandated AKS-vs-Serverless guidelines in `D1` Architecture Principles. | `00-specs/market-assumptions.md`, `00-specs/adr-register.yaml`, `AGENTS.md` |
| **Phase 2** | `D7-10` | `ADR-001` Event Backbone, Partitioning & Zero-PII Envelopes | *(Accepted)* Drafted `ADR-001` selecting Shared Enterprise Kafka (`25/50 MB/s` quotas + Confluent Cloud fallback), `claim_id` partitioning (`24`/`12` partitions), `acks=all`/`min.insync.replicas=2`, `BACKWARD_TRANSITIVE` Schema Registry, and zero-PII DLQs. | `docs/D6_ADRs/ADR-001-event-backbone.md`, `docs/D2_IntegrationBlueprint/D2_IntegrationBlueprint.md`, `docs/D5_DataArchitecture/D5_DataArchitecture.md` |
| **Phase 2** | `D7-11` | Self-Documenting NFR Identifiers (`NFR-01-Availability-99.9` .. `NFR-08-PII-Field-Encryption`) | Overrode opaque `NFR-01`..`NFR-08` codes to readable self-documenting IDs across `AGENTS.md`, `00-specs/*`, `diagrams/src/*.mmd`, `ADR-001`, and `D1`–`D5` seeds for immediate human & ArchEval readability. | `AGENTS.md`, `00-specs/*`, `diagrams/src/*.mmd`, `docs/D6_ADRs/ADR-001-event-backbone.md`, `docs/D1`–`D5`, `D7` |
| **Phase 2** | `D7-12` | `ADR-001` Deepening: Quota Math, Effectively-Once, WORM Sink & ACL Non-Repudiation | Challenged `ADR-001` to substantiate `25/50 MB/s` quota sizing math, clarify `actor_id` vs. `SASL_OAUTHBEARER` workload identity, replace vague "exactly-once" claims with Transactional Outbox + Idempotent Consumers, detail continuous WORM archival before 14–30d expiry, and add `raw_payload_hash` (`SHA-256`) + fail-closed zero-truncation controls for `JRN-05-Litigation-Recovery` non-repudiation. | `docs/D6_ADRs/ADR-001-event-backbone.md`, `docs/D2_IntegrationBlueprint/D2_IntegrationBlueprint.md`, `docs/D3_SecurityArchitecture/D3_SecurityArchitecture.md`, `docs/D5_DataArchitecture/D5_DataArchitecture.md` |
| **Phase 2** | `D7-13` | DEK Registry Scalability, KEK Rotation, 10-Yr WORM Rationale & Enterprise Consent Hub | Challenged naive per-subject Key Vault scaling (millions of DEKs); clarified `1–6` Key Vault HSM KEKs + `~1–2 GB` `(subject_id, claim_id)` `subject_dek_registry` (KEK rotation re-wraps registry without touching 10-yr WORM blobs), explained crypto-shredding rationale despite 14–30d Kafka retention, added Externalized PII Vault trade-off to `ADR-004`, and bounded Enterprise Consent Hub as AS-IS. | `00-specs/market-assumptions.md`, `00-specs/adr-register.yaml`, `diagrams/src/c4-l1-system-context.mmd`, `docs/D6_ADRs/ADR-001-event-backbone.md`, `D1`/`D3`/`D5` |
| **Phase 2** | `D7-14` | Kafka Broker Sizing, Operational Resilience & Cross-Reference (`ADR-001` → `ADR-007`/`D4`) | Clarified separation between logical Kafka governance (`ADR-001`/`D2`) and physical broker sizing, 3-AZ rack awareness, `unclean.leader.election=false`, Cluster Linking/MM2 DR, and FinOps SKU math (`ADR-007`/`D4`, `INF-G5`). | `docs/D6_ADRs/ADR-001-event-backbone.md`, `00-specs/adr-register.yaml`, `docs/D4_InfrastructureDesign/D4_InfrastructureDesign.md` |
| **Phase 2** | `D7-15` | Enterprise Data Office / Snowflake vs. Data Mesh & C4 Refresh Cadence | Clarified Data Mesh split (Claims owns streaming fraud features + published Domain Data Products via ADLS Gen2 staging; Enterprise Data Architecture Office operates shared Snowflake/EDW); locked C4 lifecycle discipline (update & re-render Target C4 L1/L2 once in Phase 3A after `ADR-001`–`ADR-007` lock). | `00-specs/market-assumptions.md`, `docs/D1_ArchitectureOverview/D1_ArchitectureOverview.md`, `docs/D5_DataArchitecture/D5_DataArchitecture.md` |
| **Phase 2** | `D7-16` | `ADR-001` Refactor: 1:1 Traceability, Resulting Principles (`PRN-09`), Fitness Functions & Revisit Triggers | Challenged `ADR-001` bundling 5 decisions without 1:1 consequence/alternative alignment; refactored into `D1.1`–`D1.4` with matched Alternatives, 1:1 Consequences/Trade-Offs Matrix, **Resulting Principles (`PRN-09` Async-vs-Sync Boundary graduated into `D1`)**, **Architectural Fitness Functions**, and **Revisit When** triggers—and standardized this Michael Nygard+ template for `ADR-002`–`ADR-007`. | `docs/D6_ADRs/ADR-001-event-backbone.md`, `docs/D1_ArchitectureOverview/D1_ArchitectureOverview.md`, `AGENTS.md` |
| **Phase 2** | `D7-17` | Weighted MCDA Decision Scoring & Cloud-Agnostic Portability (`PRN-10`) | *(Accepted with `ADR-001`)* Introduced factual **Weighted Decision Matrix (`100%` weights)** covering Capabilities/Scale, **Portability & Cloud-Agnostic (DORA Exit)**, Operating Model/Ownership/Ease of Use, License OpEx & CapEx, Enterprise Alignment/Tenancy/Skills, and Zero-Trust/DR—quantifying why Managed Kafka (`4.45` Shared / `4.10` Dedicated) outscores Azure-locked options (`3.45` Event Hubs / `2.75` Service Bus) and adding `PRN-10` to `D1`. | `docs/D6_ADRs/ADR-001-event-backbone.md`, `docs/D1_ArchitectureOverview/D1_ArchitectureOverview.md`, `AGENTS.md` |
| **Phase 2** | `D7-18` | `ADR-002` Right-Sized Domain Decomposition, 6-Repo Topology, Hybrid Saga & Core Stack | *(Accepted)* Drafted `ADR-002` selecting 5 Bounded Contexts across 4 Squads (`11→10` units), 6 Context-Aligned Repos, Scoped Hybrid Saga + `PRN-11`, and Java 21 / Spring Boot 3 (+ Python 3.12 ML). | `docs/D6_ADRs/ADR-002-bounded-contexts-team-topology.md`, `00-specs/bounded-contexts.yaml`, `00-specs/adr-register.yaml`, `D1`/`D2`/`D3` |
| **Phase 2** | `D7-19` | `ADR-002` Refinements: Stateless Saga Pods + Pattern-Specific MCDA Criteria | *(Accepted)* Challenged "stateful service" ambiguity (clarifying **stateless AKS pods + durable PostgreSQL Saga state**, post-DB-commit Kafka offset commits, and `SKIP LOCKED` timeout sweeper for complete pod-loss recovery) and rejected tech-vendor MCDA weights in favor of **Architecture-Pattern criteria** (Conway's Law/Autonomy, Latency/Burst Isolation, Domain Cohesion, CI/CD Overhead, SOX Containment, 18-Month Evolvability -> `4.85` vs. `2.65` vs. `1.95`); mandated decision-tailored MCDA criteria in `AGENTS.md`. | `docs/D6_ADRs/ADR-002-bounded-contexts-team-topology.md`, `docs/D2_IntegrationBlueprint/D2_IntegrationBlueprint.md`, `AGENTS.md` |
| **Phase 2** | `D7-20` | `ADR-002` Saga Decisioning Points: Orchestration vs. Choreography Comparison & MCDA | *(Accepted)* Requested explicit decisioning points and a side-by-side comparison proving why **Saga Orchestration** governs the core claims lifecycle while **Choreography** is scoped strictly to non-blocking downstream subscribers (`4.85` Scoped Hybrid vs. `3.95` Pure Orchestration vs. `2.50` Pure Choreography). | `docs/D6_ADRs/ADR-002-bounded-contexts-team-topology.md`, `docs/D1_ArchitectureOverview/D1_ArchitectureOverview.md`, `docs/D2_IntegrationBlueprint/D2_IntegrationBlueprint.md` |
| **Phase 2** | `D7-21` | `ADR-003` `PolicyMaster` Integration, `IBM IIDR` vs. `Debezium` vs. `Kafka Streams` & Bitemporal ODS | *(Accepted)* Drafted `ADR-003` selecting Wave-1 Delta Bridge → `IBM CDC (IIDR)` + `Kafka Streams` in `policymaster-acl-service` → Bitemporal `PolicySnapshot` ODS + `<= 25 req/s` CB ExpressRoute fallback (`4.70` Hybrid CDC ACL vs. `3.55` Nightly ETL vs. `3.20` OSS Debezium vs. `2.35` Sync CICS/IMS) and added `PRN-12`. | `docs/D6_ADRs/ADR-003-policymaster-integration.md`, `docs/D1_ArchitectureOverview/D1_ArchitectureOverview.md`, `docs/D2_IntegrationBlueprint/D2_IntegrationBlueprint.md`, `docs/D5_DataArchitecture/D5_DataArchitecture.md` |
| **Phase 2** | `D7-22` | `ADR-003` Dedicated Bitemporal DB Evaluation (`PostgreSQL` vs. `XTDB` / `IBM Db2` / `Azure SQL` / `MarkLogic`) | *(Accepted)* Questioned whether bitemporal `PolicySnapshot` warrants a dedicated bitemporal DB instead of PostgreSQL; documented `Table B.1` showing PostgreSQL `tstzrange` + `btree_gist` (`EXCLUDE USING GIST`) handles `~10–30M` rows/yr (`~5–15 GB/yr`) without adding a 4th datastore, plus a `> 100M` mutations/yr revisit trigger. | `docs/D6_ADRs/ADR-003-policymaster-integration.md`, `docs/D7_AIJournal/D7_AIWorkingJournal.md` |
| **Phase 2** | `D7-23` | `ADR-004` Polyglot Persistence, CAP Theorem, Primary–Replica vs. CQRS, Partitioning & Crypto-Shredding | *(Accepted)* Drafted `ADR-004` selecting PostgreSQL Flexible Server (`JSONB`, `LIST(market_id)->RANGE(submitted_month)->HASH(claim_id)` + RLS, Read Replicas) + Scoped CQRS in `claims-adjudication` + `CP` ACID `claims-ledger` (`4.80` vs. `3.65` Azure SQL / `3.50` MongoDB / `3.15` Cosmos DB / `2.75` Cassandra), plus Envelope Crypto-Shredding (`4.90` vs. `3.95` Externalized PII Vault / `2.25` Compaction / `2.10` Rewrite) and `PRN-13`. | `docs/D6_ADRs/ADR-004-polyglot-persistence-event-sourcing.md`, `docs/D1_ArchitectureOverview/D1_ArchitectureOverview.md`, `docs/D3_SecurityArchitecture/D3_SecurityArchitecture.md`, `docs/D5_DataArchitecture/D5_DataArchitecture.md` |
| **Phase 2** | `D7-24` | `ADR-004` Clarification: Per-Context PostgreSQL Instances (`pg-claims-*`) vs. Single Monolithic DB | *(Accepted)* Challenged ambiguous "isolated schemas / shared Flexible Servers" phrasing; clarified `5` dedicated Flexible Server instances (`pg-claims-intake`, `pg-claims-adjudication`, `pg-claims-ledger` SOX tier, `pg-partner-ecosystem`, `pg-privacy-dek-registry`), added `Table A.0` isolation matrix, and synced `00-specs/bounded-contexts.yaml` & `D5`. | `docs/D6_ADRs/ADR-004-polyglot-persistence-event-sourcing.md`, `00-specs/bounded-contexts.yaml`, `docs/D5_DataArchitecture/D5_DataArchitecture.md` |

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
- **Prompt / Task Objective:** Audit `AGENTS.md` against the 5-category Anti-Slop framework and evaluate whether OpenPGP encryption belongs alongside Azure Key Vault KEK/DEK envelope encryption (`NFR-08-PII-Field-Encryption`).
- **Summary of AI Output:** Verified existing partial Anti-Slop coverage in `AGENTS.md`, proposed closing 4 gaps, and analyzed OpenPGP vs. KEK/DEK envelope encryption + TLS 1.3/mTLS.
- **Accepted As-Is:**
  - Excluded PGP from internal microservices, Kafka payloads, and field-level PII encryption (preserving per-subject DEK crypto-shredding and `<= 200ms`/`<= 300ms` latency budgets).
  - Scoped file-level PGP strictly as a transitional boundary control for legacy SFTP partner drops inside `partner-ecosystem` (`D2`/`D3`), omitting it from binding `NFR-08-PII-Field-Encryption` core mandates.
- **Challenged / Overridden:**
  1. Tightened `AGENTS.md` Section 3 to ban additional unbacked terms (`resilient`, `leverage`, `ensure`, `holistic`, `synergy`, `optimal`), mandate `>= 1` concrete trade-off per major decision, ban generic executive intros/outros, require `[UNVERIFIED]` resolution before Phase 4, and codify 3 automated `scripts/verify_submission.py` build gates.
  2. Corrected `NFR-08-PII-Field-Encryption` `in_transit` wording in `00-specs/nfr-matrix.yaml` so legacy partner HTTPS/webhooks (`min TLS 1.2`) are accurately distinguished from transitional SFTP (`SSH-2`).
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
  1. **Fraud Engine Origin (`ADR-006`):** Challenged where `"ONNX runtime + rules overlay"` originated (confirming Chubb's brief specified `<= 300ms` ML inference `NFR-06-Fraud-Latency-300ms` and feature store `DAT-S4`, not a specific vendor/runtime). Scoped `ADR-006` to compare in-cluster AKS ML vs. Azure ML Managed Endpoints vs. external 3rd-party SaaS fairly (keeping external consortium checks async if used).
  2. **Macro vs. Micro vs. Right-Sized Domain & Repo Strategy (`ADR-002`):** Added explicit comparison of **Macro-Domain (Modular Monolith) vs. Micro-Domain (15+ Nano-Services) vs. Right-Sized Domain (5 contexts / 4 squads)** to eliminate chatty east-west RPCs, plus **Context-Aligned Multi-Repo (5 context repos + 1 contracts/GitOps repo) vs. Monorepo** for physical boundary enforcement and SOX `CODEOWNERS` governance.
- **Business & Engineering Reasoning:** Prevents cutting domain boundaries too thin (distributed monolith latency failures under `NFR-03-Read-Latency-200ms`/`NFR-06-Fraud-Latency-300ms`) and avoids unexamined vendor or runtime assumptions.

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
  2. Refined CQRS justification: proved Primary-Replica routing eliminates CQRS for same-shape single-context reads (`claims-intake`, `PolicySnapshot`), while CQRS remains necessary strictly for `claims-adjudication` (`claim_read_view`) due to cross-context/event-sourced shape transformation required for `<= 200ms` P95 (`NFR-03-Read-Latency-200ms`).
- **Business & Engineering Reasoning:** Avoids dogmatic "CQRS everywhere" complexity while grounding database selection in CAP guarantees, SOX financial correctness, and 4-squad operational simplicity.

---

### Entry `D7-08` (Phase 1): Pruning Standalone `ADR-005` & Establishing `D1` Architecture Principles & Guidelines
- **Prompt / Task Objective:** Evaluate whether `ADR-005` (GDPR Erasure in Immutable Event Logs) belongs as a standalone ADR or should be pruned/consolidated before finalizing the Phase 1 ADR Register.
- **Summary of AI Output:** Initially proposed 8 ADRs including a dedicated `ADR-005` for operationalized crypto-shredding, Key Vault DEKs, and legal-hold separation.
- **Accepted As-Is:**
  - Confirmed the structural trade-off (*Envelope Crypto-Shredding vs. Kafka Log Compaction vs. Topic Rewriting* to reconcile `NFR-07-Retention-10yr-Audit` 10-year immutability with `NFR-08-PII-Field-Encryption` GDPR erasure) is irreversible and must remain governed before schemas are built.
- **Challenged / Overridden:**
  1. **Pruned Standalone `ADR-005`:** Overrode the AI's 8-ADR list because Chubb requires >= 3 ADRs (targeting `APP`/`INT` multipliers) and explicitly places Kafka GDPR erasure mechanics in `D5` (`DAT-S5`) and `D3` (`SEC-G3`) rather than `D6`. Renumbered the register to **7 high-impact ADRs (`ADR-001`–`ADR-007`)**.
  2. **Added TOGAF `Architecture Principles & Guidelines` to `D1` (`AGENTS.md`):** Mandated an upfront Architecture Principles section in `D1_ArchitectureOverview` to anchor irreversible platform-wide directions (including *Immutability-by-Design & PII Crypto-Shredding*), while formally locking the structural trade-off inside `ADR-004` + `ADR-001` and delegating Key Vault/cache/DEK operational details to `D3` and `D5`.
- **Business & Engineering Reasoning:** Keeps `D6` focused on high-leverage architectural decisions (`APP`/`INT` multiplier) without diluting reviewer attention with security/LLD implementation details, while ensuring irreversible cross-squad principles are still enforced from Day 1.

---

### Entry `D7-09` (Phase 1): Hybrid Compute (AKS vs. Serverless) & Enterprise Shared-Tenancy Trade-Off (`ADR-007`)
- **Prompt / Task Objective:** Challenge `ADR-007` on why Kubernetes/AKS is needed everywhere vs. cheaper serverless options (Azure Functions / Container Apps), and introduce realistic Enterprise Platform shared-tenancy assumptions for AKS and Kafka.
- **Summary of AI Output:** Initial `ADR-007` baseline centered on a dedicated Multi-AZ AKS cluster with Spot node pools vs. pure serverless or active-active multi-region compute.
- **Accepted As-Is:**
  - Confirmed latency-critical and CAT-burst-sensitive services (`fnol-intake-service` `NFR-01-Availability-99.9`/`NFR-02-Throughput-500-Concurrent`, `claims-adjudication` `NFR-03-Read-Latency-200ms`, `claims-ledger`, and `fraud-scoring-service` `NFR-06-Fraud-Latency-300ms <= 300ms`) require pre-warmed AKS pods to avoid serverless cold starts and guarantee `Istio STRICT mTLS`.
- **Challenged / Overridden:**
  1. **Hybrid Compute & `D1` Guidelines:** Expanded `ADR-007` to evaluate **Hybrid AKS + Serverless (Azure Functions / Container Apps for async, SFTP, and batch workloads)** alongside Spot pools, and updated `AGENTS.md` to require an explicit **"When to Use AKS vs. Serverless (Functions/ACA)"** guideline inside `D1`'s `Architecture Principles & Guidelines` section.
  2. **Enterprise Platform Shared-Tenancy Assumption:** Added `[ASSUMPTION]` in `00-specs/market-assumptions.md` that an Enterprise Platform team operates shared multi-tenant AKS control-plane and Kafka infrastructure—explicitly weighing major FinOps cost reductions against `NFR-02-Throughput-500-Concurrent` CAT-storm noisy-neighbor risk (mitigated via earmarked Claims node pools, `ResourceQuotas`, `NetworkPolicies`, and Kafka client quotas).
- **Business & Engineering Reasoning:** Prevents over-provisioning expensive 24/7 AKS nodes for asynchronous/batch work while protecting strict latency/throughput NFRs and SOX workload isolation.

---

### Entry `D7-10` (Phase 2 — `ADR-001`): Event Backbone Selection, Topic Partitioning, Zero-PII Envelopes & Schema Governance
- **Prompt / Task Objective:** Draft `ADR-001` in Michael Nygard format evaluating all 5 options in `00-specs/adr-register.yaml`, ensuring `NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`, `NFR-04-DR-RTO4h-RPO1h`, `NFR-05-Zero-Trust-Security`, `NFR-06-Fraud-Latency-300ms`, `NFR-07-Retention-10yr-Audit`, and `NFR-08-PII-Field-Encryption` compliance alongside shared Enterprise Platform Kafka tenancy constraints.
- **Summary of AI Output:** Produced `docs/D6_ADRs/ADR-001-event-backbone.md` selecting the **Shared Enterprise Platform Apache Kafka Cluster** (with Private Link, `SASL_OAUTHBEARER` ACLs, `25 MB/s` ingress / `50 MB/s` egress quotas, and Dedicated Confluent Cloud Private Link as zero-code-change fallback); locking `claim_id`/`fnol_id` partitioning (`24` intake / `12` downstream partitions), `acks=all`/`min.insync.replicas=2`, `BACKWARD_TRANSITIVE` Schema Registry, Transactional Outbox, `3`-retry DLQs, and zero plaintext PII in keys/headers/DLQs.
- **Accepted As-Is:** *(Pending human review — confirm `25/50 MB/s` quota sizing, `14–30d` broker retention vs. WORM sink, and Enterprise Kafka vs. Dedicated Confluent Cloud choice)*
- **Challenged / Overridden:** *(Open for human review & challenge before advancing to `ADR-002`)*
- **Business & Engineering Reasoning:** Avoids Event Hubs Kafka/Schema Registry parity gaps, avoids Service Bus's non-replayable queue limitation, avoids Strimzi SRE overload on 60 engineers, and leverages Enterprise Platform FinOps savings while protecting `NFR-02-Throughput-500-Concurrent` CAT burst capacity via hard quotas and `claim_id` partitioning.

---

### Entry `D7-11` (Phase 2): Self-Documenting NFR Identifiers (`NFR-01-Availability-99.9` .. `NFR-08-PII-Field-Encryption`)
- **Prompt / Task Objective:** Replace opaque `NFR-01`..`NFR-08` codes with readable, self-documenting identifiers matching the `PER-01-Claimant` and `JRN-01-STP-Claims-Intake` convention.
- **Summary of AI Output:** Renamed all 8 NFR IDs across `AGENTS.md`, `00-specs/*`, `diagrams/src/*.mmd` (+ re-rendered SVGs), `ADR-001`, `D1`–`D5` working drafts, and `D7`.
- **Accepted As-Is:** Consistent 8-ID mapping (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`, `NFR-03-Read-Latency-200ms`, `NFR-04-DR-RTO4h-RPO1h`, `NFR-05-Zero-Trust-Security`, `NFR-06-Fraud-Latency-300ms`, `NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`).
- **Challenged / Overridden:** Rejected bare `NFR-xx` codes in deliverables because readers and automated evaluators benefit immediately from inline target metrics (`99.9`, `500-Concurrent`, `200ms`, `RTO4h-RPO1h`, `300ms`, `10yr-Audit`) without flipping back to `nfr-matrix.yaml`.
- **Business & Engineering Reasoning:** Extends the same readability and automated SSOT traceability (`verify_submission.py` regex `NFR-xx-*`) established in `D7-01` to all non-functional requirements.

---

### Entry `D7-12` (Phase 2 — `ADR-001`): Quota Sizing Math, Zero-Trust `actor_id`, Effectively-Once & ACL Non-Repudiation
- **Prompt / Task Objective:** Deepen `ADR-001` to justify `25 MB/s` / `50 MB/s` quotas, clarify Zero-Trust AuthN/AuthZ and `actor_id` semantics, address Exactly-Once vs. Idempotency and 14–30d WORM archival, and protect data integrity/non-repudiation during ACL tokenization/translation for tail litigation (`JRN-05-Litigation-Recovery`).
- **Summary of AI Output:** Added the *Throughput & Quota Sizing Rationale* appendix (`500–1,000` FNOL/s × `~4` fan-out = `2,000–4,000` msgs/s × `~4 KB` ≈ `16 MB/s` + headroom → `25 MB/s` ingress; `~2.5x` consumer fan-out → `50 MB/s` egress); separated service AuthN/AuthZ (`SASL_OAUTHBEARER` + Kafka ACLs) from business `actor_id`; specified **At-Least-Once Transactional Outbox + Idempotent Consumers** (effectively-once processing); defined continuous `5–15 min` Kafka Connect WORM archival with nightly offset reconciliation; and mandated `SHA-256` `raw_payload_hash` + encrypted raw payload WORM storage + fail-closed DLQ quarantine (zero silent ACL truncation).
- **Accepted As-Is:** Accepted `ADR-001` cleanly (`25/50 MB/s` quotas, `claim_id` partitioning, `1–6` Key Vault KEKs + `subject_dek_registry`, `raw_payload_hash`, MCDA `4.45/5.00`). *(Note: `D7-10`..`D7-17` marked Accepted on 2026-12-20).*
- **Challenged / Overridden:** Challenged unsubstantiated `25/50 MB/s` quota figures, potential truncation/data-loss blind spots inside ACLs affecting tail-litigation admissibility, and ambiguous "exactly-once" phrasing.
- **Business & Engineering Reasoning:** Ensures capacity numbers withstand FinOps/engineering scrutiny, avoids the distributed-systems "exactly-once myth," and protects legal defensibility if closed claims reopen years later.

---

### Entry `D7-13` (Phase 2 — `ADR-001` / `ADR-004`): DEK Registry Scalability, KEK Rotation, 10-Yr WORM Rationale & Enterprise Consent Hub
- **Prompt / Task Objective:** Challenge key-management scalability (5M–15M subjects over 10 years), DEK transience vs. KEK rotation, why crypto-shredding matters if Kafka retains only 14–30 days, and integration with an Enterprise Consent Management platform.
- **Summary of AI Output:** Refined `ADR-001`, `ADR-004` register, `market-assumptions.md`, `c4-l1-system-context.mmd`, and `D1`/`D3`/`D5` seeds to separate `1–6` Key Vault Managed HSM KEKs from an isolated `(subject_id, claim_id)` `subject_dek_registry` PostgreSQL table (`~1–2 GB`), explain KEK re-wrapping without rewriting 10-year WORM blobs, justify crypto-shredding due to downstream 10-year WORM/Delta archival, add **Externalized PII Vault (Zero-PII-in-Events)** as an explicit alternative in `ADR-004`, and position **Enterprise Consent & Privacy Hub** as an AS-IS upstream DSAR orchestrator.
- **Accepted As-Is:** Accepted `ADR-001` cleanly (`25/50 MB/s` quotas, `claim_id` partitioning, `1–6` Key Vault KEKs + `subject_dek_registry`, `raw_payload_hash`, MCDA `4.45/5.00`). *(Note: `D7-10`..`D7-17` marked Accepted on 2026-12-20).*
- **Challenged / Overridden:** Rejected storing millions of DEKs directly as Key Vault objects, clarified long-lived (`10-yr`) DEK persistence vs. KEK rotation, and prevented reinventing enterprise DSAR/consent intake inside Claims.
- **Business & Engineering Reasoning:** Prevents Key Vault quota/throttling failures, eliminates petabyte WORM re-encryption on annual key rotation, and keeps Claims focused on executing local legal-hold checks and DEK destruction.

---

### Entry `D7-14` (Phase 2): Kafka Broker Sizing, Operational Resilience & Cross-Reference (`ADR-001` → `ADR-007`/`D4`)
- **Prompt / Task Objective:** Clarify where physical Kafka broker counts, broker-level noisy-neighbor quotas, operational resilience (`broker.rack`, `unclean.leader.election`), and FinOps SKU sizing belong.
- **Summary of AI Output:** Kept logical backbone/partitioning/client quotas in `ADR-001` with an explicit cross-reference to `ADR-007` and `D4_InfrastructureDesign` (`INF-G5`) for physical broker count (`3–6` brokers across 3 AZs), `75 MB/s` cluster replication write + `50 MB/s` egress capacity math, `unclean.leader.election.enable = false`, broker disk/CPU ceilings, Prometheus ISR alerts, and Cluster Linking/MM2 DR.
- **Accepted As-Is:** *(Pending final human confirmation of `ADR-001` and upcoming `ADR-007`)*
- **Challenged / Overridden:** Ensured `ADR-001` does not omit physical broker sizing/resilience accountability by explicitly seeding those requirements into `ADR-007` and `D4`.
- **Business & Engineering Reasoning:** Aligns directly with Chubb's `D4` key question (*"What is the Kafka node sizing rationale?"*) and `INF-G5` while keeping `ADR-001` cleanly focused on event backbone architecture.

---

### Entry `D7-15` (Phase 2): Enterprise Data Office (`Snowflake` / Data Mesh) & Target C4 Refresh Cadence
- **Prompt / Task Objective:** Question whether ADLS Gen2 + Medallion Lakehouse duplicates an Enterprise Data Architecture Office platform (e.g., Snowflake) and decide when Target-State C4 diagrams should be updated to reflect Phase 1–2 architectural refinements.
- **Summary of AI Output:** Scoped `Data Mesh` (`DAT-G1`) cleanly between Claims (owning low-latency `Redis` fraud features, ADLS Gen2 Parquet/Delta landing/ML extracts, and published Claims Domain Data Products) and the Enterprise Data Architecture Office (operating AS-IS `Snowflake on Azure` / Corporate EDW for cross-LOB BI); added a **Phase 3A C4 Synchronization Checklist** to `D1_ArchitectureOverview.md`.
- **Accepted As-Is:** Agreed to defer Target C4 L2 diagram re-drawing until **Phase 3A** (right after `ADR-007` locks) rather than regenerating diagrams after every individual ADR.
- **Challenged / Overridden:** Challenged full Medallion enterprise warehouse ownership inside Claims so the boundary with an Enterprise Data Office (`Snowflake`) is realistic while still satisfying Chubb's mandatory `DAT-B3`, `DAT-G1`, `DAT-G2`, and `DAT-G3` rubric items.
- **Business & Engineering Reasoning:** Prevents duplicate enterprise BI warehouse build-out, protects `DAT` scoring (15% weight), and avoids wasteful diagram churn during Phase 2 ADR debates while guaranteeing `D1` receives a single synchronized Target C4 L1/L2 baseline in Phase 3A.

---

### Entry `D7-16` (Phase 2 — `ADR-001`): 1:1 Decision-to-Consequence Alignment, Resulting Principles, Fitness Functions & Revisit Triggers
- **Prompt / Task Objective:** Restructure `ADR-001` so multiple coupled decisions map cleanly 1:1 to their alternatives and trade-offs, graduate cross-team rules (like sync-vs-async boundaries) into `D1` Principles, and add Architectural Fitness Functions and Revisit When triggers.
- **Summary of AI Output:** Regrouped `ADR-001` into `D1.1`–`D1.4`, added two-part Alternatives Considered (Table A platform + Table B sub-decisions), added a 1:1 Consequences & Trade-Offs Matrix, promoted **Resulting Principles (`PRN-09` Async-First Cross-Context Events vs. Strict-SLA Sync Gate)** into `D1_ArchitectureOverview.md`, added 4 CI/runtime Architectural Fitness Functions (`APP-G4`) and 4 objective Revisit When triggers, and codified this Michael Nygard+ structure in `AGENTS.md` for `ADR-002`–`ADR-007`.
- **Accepted As-Is:** Accepted `ADR-001` cleanly (`25/50 MB/s` quotas, `claim_id` partitioning, `1–6` Key Vault KEKs + `subject_dek_registry`, `raw_payload_hash`, MCDA `4.45/5.00`). *(Note: `D7-10`..`D7-17` marked Accepted on 2026-12-20).*
- **Challenged / Overridden:** Rejected flat, unlinked Consequences lists and missing governance triggers; separated ADR *decisions* from durable cross-squad *principles/guidelines* that graduate into `D1`.
- **Business & Engineering Reasoning:** Makes ADR trade-offs auditable at a glance (maximizing `APP`/`INT` multiplier quality), enforces decisions continuously via CI/runtime fitness gates, and gives leadership clear thresholds for switching from Shared Enterprise Kafka to Dedicated Confluent Cloud.

---

### Entry `D7-17` (Phase 2 — `ADR-001`): Weighted Decision Matrix (MCDA) & Cloud-Agnostic Portability (`PRN-10`)
- **Prompt / Task Objective:** Replace subjective prose preferences with a weighted scoring framework factoring capabilities/features, ease of use, scalability, license OpEx, initial CapEx, enterprise skills, strategic alignment, operating model/ownership, tenancy, and **cloud-agnostic portability while cloud-native**.
- **Summary of AI Output:** Added **Table A.1 — Weighted Decision Matrix (MCDA, `100%` weights across 6 criteria)** to `ADR-001` (`Shared Enterprise Kafka 4.45` > `Dedicated Confluent Cloud 4.10` > `Event Hubs 3.45` > `Strimzi 2.95` > `Service Bus + Event Grid 2.75`), graduated **Cloud-Native Portability & Open-Standard Exit Readiness (`PRN-10`)** into `D1_ArchitectureOverview.md`, and codified Weighted MCDA scoring into `AGENTS.md` for `ADR-002`–`ADR-007`.
- **Accepted As-Is:** *(Pending human review of criteria weights `25/15/15/15/15/15` and `ADR-001` sign-off)*
- **Challenged / Overridden:** Elevated **Portability / Cloud-Agnostic open standards** (`15%` weight) as an explicit differentiator favoring Managed Apache Kafka over proprietary Azure messaging (`Event Hubs` / `Service Bus`), aligning directly with EU DORA cloud-exit expectations.
- **Business & Engineering Reasoning:** Removes subjective bias from architecture reviews, gives executives an auditable financial/operational scorecard (`CapEx/OpEx` + `Operating Model` + `Skills`), and keeps `Dedicated Confluent Cloud` objectively positioned as the `#2` fallback.

---

### Entry `D7-18` (Phase 2 — `ADR-002`): Bounded Context Decomposition, Repo Topology, Hybrid Saga & Core Stack
- **Prompt / Task Objective:** Draft `ADR-002` in Michael Nygard+ MCDA format evaluating Macro-domain (Modular Monolith) vs. Micro-domain (15+ Nano-services) vs. Right-Sized Domain (5 contexts / 4 squads), Monorepo vs. Context-Aligned Multi-Repo, Hybrid Saga & eventual consistency, and standardized runtime/embedded rules.
- **Summary of AI Output:** Created `docs/D6_ADRs/ADR-002-bounded-contexts-team-topology.md` (`4.70` Right-Sized 5 Contexts/6 Repos > `3.05` Modular Monolith > `2.55` Micro-Domain Nano-Services), harmonized deployable unit counts (`10 permanent + 1 transitional strangler ACL = 11 units`) across `bounded-contexts.yaml` & `adr-register.yaml`, graduated **`PRN-11` (Workflow Eventual-Consistency & Saga Compensation)** into `D1_ArchitectureOverview.md`, and synced `D2`/`D3` seeds.
- **Accepted As-Is:** Accepted `ADR-002` cleanly on 2026-12-20 (`5` Bounded Contexts / `4` Squads, `11→10` units, `6` Context-Aligned Repos, `Java 21/Spring Boot 3 + Python 3.12` + Git-embedded rules). *(See `D7-19` and `D7-20` for human challenges incorporated prior to sign-off.)*
- **Challenged / Overridden:** Challenged Saga pod durability (`D7-19`), pattern-specific MCDA criteria (`D7-19`), and explicit Orchestration vs. Choreography decisioning (`D7-20`) prior to accepting `ADR-002`.
- **Business & Engineering Reasoning:** Aligns service granularity directly to 60 engineers / 4 squads (`APP-S4`), eliminates chatty cross-context RPCs threatening `NFR-03-Read-Latency-200ms` & `NFR-06-Fraud-Latency-300ms`, isolates SOX `CODEOWNERS` to `claims-ledger`, and avoids standalone BRMS scope creep.

---

### Entry `D7-19` (Phase 2 — `ADR-002`): Stateless Saga Pods + Pattern-Specific MCDA Criteria
- **Prompt / Task Objective:** Challenge how `claims-adjudication-command-service` handles complete pod loss/retries if described as a "stateful Process Manager," and replace software-vendor MCDA criteria (CapEx/OpEx/Portability) with criteria tailored to an **Architecture Pattern & Team Topology** decision.
- **Summary of AI Output:** Clarified `D2.3` as **stateless horizontally scaled AKS pods backed by durable PostgreSQL Saga state** (`saga_state`, `event_version`, `deadline_at`), post-DB-commit Kafka offset commits, `processed_event_ids` idempotency, and a `SELECT ... FOR UPDATE SKIP LOCKED` timeout sweeper for complete instance-loss recovery; rebuilt `Table A.1` with 6 pattern/strategy criteria (`Conway's Law 25%`, `Latency/Burst Isolation 20%`, `Domain Cohesion 20%`, `Ops/CI/CD Overhead 15%`, `SOX Blast-Radius 10%`, `18-Month Evolvability 10%` → Right-Sized `4.85` > Monolith `2.65` > Nano-Services `1.95`); updated `AGENTS.md` to require decision-tailored MCDA criteria on every ADR.
- **Accepted As-Is:** Accepted `ADR-002` cleanly (`4.85/5.00` pattern MCDA, stateless AKS Process-Manager pods + durable PostgreSQL Saga state). *(Phase 2 Sign-Off Complete — 2026-12-20).*
- **Challenged / Overridden:** Rejected in-memory "stateful pod" framing (`12-Factor App` violation) and rejected copying tech-choice MCDA criteria blindly across pattern/strategy ADRs.
- **Business & Engineering Reasoning:** Ensures AKS pod evictions or AZ outages lose zero in-flight claims workflows and makes `ADR-002`'s MCDA scorecard genuinely relevant to organizational and domain-boundary trade-offs.

---

### Entry `D7-20` (Phase 2 — `ADR-002`): Saga Pattern Decisioning Points — Orchestration vs. Choreography
- **Prompt / Task Objective:** Make the choice between the two Saga styles (**Orchestration** vs. **Choreography**) an explicit set of decisioning points with a structured side-by-side comparison and rationale in `ADR-002`.
- **Summary of AI Output:** Added **Table B.1 (Side-by-Side Saga Comparison: Pure Orchestration vs. Pure Choreography vs. Scoped Hybrid)** and **Table B.2 (5-Criterion Weighted MCDA for Saga Selection)** to `ADR-002` (`4.85` Scoped Hybrid > `3.95` Pure Orchestration > `2.50` Pure Choreography), explicitly proving why **Orchestration** is selected for the core claims lifecycle (`saga_state` visibility, `deadline_at` adjuster SLA escalation, deterministic `PAYMENT_VOIDED` compensations) while **Choreography** is reserved exclusively for non-blocking downstream subscribers (CRM, Fraud Features, Data Mesh, Partner alerts); synced `PRN-11` (`D1`) and `D2` Section 3.
- **Accepted As-Is:** Accepted `ADR-002` cleanly (`4.85/5.00` Scoped Hybrid > `3.95` Pure Orchestration > `2.50` Pure Choreography). *(Phase 2 Sign-Off Complete — 2026-12-20).*
- **Challenged / Overridden:** Elevated Saga Orchestration vs. Choreography from a brief sub-decision row into first-class decisioning criteria and a verifiable comparison matrix.
- **Business & Engineering Reasoning:** Prevents readers or ArchEval assessors from viewing "Hybrid Saga" as hand-waving; draws an unambiguous boundary between what `claims-adjudication` orchestrates and what downstream contexts choreograph.

---

### Entry `D7-21` (Phase 2 — `ADR-003`): `PolicyMaster` Mainframe Integration, CDC Tooling & Bitemporal `PolicySnapshot` ODS
- **Prompt / Task Objective:** Draft `ADR-003` in Michael Nygard+ MCDA format resolving `PolicyMaster` COBOL mainframe integration, comparing `IBM CDC (IIDR)` vs. `Debezium` vs. `Kafka Streams` role, designing bitemporal Date-of-Loss (`valid_time`/`system_time`) verification, and bounding same-day inception fallback.
- **Summary of AI Output:** Created `docs/D6_ADRs/ADR-003-policymaster-integration.md` evaluating all 4 options (`4.70` Event-Driven Hybrid CDC ACL > `3.55` Nightly Batch ETL > `3.20` OSS Debezium > `2.35` Sync ExpressRoute CICS/IMS) using mainframe-tailored MCDA criteria; separated Stage 1 (`Wave-1 Delta → IBM IIDR` for z/OS, distinguishing from `ClaimsCore` SQL Server Debezium in `ADR-006`) from Stage 2 (`Kafka Streams` EBCDIC/`COMP-3` → ACORD translation inside `policymaster-acl-service`); specified `<= 25 req/s` / `500ms` circuit-broken fallback degrading to `202 Accepted` + `COVERAGE_VERIFICATION_PENDING`; graduated `PRN-12` and refined `PRN-03` in `D1`, syncing `D2`/`D5`.
- **Accepted As-Is:** Accepted `ADR-003` cleanly on 2026-12-20 (`Wave-1 Delta → IBM IIDR + Kafka Streams → Bitemporal PolicySnapshot ODS + <= 25 req/s CB fallback`, `4.70/5.00`). *(See `D7-22` for bitemporal DB comparison incorporated prior to sign-off.)*
- **Challenged / Overridden:** Challenged whether bitemporal storage required a dedicated DB (`D7-22`) prior to accepting `ADR-003`.
- **Business & Engineering Reasoning:** Shields z/OS MIPS and `99.9%` intake availability during `500`-concurrent CAT surges (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`), avoids hallucinating native OSS Debezium support for z/OS VSAM/IMS, and delivers `< 25ms` Date-of-Loss reads (`NFR-03-Read-Latency-200ms`).

---

### Entry `D7-22` (Phase 2 — `ADR-003`): Dedicated Bitemporal Database Evaluation vs. PostgreSQL `tstzrange`
- **Prompt / Task Objective:** Evaluate whether ProtectYou's bitemporal `PolicySnapshot` requirement justifies a dedicated bitemporal database engine instead of PostgreSQL.
- **Summary of AI Output:** Updated `ADR-003` (`D3.3`, `Table B.1`, and `Revisit When` #5) with an explicit comparison of **PostgreSQL `tstzrange` + `btree_gist` (`EXCLUDE USING GIST`)** against **XTDB**, **IBM Db2 LUW**, **Azure SQL Database (`SYSTEM_VERSIONED`)**, and **MarkLogic**, quantifying `~10–30M` snapshot rows/year (`~5–15 GB/yr`) and defining a `> 100M` temporal mutations/year revisit trigger.
- **Accepted As-Is:** Accepted `ADR-003` cleanly (`PostgreSQL tstzrange + btree_gist` selected over `XTDB`/`IBM Db2 LUW`/`Azure SQL`/`MarkLogic`). *(Phase 2 Sign-Off Complete — 2026-12-20).*
- **Challenged / Overridden:** Challenged defaulting to PostgreSQL without documenting dedicated bitemporal DB trade-offs (`XTDB`, SQL:2011 engines) and storage-level overlap constraints (`btree_gist`).
- **Business & Engineering Reasoning:** Prevents adding a 4th database engine (and DR/licensing burden) for moderate claims-snapshot volumes while proving to reviewers that dedicated bitemporal technologies were consciously assessed.

---

### Entry `D7-23` (Phase 2 — `ADR-004`): Polyglot Persistence, CAP, Primary–Replica vs. CQRS & Crypto-Shredding
- **Prompt / Task Objective:** Draft `ADR-004` in Michael Nygard+ MCDA format evaluating operational persistence (`PostgreSQL` vs. `MongoDB` vs. `Cassandra` vs. `Cosmos DB` vs. `Azure SQL`), CAP guarantees, Primary–Replica vs. Scoped CQRS, `market_id` sharding/RLS, `10-year` retention tiering, and GDPR immutability (`Crypto-Shredding` vs. `Externalized PII Vault` vs. `Log Compaction` vs. `WORM Rewrite`).
- **Summary of AI Output:** Created `docs/D6_ADRs/ADR-004-polyglot-persistence-event-sourcing.md` with two tailored MCDA scorecards (`Table A.1` Persistence: PostgreSQL Polyglot `4.80` > Single Azure SQL `3.65` > MongoDB `3.50` > Cosmos DB `3.15` > Cassandra `2.75`; `Table B.2` Immutability/GDPR: Envelope Crypto-Shredding `4.90` > Externalized PII Vault `3.95` > Log Compaction `2.25` > Rewrite `2.10`), defined `LIST(market_id) -> RANGE(submitted_month) -> HASH(claim_id)` partitioning + `RLS`, finalized `PRN-01`/`PRN-05` + added `PRN-13` in `D1`, and synced `D3`/`D5`.
- **Accepted As-Is:** Accepted `ADR-004` cleanly on 2026-12-20 (`5` Context-Dedicated PostgreSQL Flexible Servers + `JSONB` + Read Replicas + Scoped CQRS + `LIST/RANGE/HASH` `RLS` `4.80/5.00`; Envelope Crypto-Shredding `4.90/5.00`). *(See `D7-24` for physical instance clarification incorporated prior to sign-off.)*
- **Challenged / Overridden:** Challenged ambiguous "shared Flexible Servers / isolated schemas" wording (`D7-24`) prior to accepting `ADR-004`.
- **Business & Engineering Reasoning:** Protects strict `CP` double-entry financial ledger accuracy (`INDEMNITY`/`ALAE`) while limiting CQRS overhead solely to `claims-adjudication` workbench reads (`<= 200ms` P95), avoiding `5x` physical DB cluster cost across 6 markets and resolving GDPR vs. 10-year WORM cleanly.

---

### Entry `D7-24` (Phase 2 — `ADR-004`): Per-Context PostgreSQL Instance Isolation (`pg-claims-*`) vs. Single Monolithic Server
- **Prompt / Task Objective:** Clarify whether "Polyglot / isolated schemas" meant a single PostgreSQL instance across all bounded contexts, and verify where multiple DBs per bounded context are registered.
- **Summary of AI Output:** Updated `ADR-004` (`D4.1`, `Table A.0`, `D4.3`, Consequences) and `00-specs/bounded-contexts.yaml` + `D5` to explicitly lock `5` dedicated PostgreSQL Flexible Server instances (`pg-claims-intake`, `pg-claims-adjudication`, `pg-claims-ledger` SOX tier, `pg-partner-ecosystem`, `pg-privacy-dek-registry`), keeping `MKT-01`–`MKT-06` logically segregated inside each context instance rather than building `1` monolithic DB or `24+` market clusters.
- **Accepted As-Is:** Accepted `ADR-004` cleanly (`5` dedicated PostgreSQL Flexible Server instances `pg-claims-*` + `pg-privacy-dek-registry`). *(Phase 2 Sign-Off Complete — 2026-12-20).*
- **Challenged / Overridden:** Challenged ambiguous "isolated schemas per context" wording that risked implying a shared single-instance database bottleneck across `claims-intake` CAT surges and SOX `claims-ledger`.
- **Business & Engineering Reasoning:** Prevents `500`-concurrent CAT FNOL bursts from starving financial ledger IOPS (`NFR-02-Throughput-500-Concurrent`), enforces physical SOX blast-radius isolation (`SEC-S5`), and isolates `subject_dek_registry` under SoD.

---

## Upcoming Phases (Placeholders Updated Incrementally)
- **Phase 2 (`D6_ADRs`):** Individual human-challenge entries for `ADR-001` through `ADR-007` as each ADR is drafted and reviewed.
- **Phase 3 (`D1`–`D5` + Contracts & Visuals):** Deliverable synthesis challenges, FinOps Azure Calculator verification overrides, and diagram/schema refinements.
- **Phase 4 (Shadow ArchEval & Packaging):** Adversarial rubric audit findings (`scripts/verify_submission.py`) and final remediation log.
