# D1 — Architecture Overview Document (ProtectYou Insurance)

> `[WORKING DRAFT — Phase 1 Seed | Finalized in Phase 3A after ADR-001..ADR-007]`  
> This living draft captures Phase 1 architecture baselines, TOGAF-style principles, ecosystem scope boundaries, and design debates so zero context is lost prior to Phase 3A synthesis.

---

## 1. Executive Context & Immutable Baseline
- **Scope:** Modernise `ClaimsCore` (Java EE 2009, SQL Server 2016), Legacy DMS ingestion, manual fraud review, SFTP partner coupling, and overnight batch reporting across **6 regional markets (`MKT-01`–`MKT-06`)**, **~850,000 Motor & Property claims/year**, **60 engineers / 4 squads** (fortnightly release cycle), **18-month migration horizon** on **Microsoft Azure**.
- **Binding NFRs:** `NFR-01` (`99.9%` intake availability), `NFR-02` (`500` concurrent CAT submissions), `NFR-03` (`<= 200ms` P95 read at APIM), `NFR-04` (`RTO <= 4h`, `RPO <= 1h`), `NFR-05` (zero-trust service-to-service), `NFR-06` (`<= 300ms` fraud scoring), `NFR-07` (`10-year` retention + immutable audit log), `NFR-08` (encryption at rest/in transit + field-level PII encryption).

---

## 2. TOGAF-Style Architecture Principles & Guidelines *(Seeded from Phase 0–1 Debates)*

| Principle ID | Principle / Guideline | Architectural Direction & Rationale | Concrete Guardrail & Trade-Off |
| :--- | :--- | :--- | :--- |
| **`PRN-01`** | **Immutability-by-Design & PII Crypto-Shredding** | Reconcile 10-year immutable Kafka/WORM audit logs (`NFR-07`) with GDPR erasure (`NFR-08`, `JRN-06-GDPR-Erasure-Retention`). | Envelope encryption (Key Vault KEK + per-subject DEK); destroy DEK on verified erasure (`SubjectErased`) instead of Kafka log compaction or topic rewriting. Zero plaintext PII in Kafka keys, headers, or DLQs. **Trade-off:** Requires DEK cache invalidation & `legal_hold_flag` orchestration. |
| **`PRN-02`** | **Compute Selection: Pre-Warmed AKS vs. Serverless (Functions/ACA)** | Match Azure compute to latency/burst SLAs vs. FinOps efficiency (`ADR-007`). | **Use AKS (pre-warmed earmarked pools)** for latency/CAT-burst services (`fnol-intake-service` `NFR-01`/`02`, `claims-adjudication` `NFR-03`, `claims-ledger`, `fraud-scoring-service` `NFR-06 <= 300ms`). **Use Serverless (Azure Functions / Container Apps) or AKS Spot pools** for async/SFTP/batch jobs (`partner-gateway-acl` SFTP ingest, async doc post-processing, SOX daily batch recon). **Trade-off:** Hybrid runtime tooling vs. idle VM spend. |
| **`PRN-03`** | **Bitemporal Date-of-Loss Coverage Verification** | Coverage, limits, perils, and deductibles MUST be evaluated against terms active on `LossEvent.date_of_loss`, not FNOL date (`ADR-003`). | Track both `valid_time` (`effective_from`/`to`) and `system_time` (`recorded_from`/`to`) in `PolicySnapshot` ODS for SOX audit reproducibility and retroactive endorsements. **Trade-off:** Larger snapshot storage and temporal query indexing. |
| **`PRN-04`** | **Right-Sized Bounded Contexts, Context-Aligned Repos & No Chatty RPCs** | Align 5 bounded contexts to 4 squads (`60` engineers) to avoid nano-service sprawl (`ADR-002`). | Cross-context communication is coarse-grained and asynchronous via Kafka; synchronous RPC is restricted to strict low-latency gates (`fraud-scoring-service <= 280ms` CB). Context-aligned repos enforce physical boundaries & SOX `CODEOWNERS` (vs. Monorepo atomic PRs). **Trade-off:** Eventual consistency across contexts requires idempotency and Saga compensations. |
| **`PRN-05`** | **Strict `CP` ACID Financial Ledger vs. Scoped CQRS** | Financial accuracy (`INDEMNITY`/`ALAE`) cannot tolerate stale reads (`ADR-004`). | `claims-ledger` uses strict ACID `CP` reads/writes; CQRS (`claim_read_view`) is scoped to `claims-adjudication` for `<= 200ms` cross-context workbench reads (`NFR-03`), while single-context reads use Primary–Replica offloading. |
| **`PRN-06`** | **80/15/5 Automation & Human-Attributed Authority** | Accelerate routine claims (`JRN-01-STP-Claims-Intake`) without violating licensed adjuster regulation. | ~80% straightforward claims clear via STP; `CoverageDenied` and above-cap reserves (`PER-03-Claims-Adjuster`) MUST record an authenticated human `actor_id` in `claim_event_stream`. Fraud ML never auto-denies. |
| **`PRN-07`** | **Zero-Trust Everywhere & Enterprise Scope Discipline** | No implicit network trust (`NFR-05`); avoid enterprise platform rewrite creep. | Strict Istio mTLS + Private Endpoints + Entra ID RBAC (`PER-01`–`PER-07`). Adjacent systems (CCaaS/Genesys, CRM, Billing, Sales/Broker Portal, Commissions, Corporate EDW, ERP/GL) remain AS-IS; standalone BRMS is out of scope. |
| **`PRN-08`** | **Shared Enterprise Platform Consumption with Earmarked CAT Capacity** | Leverage Enterprise Platform team's shared multi-tenant AKS control plane and shared Enterprise Kafka cluster (`ADR-001`, `ADR-007`) to cut base infrastructure FinOps spend. | Consume shared AKS & Kafka with strict namespace isolation, `NetworkPolicies`, `ResourceQuotas`, **earmarked minimum-capacity AKS node pools** for latency-critical Claims pods (`fnol-intake`, `adjudication`, `ledger`, `fraud-scoring`), and **Kafka client throughput quotas**. **Trade-off:** Slight compromise on absolute physical isolation vs. major FinOps savings, requiring noisy-neighbor capacity testing under `NFR-02`. |

---

## 3. Current-State & Target-State C4 Views *(Phase 1 Locked Visuals)*
- **Current State:** `diagrams/src/c4-current-state.mmd` (`diagrams/rendered/c4-current-state.svg`)
- **Target C4 Level 1 (System Context):** `diagrams/src/c4-l1-system-context.mmd` (`diagrams/rendered/c4-l1-system-context.svg`)
- **Target C4 Level 2 (Containers & 4-Squad Topology):** `diagrams/src/c4-l2-containers.mmd` (`diagrams/rendered/c4-l2-containers.svg`)
- `[WORKING DRAFT: Phase 3A will insert full Diagram-to-Text Parity tables, Domain Relationship & Cardinality diagram (Phase 3C), Target Tech Stack & Observability/DORA section, ACORD domain narrative, and ADR-001..ADR-007 synthesis.]`

---

## 4. Target Tech Stack, Observability & Migration Seeds *(To Finalize in Phase 3A)*
- `[WORKING DRAFT — Tech Stack Seed]`: Standardized runtime across `Squad 1–4` transactional services (e.g., JVM/Spring Boot 3) + Python ML worker for `fraud-intelligence`, running on Enterprise Platform Shared AKS (earmarked Claims pools) + Serverless (Azure Functions/ACA) or Spot for async/batch, PostgreSQL Flexible Server (range/hash partitioned by `market_id`/`submitted_month`/`claim_id` + RLS), Redis Enterprise, Shared Enterprise Kafka backbone (`claim_id` partitions), Azure Blob WORM, ADLS Gen2/Delta Lake.
- `[WORKING DRAFT — Observability & DORA Seed]`: OpenTelemetry (`traceparent` + tokenized `correlation_id`) → Azure Monitor / Log Analytics + Azure Managed Prometheus & Grafana + Microsoft Sentinel SIEM + DORA metrics tracking across 4 squads' fortnightly release cadence.
- `[WORKING DRAFT — Migration Seed (ADR-003, ADR-006)]`: 18-month Strangler-Fig rollout, Market-by-Market waves starting with `MKT-01` Motor STP new FNOLs (`JRN-01-STP-Claims-Intake`) + natural drain of legacy open claims in `ClaimsCore` (`Debezium` SQL Server 2016 CDC + echo suppression), paired with `PolicyMaster` `IBM CDC (IIDR)` / interim nightly ETL → `Kafka Streams` → `PolicySnapshot` ODS, explicit Go/No-Go criteria, and rollback triggers.
