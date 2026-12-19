# ProtectYou Insurance — Claims Modernisation Architecture (`AGENTS.md`)

This repository contains the **Docs-as-Code** architecture submission for the **Chubb Engineering Center of Innovation (CECI) — Senior Solution Architect Take-Home Assessment** (*ProtectYou Insurance — Claims Modernisation Initiative*).

Every Antigravity session operating in this workspace MUST follow these rules without exception.

---

## 1. AI-DLC Phase Gates & Workflow Discipline

Work progresses strictly through gated phases. **Do not skip ahead.**

| Phase | Scope | Gate Condition to Advance |
| :--- | :--- | :--- |
| **Phase 0: Grounding (Freeze Requirements)** *(Current Baseline)* | `AGENTS.md`, `00-specs/nfr-matrix.yaml`, `00-specs/rubric-checklist.yaml`, `00-specs/bounded-contexts.yaml`, `00-specs/personas-and-journeys.yaml` | Human review & `[baseline]` Git commit of frozen specs |
| **Phase 1: Current State, Target Concept & ADR Identification** | `00-specs/market-assumptions.md`, Current-State C4 diagram (`diagrams/src/c4-current-state.mmd`), Proposed Target-State C4 L1/L2 diagrams (`diagrams/src/c4-l1-system-context.mmd`, `diagrams/src/c4-l2-containers.mmd`), and ADR Register (`00-specs/adr-register.yaml` listing required key design decisions) | Human sign-off on current-state baseline, target architecture direction, and the prioritized list of ADRs to decide |
| **Phase 2: ADR Finalization (`D6_ADRs`)** | `docs/D6_ADRs/ADR-001`..`ADR-008` in Michael Nygard format + human challenges logged in `docs/D7_AIJournal/D7_AIWorkingJournal.md` | All ADRs complete with alternatives, trade-offs, and human-challenge sign-off in `D7` |
| **Phase 3A: `D1` Architecture Overview** | `docs/D1_ArchitectureOverview/D1_ArchitectureOverview.md` (synthesized from Phase 1 C4 baselines and Phase 2 finalized ADRs) | `D1` reviewed as the cohesive anchor narrative before downstream deliverables |
| **Phase 3B: Downstream Deliverables (`D2`–`D5`)** | `docs/D2_IntegrationBlueprint`, `docs/D3_SecurityArchitecture`, `docs/D4_InfrastructureDesign`, `docs/D5_DataArchitecture` (one deliverable per clean session) | All `D2`–`D5` drafts aligned with `D1`, `00-specs/`, and `D6_ADRs` |
| **Phase 3C: Detailed Contracts, Visuals & Artifacts** | `00-specs/topic-registry.yaml`, `contracts/openapi-claims-v1.yaml`, `contracts/asyncapi-events-v1.yaml`, `contracts/schemas/*`, detailed `.mmd` diagrams (`domain-model-cardinality.mmd` showing bounded context boundaries + ACORD entity parent-child cardinality, sequence, hub-spoke, STRIDE DFD, fraud pipeline), `iac-reference/*`, `finops_model.xlsx`, `nfr_data_traceability.xlsx` | Schemas validate; all Mermaid diagrams render cleanly, pair with text tables, and embed into `D1`–`D5`; Azure SKUs verified |
| **Phase 4: Shadow ArchEval & Release Package** | `scripts/verify_submission.py`, PDFs, `docs/D7_AIJournal/D7_AIWorkingJournal.md`, `README.txt`, submission ZIP | Zero `< 50%` domains; overall `>= 70%` (targeting Gold `>= 85%`); all PDFs have selectable text |

**Hard Rule:** Never draft `D1`–`D5` deliverable prose until Phase 0 (`00-specs/`), Phase 1 (Current/Target C4 + ADR Register), and Phase 2 (`docs/D6_ADRs/` finalization) are locked. Always bring `D1` (`Phase 3A`) to life first before `D2`–`D5` (`Phase 3B`) and detailed contracts/domain visuals (`Phase 3C`).

---

## 2. Single Source of Truth (SSOT) Rules

1. **Read First:** Before drafting any ADR, contract, diagram, or deliverable section, read the relevant files in `00-specs/` (`nfr-matrix.yaml`, `bounded-contexts.yaml`, `personas-and-journeys.yaml`, `rubric-checklist.yaml`, and once created: `market-assumptions.md`, `adr-register.yaml`, `topic-registry.yaml`) and `docs/D6_ADRs/`.
2. **No Invented Identifiers:** Never invent bounded context names, microservice names, squad owners, persona IDs, journey IDs, Kafka topic names, financial ledger enums, or Azure SKUs that are not registered in `00-specs/`. If a new entity is required, register it in `00-specs/` first and record the rationale.
3. **NFR & Persona/Journey Traceability:** Every architectural claim addressing availability, throughput, latency, DR, security, retention, or privacy MUST cite its exact NFR ID (`NFR-01` through `NFR-08`) matching `00-specs/nfr-matrix.yaml`. Every user-facing workflow, RBAC policy, API contract, or sequence diagram MUST reference the registered readable persona IDs (`PER-01-Claimant` .. `PER-07-Finance-Compliance-Regulator`) and journey IDs (`JRN-01-STP-Claims-Intake` .. `JRN-06-GDPR-Erasure-Retention`) in `00-specs/personas-and-journeys.yaml`.
4. **Immutable Scenario Facts:** Never alter baseline facts:
   - Mid-sized P&C insurer across **6 regional markets**, **~850,000 motor and property claims/year**.
   - **60 engineers across 4 squads** (Spotify agile model), **fortnightly release cycle**.
   - Cloud & style mandate: **Microsoft Azure** + **microservices-based** target architecture; **18-month** migration horizon.
   - Legacy estate: `ClaimsCore` (Java EE 2009, on-prem, SQL Server 2016), `PolicyMaster` (COBOL mainframe, nightly ETL), legacy on-prem Document Managment System - DMS (no API layer), SFTP partner exchange, manual fraud review, overnight batch reporting.
   - Compliance: 6-market local insurance regulations, GDPR-equivalent privacy laws, SOX IT General Controls (ITGCs).

---

## 3. Technical Writing & Anti-Slop Rules

1. **Hollow-Adjective & Buzzword Ban:** Never use bare filler terms (`robust`, `seamless`, `scalable`, `resilient`, `best-in-class`, `world-class`, `cutting-edge`, `enterprise-grade`, `modern`, `highly available`, `holistic`, `synergy`, `optimal`, `leverage`, `ensure`) without immediately specifying the concrete **mechanism**, **metric/unit**, **operational limit**, and **protocol** in the same sentence or immediate clause.
2. **Mandatory Trade-Offs:** Never write one-sided praise. Every major architectural choice in `D1`–`D6` MUST explicitly state **at least one concrete operational downside, cost, latency penalty, or complexity accepted** alongside its benefit.
3. **Explicit Assumption & Unverified Tagging:**
   - Tag any assumption covering the 6 unspecified regional markets or unstated legacy metrics with `[ASSUMPTION: <statement>]` (explicitly assumed for assessment purposes).
   - Tag any unverified Azure pricing estimate with `[VERIFY IN AZURE CALCULATOR]` and any other unverified quantitative figure with `[UNVERIFIED]`. All `[VERIFY...]` and `[UNVERIFIED]` tags MUST be resolved prior to Phase 4 packaging.
4. **Structure Over Fluff:** Start every ADR and deliverable section directly with the decision, context, or technical architecture—never open or close with generic executive filler (e.g., *"In today's fast-paced digital insurance landscape..."*).
5. **Diagram-to-Text Parity (ArchEval Protection):** ArchEval parses text from PDFs/DOCX. Every Mermaid diagram MUST be accompanied by a concise Markdown table summarizing its **nodes/containers**, **protocols**, **authentication/encryption**, and **mapped NFR IDs** (or for `domain-model-cardinality.mmd`, **bounded context boundaries, aggregate roots, and parent-child cardinalities**) so zero architectural information is lost if graphics are ignored or OCR'd.
6. **SFIA 9 Level 4/5 Depth:** Write with artifact-level solution accountability (exact APIs, schemas, partition keys, latency budgets, circuit-breaker thresholds, KQL rules, Terraform module boundaries)—not abstract executive prose.
7. **Automated Anti-Slop Gate (`scripts/verify_submission.py`):** Before packaging `dist/`, `verify_submission.py` MUST enforce:
   - Flag any bare occurrence of banned adjectives/verbs lacking a number, unit, or protocol in the same sentence.
   - Fail the build if any unresolved placeholder (`TBD`, `TODO`, `[INSERT]`, `[VERIFY`, `[UNVERIFIED]`) survives into `dist/`.
   - Reject any `NFR-xx`, `PER-xx-*`, `JRN-xx-*`, bounded context, microservice, ledger enum, or Kafka topic in `D1`–`D6` not declared in `00-specs/`.

---

## 4. P&C Insurance Domain & Compliance Guardrails

1. **ACORD Semantic Alignment:** Use ACORD P&C concepts (`Policy`, `Claim`, `LossEvent`, `Party`, `Coverage`, `Vehicle`/`Property`, `DamageEstimate`, `Payment`) as the canonical internal domain model inside Anti-Corruption Layers (ACLs), rather than propagating raw verbose ACORD XML into internal microservice databases.
2. **Bitemporal Date-of-Loss Verification:** Coverage validation MUST evaluate policy terms, limits, endorsements, and deductibles active on the exact **Date of Loss**, not the FNOL submission date or current system date.
3. **Claims Financial Ledger Integrity:** Keep **Indemnity** separate from **Loss Adjustment Expense (LAE)** and track explicit financial transaction types: `RESERVE_SET`, `RESERVE_ADJUSTED`, `INDEMNITY`, `ALAE`, `ULAE_ALLOCATION`, `DEDUCTIBLE`, `SALVAGE_RECOVERY`, `SUBROGATION_RECOVERY`, and `PAYMENT_VOIDED`.
4. **80/15/5 Automation & Adjuster Authority:** Scope Straight-Through Processing (STP) to straightforward intake, triage, and fast-track payouts within explicit monetary/fraud thresholds. **Coverage denials and reserve approvals above automated thresholds MUST remain human-attributed** to licensed adjusters in the immutable audit log.
5. **Crypto-Shredding & Legal Hold Separation:** Distinguish erased PII (via per-subject DEK destruction in Azure Key Vault) from legally mandated 10-year financial ledger records (`NFR-07`) and active legal holds; store zero plaintext PII in Kafka headers or Dead-Letter Queues (DLQs).
6. **Persona-Centric Journey Lens:** Model and verify architecture from the standpoint of the 7 registered personas (`PER-01-Claimant` .. `PER-07-Finance-Compliance-Regulator`) and 6 end-to-end journeys (`JRN-01-STP-Claims-Intake` .. `JRN-06-GDPR-Erasure-Retention`)—using them to validate RBAC boundaries (`D3`), API/event contracts (`D2`), CQRS read models (`D1`/`D5`), and business KPIs (`BIZ`).

---

## 5. `D7` AI Working Journal & Git Conventions

1. **Mandatory D7 Pause:** After generating any ADR (`ADR-001`..`ADR-008`) or deliverable (`D1`–`D5`), pause and append a structured log stub to `docs/D7_AIJournal/D7_AIWorkingJournal.md` capturing:
   - Prompt / Task Objective
   - Summary of AI Output
   - Accepted As-Is
   - Challenged / Overridden *(to be completed or refined on human review)*
   - Business & Engineering Reasoning
2. **Git Commit Prefixes:**
   - `[baseline]` — Locked baseline specs and governance (`AGENTS.md`, `00-specs/*`)
   - `[ai-draft]` — Initial AI-generated ADR, contract, diagram, or deliverable draft
   - `[human-override]` — Manual architectural, business, or NFR challenge/correction (directly mined via `git log --grep="human-override" -p` for `D7`)
   - `[consistency-fix]` — Cross-document drift resolution
   - `[release-package]` — Final verified PDF/XLSX/ZIP packaging

---

## 6. Submission Packaging Contract

Final ZIP archive name: `LASTNAME_FIRSTNAME_SolutionArchitect_CECI_THA.zip`

```text
LASTNAME_FIRSTNAME_SolutionArchitect_CECI_THA.zip
├── D1_ArchitectureOverview/   # PDF/DOCX — APP, BIZ (Mandatory)
├── D2_IntegrationBlueprint/   # PDF/DOCX — INT (Mandatory)
├── D3_SecurityArchitecture/   # PDF/DOCX — SEC (Mandatory)
├── D4_InfrastructureDesign/   # PDF/DOCX (+ optional XLSX FinOps) — INF (Mandatory)
├── D5_DataArchitecture/       # PDF/DOCX (+ optional XLSX traceability) — DAT (Mandatory)
├── D6_ADRs/                   # PDF/DOCX (min 3 ADRs; target ADR-001..ADR-008) — APP, INT multiplier (Mandatory)
├── D7_AIJournal/              # Markdown or PDF — BIZ (Mandatory)
└── README.txt                 # Reviewer orientation & NFR quick-index
```
