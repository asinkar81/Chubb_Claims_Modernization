# D1 — Architecture Overview Document (ProtectYou Insurance)

- **Document Status:** Finalized Phase 3A Anchor Architecture Overview *(Synthesizing `00-specs/` & `ADR-001`–`ADR-007`)*
- **Initiative:** ProtectYou Insurance — Claims Modernisation Initiative (`CECI` Solution Architecture)
- **Primary Rubric Coverage:** `APP-B1`–`APP-G5`, `BIZ-B1`–`BIZ-G4` *(supporting `INT` in `D2`, `SEC` in `D3`, `INF` in `D4`, `DAT` in `D5`, and `ADR-001`–`ADR-007` in `D6`)*

---

## 1. Background Summary & Executive Context

ProtectYou Insurance is a mid-sized Property & Casualty (`P&C`) insurer processing **~850,000 Motor and Property claims/year** (`~2,329` claims/day average; `~65%` Motor / `~35%` Property) across **6 regional markets (`MKT-01`–`MKT-06`)**. Its claims operations run on **`ClaimsCore`**, an on-premises Java EE 2009 monolith backed by SQL Server 2016 (`< 120` concurrent write ceiling), coupled with nightly batch ETL from a COBOL **`PolicyMaster`** mainframe (`<= 24h` coverage staleness), an API-less Legacy Document Management System (`DMS`), manual Special Investigations Unit (`SIU`) fraud spreadsheets, overnight `SFTP` partner file drops (`~70%` partner share), and overnight batch management reporting.

ProtectYou has mandated an **18-month migration horizon** onto **Microsoft Azure** using an **event-driven microservices architecture** delivered by **60 engineers organized into 4 agile Spotify squads (~15 engineers/squad)** shipping on a **fortnightly release cadence**, while complying with `6`-market local insurance statutes, GDPR-equivalent data privacy regulations, and SOX IT General Controls (`ITGCs`).

### Binding Non-Functional Requirements (`00-specs/nfr-matrix.yaml`)
| NFR ID | Target Metric | Primary Mechanism & Limit | Governing ADR(s) |
| :--- | :--- | :--- | :--- |
| **`NFR-01-Availability-99.9`** | `99.9%` claims submission API (`<= 43.8m/mo`) | `3`-AZ AKS earmarked intake pools, `Transactional Outbox` (`202 Accepted`), circuit-broken `PolicySnapshot` & `280ms` fraud fallback | `ADR-001`, `ADR-003`, `ADR-005`, `ADR-007` |
| **`NFR-02-Throughput-500-Concurrent`** | `500` concurrent CAT FNOL submissions (`~500–1,000 req/s`) | Shared Enterprise Kafka (`24` intake partitions, `claim_id` key, `25/50 MB/s` quotas), `PgBouncer`, HPA `3->24+` pods | `ADR-001`, `ADR-004`, `ADR-007` |
| **`NFR-03-Read-Latency-200ms`** | `<= 200ms` P95 reads at APIM | `claims-adjudication` CQRS `claim_read_view` (`< 30ms`), `PolicySnapshot` replica + `60s` Redis cache (`< 25ms`) | `ADR-002`, `ADR-003`, `ADR-004` |
| **`NFR-04-DR-RTO4h-RPO1h`** | `RTO <= 4h`, `RPO <= 1h` (single geo-boundary `AMB-02`) | `3`-AZ local HA (`RPO ~0`) + Active-Passive Paired-Region Warm Standby (`PostgreSQL` replicas `RPO <= 15m`, `MM2`, GitOps `RTO <= 2.5h`) | `ADR-004`, `ADR-007` |
| **`NFR-05-Zero-Trust-Security`** | `0%` unauthenticated internal calls | Hub-Spoke Private Endpoints, **Istio `STRICT` mTLS**, Entra OAuth2/OIDC + PIM, Kafka `SASL_OAUTHBEARER` + ACLs | `ADR-001`, `ADR-002`, `ADR-007` |
| **`NFR-06-Fraud-Latency-300ms`** | `<= 300ms` synchronous ML scoring (`280ms` CB) | In-cluster **Java 21 + `ONNX Runtime Java` (`JNI`)** (`<= 120ms`) + `Redis` features (`<= 55ms`) + Git rules (`<= 40ms`) | `ADR-002`, `ADR-005` |
| **`NFR-07-Retention-10yr-Audit`** | `10-year` retention + immutable audit log | `AuditEventStream` SHA-256 hash chain, append-only `ledger_entries`, `.onnx` SHA-256 provenance, `Blob Archive WORM` time-lock | `ADR-001`, `ADR-004`, `ADR-005` |
| **`NFR-08-PII-Field-Encryption`** | Encryption at rest/transit + field-level PII | `TLS 1.3` (`SSH-2`/PGP transitional SFTP), CMK AES-256, `1–6` HSM KEKs + `pg-privacy-dek-registry` crypto-shredding | `ADR-001`, `ADR-004` |

---

## 2. Market & Ecosystem Assumptions and Initiative Scope

### 2.1 Six Regional Markets Profile (`00-specs/market-assumptions.md`)
`[ASSUMPTION: ProtectYou operates across 6 regional markets (MKT-01 through MKT-06) under an overarching GDPR/DORA-modeled privacy regime within one Azure regional geography, with localized statutory notices, currency/tax splits, and partner digital maturity.]`

| Market ID | Est. Annual Claims | Motor / Property Mix | CAT Exposure | Regulatory & Partner Profile `[ASSUMPTION]` | Migration Wave (`ADR-006`) |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **`MKT-01`** | ~120,000 (`14%`) | `75%` / `25%` | Low–Moderate | Standard `10-yr` retention, single currency, high repairer REST API readiness | **Wave 1 Pilot** (Months `5–7`, Motor STP first) |
| **`MKT-02`** | ~210,000 (`25%`) | `65%` / `35%` | **High (Coastal)** | Localized statutory notices; primary stress test for `500`-concurrent CAT surges | **Wave 2** (Months `8–10`, `IBM IIDR` active) |
| **`MKT-03`** | ~180,000 (`21%`) | `60%` / `40%` | Moderate | Mandatory `<= 24h` claim acknowledgment SLA & localized `INDEMNITY`/`ALAE` tax split | **Wave 3** (Months `11–12`) |
| **`MKT-04`** | ~140,000 (`16%`) | `70%` / `30%` | Moderate | Heavy third-party bodily-injury legal involvement (`ALAE` + `SUBROGATION_RECOVERY`) | **Wave 4** (Months `12–13`) |
| **`MKT-05`** | ~115,000 (`14%`) | `55%` / `45%` | **High (Flood/Wind)** | Extended overnight `SFTP` repairer dominance requiring transitional `Blob Native SFTP v2` bridge | **Wave 5** (Months `14–15`) |
| **`MKT-06`** | ~85,000 (`10%`) | `65%` / `35%` | Low | Strict cross-border PII transfer scrutiny enforced via `LIST(market_id)` `RLS` + dedicated market KEK/DEK scoping | **Wave 6** (Months `15–16`) |
| **Total** | **~850,000 / yr** | **~65% / ~35%** | **500 Concurrent** | **All `6` markets enforce `10-year` immutable retention (`NFR-07-Retention-10yr-Audit`) and GDPR erasure (`NFR-08-PII-Field-Encryption`)** | **`18`-Month Horizon** |

### 2.2 Core Operational, CAT Surge & Shared-Platform Assumptions
- **CAT Storm Surge (`AMB-01`):** `[ASSUMPTION: "500 concurrent claim submissions" represents 500 simultaneous in-flight FNOL POST requests (~500–1,000 req/s burst) sustained over multi-hour CAT storms, accompanied by 5x read-status polling from claimants and contact-center staff.]`
- **`80/15/5` Claims Complexity Split:** `[ASSUMPTION: ~80% of Motor/Property claims are straightforward low-severity losses eligible for automated Straight-Through Processing (STP); ~15% require licensed human adjuster adjudication; ~5% involve total loss, bodily injury, legal litigation, or SIU fraud escalation.]`
- **Staggered Evidence Arrival:** `[ASSUMPTION: Initial FNOL captures minimal loss facts, while photos, police reports, and itemized estimates arrive asynchronously over 24–72 hours via FNOLSupplemented and DocumentAttached events.]`
- **Single Geopolitical Failover Boundary (`AMB-02`):** `[ASSUMPTION: MKT-01 through MKT-06 operate inside one Azure regional geography (e.g., EU/EEA), allowing 3-AZ Primary HA plus active-passive Paired-Region DR for NFR-04-DR-RTO4h-RPO1h without violating cross-border residency laws.]`
- **Shared Enterprise Platform Team (`ADR-001`, `ADR-007`):** `[ASSUMPTION: An Enterprise Platform Engineering team provides shared Hub networking, shared multi-tenant AKS control plane, and Shared Enterprise Kafka clusters; Claims enforces dedicated namespaces, ResourceQuotas, earmarked 3-AZ AKS node pools, and Kafka client quotas to contain noisy-neighbor CAT risk.]`

### 2.3 Initiative Scope Boundaries & AS-IS Enterprise Ecosystem
| Domain / System | Initiative Scope | Architectural Boundary & Target Integration Pattern | Downstream Reference |
| :--- | :--- | :--- | :--- |
| **`ClaimsCore` (Java EE 2009 / SQL Server 2016)** | **In Scope (Full Replacement)** | Replaced market-by-market across Months `5–18` via `claimscore-strangler-acl` (`Debezium` CDC + echo suppression); open claims drain naturally; Month-17 tail extraction before shutdown | `ADR-006`, `D2` §4, `D1` §10 |
| **Legacy DMS Ingestion, Manual Fraud, SFTP Batch & Batch BI** | **In Scope (Replaced)** | Replaced by `document-service` (`Blob WORM` + historical DMS read-through ACL), `fraud-intelligence` dual-path ONNX/GPU pipeline, `Blob Native SFTP v2` bridge retiring by Month `18`, and `ADLS Gen2` Medallion streams | `ADR-001`, `ADR-005`, `D4` §1.2, `D5` §4 |
| **`PolicyMaster` (z/OS COBOL Mainframe)** | **AS-IS (Retained; ACL Retrofitted)** | Protected by permanent `policymaster-acl-service` (`Wave-1` Delta → `IBM IIDR` CDC + `Kafka Streams` → bitemporal `PolicySnapshot` ODS + `<= 25 req/s` ExpressRoute CB fallback) | `ADR-003`, `D2` §4, `D5` §3 |
| **CCaaS (`Genesys`), CRM, Sales/Broker Portals & Commissions** | **AS-IS (Out of Scope; API/Event Retrofit)** | Consumes APIM `OAuth2/OIDC` REST APIs (`<= 200ms` reads, `POST /v1/claims/fnol`) and Kafka lifecycle events / Purview Gold Data Products; never owns adjudication state | `00-specs/market-assumptions.md` §4, `D2` §4 |
| **Enterprise Billing, ERP / GL & Banking Rails** | **AS-IS (Out of Scope; Contract Retrofit)** | Policy grace/delinquency flows into `PolicySnapshot`; `claims-ledger` dispatches idempotent `PaymentInstruction` messages and `$0.00`-variance daily SOX GL batches | `ADR-004`, `D2` §4, `D3` §5 |
| **Enterprise Data Office (`Snowflake` EDW) & Consent Hub** | **AS-IS (Out of Scope; Data Mesh / Event Retrofit)** | Claims publishes Purview-governed Delta/Parquet domain data products (`DAT-G1`) instead of building a rival warehouse; AS-IS Consent Hub publishes `SubjectErasureRequested` on `claims.privacy.erasure.v1` | `ADR-001`, `D3` §3, `D5` §4 |
| **Standalone Commercial BRMS (`Drools`/`ODM`) & Commercial MFT** | **Explicitly Excluded (`No Scope Creep`)** | STP/fraud rules live as Git-versioned declarative policies (`PRN-06`); transitional SFTP runs on `Azure Blob Native SFTP v2 + Functions/ACA` (`D4` §1.2) rather than commercial MFT VMs | `00-specs/market-assumptions.md` §4, `D4` §1.2 |

### 2.4 Functional & NFR Traceability Cross-Reference Matrix (`FR` + `NFR`)
| Requirement ID | Requirement Summary & SLA / Guardrail | Owner Context & Persona(s) / Journey(s) | Verification & Primary Deliverable(s) |
| :--- | :--- | :--- | :--- |
| **`FR-01` Multi-Channel FNOL & `24–72h` Evidence** | Idempotent FNOL acceptance (`202 Accepted`), staggered photos/reports (`DocumentAttached` → `Blob WORM`), historical DMS fallback | `claims-intake` (`PER-01-Claimant`, `PER-02-Intake-Agent`, `JRN-01-STP-Claims-Intake`, `JRN-02-CAT-Storm-Intake`) | OpenAPI `POST /v1/claims/fnol` (`D2`), `Blob WORM` (`D5`), `ADR-001` |
| **`FR-02` Bitemporal Date-of-Loss Coverage Check** | Evaluate limits/endorsements/billing active on exact `LossEvent.date_of_loss` + retroactive endorsement emission | `claims-intake` (`PER-02-Intake-Agent`, `PER-03-Claims-Adjuster`, `JRN-01-STP-Claims-Intake`, `JRN-03-Adjuster-Adjudication`) | PostgreSQL `tstzrange`+`btree_gist` (`ADR-003`, `D5`), `D2` |
| **`FR-03` Dual-Path Fraud Scoring & SIU Holds** | Sync tabular ORT (`0–1000`, `<= 300ms`, `280ms` CB) + async quantized GPU CNN/NLP + blind-index ring graph (`15–60m` cool-down) | `fraud-intelligence` (`PER-04-SIU-Investigator`, `JRN-04-Fraud-Escalation-SIU`) | CI `ONNX` latency profile + `model_sha256` stamp (`ADR-005`, `D5`) |
| **`FR-04` `80/15/5` Saga Adjudication & Tail Reopen** | STP auto-approval within caps (`~80%`); licensed adjuster queue (`~15%`/`~5%`); human `actor_id` for denials/reopenings | `claims-adjudication` (`PER-03-Claims-Adjuster`, `PER-06-Legal-Recovery-Partner`, `JRN-03-Adjuster-Adjudication`, `JRN-05-Litigation-Recovery`) | Saga sweeper + `claim_event_stream` SHA-256 (`ADR-002`, `D2`) |
| **`FR-05` `CP` Double-Entry Ledger & SOX Controls** | Strict separation of `INDEMNITY`, `ALAE`, `ULAE_ALLOCATION`, `DEDUCTIBLE`, `SALVAGE_RECOVERY`, `SUBROGATION_RECOVERY`, `PAYMENT_VOIDED`; maker-checker `SoD` | `claims-ledger` (`PER-07-Finance-Compliance-Regulator`, `PER-03-Claims-Adjuster`, `JRN-05-Litigation-Recovery`) | `pg-claims-ledger` zero `UPDATE/DELETE` + `$0.00` `IPE` (`ADR-004`, `D3`) |
| **`FR-06` Partner Dispatch & Transitional SFTP** | Dispatches, `DamageEstimate` ingestion, counsel fee vs. repair invoice classification via APIM + `18`-month Blob SFTP bridge | `partner-ecosystem` (`PER-05-Repairer-Surveyor`, `PER-06-Legal-Recovery-Partner`, `JRN-02-CAT-Storm-Intake`, `JRN-05-Litigation-Recovery`) | Defender scan + OpenPGP decrypt + Static NAT IP (`D2`, `D4`) |
| **`NFR-01-Availability-99.9`** – **`NFR-08-PII-Field-Encryption`** | `99.9%` API; `500` CAT concurrency; `<= 200ms` reads; `RTO <= 4h`/`RPO <= 1h`; Zero-Trust mTLS; `<= 300ms` ML; `10-yr` WORM; HSM DEK crypto-shredding | All `5` Bounded Contexts (`PER-01-Claimant`..`PER-07-Finance-Compliance-Regulator`; `JRN-01-STP-Claims-Intake`..`JRN-06-GDPR-Erasure-Retention`) | `k6` `500`-VU gates, Chaos GameDays, Sentinel KQL, SHA-256 audits (`D2`–`D6`) |

---

## 3. Personas & End-to-End Claims Journeys Involved (`00-specs/personas-and-journeys.yaml`)

All architecture views, APIs, RBAC policies, and sequence diagrams are anchored in **`7` registered user personas** and **`6` end-to-end claims journeys**:

### 3.1 Personas Involved (`PER-01-Claimant` – `PER-07-Finance-Compliance-Regulator`)
| Persona ID | Stakeholder Role | Identity & Auth Model | Primary Contexts | Core Goals & Architectural / SOX Obligations |
| :--- | :--- | :--- | :--- | :--- |
| **`PER-01-Claimant`** | **Policyholder / Claimant** *(External Customer, Motor & Property)* | Microsoft Entra External ID (`OAuth2/OIDC`) via APIM | `claims-intake`, `claims-adjudication` | Submit FNOL rapidly during CAT surges, upload `24–72h` staggered photos/reports, track claim status, receive same-day STP payouts, and exercise GDPR erasure rights. |
| **`PER-02-Intake-Agent`** | **FNOL Intake / Contact Center Agent** *(Internal Staff via CCaaS)* | Microsoft Entra ID `OAuth2/OIDC` + market-scoped RBAC | `claims-intake` | Capture phone-assisted FNOLs with partial initial data during storm peaks and verify Date-of-Loss terms against `PolicySnapshot`. |
| **`PER-03-Claims-Adjuster`** | **Licensed Claims Adjuster** *(Tier 1 & Senior Complex)* | Entra ID + Tiered RBAC/ABAC (`market_id`, monetary caps) | `claims-adjudication`, `claims-ledger`, `partner-ecosystem` | Handle `~15%` assisted & `~5%` complex claims via `<= 200ms` unified workbench views; hold sole legal authority to record human-attributed `CoverageDenied`, above-cap reserves, and tail reopenings. |
| **`PER-04-SIU-Investigator`** | **Special Investigations Unit (SIU) / Fraud Investigator** | Entra ID + Privileged Identity Management (`PIM`) | `fraud-intelligence`, `claims-adjudication` | Inspect `HIGH` real-time referrals (`FraudHighRiskFlagged`) and async cross-claim ring alerts (`FraudRingAlertRaised`) with reason codes, and place fraud holds blocking STP payouts or premature DEK erasure. |
| **`PER-05-Repairer-Surveyor`** | **Repairer & Independent Field Surveyor** *(Motor Garages, Contractors, Assessors)* | APIM OAuth2 Client Creds / mTLS + `18`-mo SFTP bridge | `partner-ecosystem`, `claims-intake` | Receive structured dispatches (`RepairerAssigned`), submit `DamageEstimate` payloads, and route repair invoices to `INDEMNITY` vs. surveyor fees to `ALAE`. |
| **`PER-06-Legal-Recovery-Partner`** | **External Legal Counsel & Recovery Vendor** | Entra ID B2B / Partner API OAuth2 + mTLS (claim-scoped) | `partner-ecosystem`, `claims-adjudication`, `claims-ledger` | Manage litigated claims (`ClaimReopened`), bill defense fees (`ALAE`), enforce active `legal_hold_flag` against GDPR shredding, and post salvage/third-party recoveries. |
| **`PER-07-Finance-Compliance-Regulator`** | **Finance Controller, Compliance / DPO & Statutory Regulator** | Entra ID `PIM` + SOX Segregation of Duties / Signed APIs | `claims-ledger`, `claims-adjudication`, `fraud-intelligence`, `partner-ecosystem` | Reconcile `INDEMNITY`/`ALAE`/`ULAE_ALLOCATION` and SOX `IPE` controls (`$0.00` variance), execute GDPR DEK destruction (`SubjectErased`), and inspect `10-year` Purview lineage/audit logs. |

### 3.2 End-to-End Claims Journeys Involved (`JRN-01-STP-Claims-Intake` – `JRN-06-GDPR-Erasure-Retention`)
| Journey ID | Journey Scope & Volume Profile | Participating Personas | End-to-End Flow & Target Outcome |
| :--- | :--- | :--- | :--- |
| **`JRN-01-STP-Claims-Intake`** | **Straight-Through Processing (STP) — Same-Day Settlement** (`~80%` routine claims) | `PER-01-Claimant`, `PER-02-Intake-Agent`, `PER-05-Repairer-Surveyor` | Idempotent FNOL → bitemporal `PolicySnapshot` check on `LossEvent.date_of_loss` → `<= 300ms` fraud `LOW` → `StraightThroughApproved` → `ReserveSet` & `INDEMNITY` payout (net of `DEDUCTIBLE`) same day. |
| **`JRN-02-CAT-Storm-Intake`** | **Catastrophe (CAT) Storm Surge & Staggered Evidence** (`500` concurrent burst) | `PER-01-Claimant`, `PER-02-Intake-Agent`, `PER-05-Repairer-Surveyor`, `PER-03-Claims-Adjuster` | Absorbs `500` concurrent FNOL POSTs via APIM + `24`-partition Kafka (`0%` dropped claims), accepts `24–72h` delayed photos (`FNOLSupplemented`/`DocumentAttached` → `Blob WORM`), and ingests surveyor/repairer estimates. |
| **`JRN-03-Adjuster-Adjudication`** | **Adjuster-Managed Complex Claim & Reserve Governance** (`~15%` assisted / `~5%` complex) | `PER-01-Claimant`, `PER-03-Claims-Adjuster`, `PER-05-Repairer-Surveyor`, `PER-06-Legal-Recovery-Partner` | Routes non-STP claims into `adjuster_task_queue`, serves CQRS `claim_read_view` in `<= 200ms` P95, enforces SOX maker-checker above-cap reserves, and binds human `actor_id` to every `CoverageDenied`. |
| **`JRN-04-Fraud-Escalation-SIU`** | **Real-Time Fraud Escalation & Async Ring Detection** (`0–1000` risk score) | `PER-01-Claimant`, `PER-04-SIU-Investigator`, `PER-03-Claims-Adjuster` | `HIGH` sync ONNX score (or `280ms` CB fallback `FRAUD_SCORE_PENDING_ASYNC`) halts auto-payout; async Path 2 GPU photo/NLP + blind-index graph detects organized rings within `15–60m` cool-down for SIU action. |
| **`JRN-05-Litigation-Recovery`** | **Tail Litigation Reopening, Subrogation & Salvage** (Post-closure & complex BI) | `PER-06-Legal-Recovery-Partner`, `PER-05-Repairer-Surveyor`, `PER-03-Claims-Adjuster`, `PER-07-Finance-Compliance-Regulator` | Reopens closed claims (`LegalNoticeReceived` → `ClaimReopened`), sets `legal_hold_flag`, splits counsel fees (`ALAE`) from injury/damage awards (`INDEMNITY`), and posts `SALVAGE_RECOVERY` / `SUBROGATION_RECOVERY`. |
| **`JRN-06-GDPR-Erasure-Retention`** | **GDPR Subject Erasure vs. `10`-Year Financial Retention** (Privacy compliance) | `PER-01-Claimant`, `PER-07-Finance-Compliance-Regulator`, `PER-04-SIU-Investigator`, `PER-06-Legal-Recovery-Partner` | Consent Hub emits `SubjectErasureRequested`; DPO checks `legal_hold_flag=false`, deletes `(subject_id, claim_id)` DEK in `pg-privacy-dek-registry` (`SubjectErased`), rendering PII unrecoverable while keeping `10-yr` non-PII ledgers intact. |

---

## 4. Current-State Architecture Baseline (`C4 L1` Diagram & Limitations)

ProtectYou's legacy landscape couples direct synchronous calls into monolithic `ClaimsCore` (`Java EE 2009`, `< 120` concurrent writes on SQL Server 2016), nightly `PolicyMaster` COBOL ETL (`<= 24h` coverage staleness), an API-less Legacy DMS file store, `~70%` overnight SFTP partner drops, manual SIU spreadsheets, and overnight batch BI extracts.

![Current-State Legacy Architecture (C4 L1 Baseline)](../../diagrams/rendered/c4-current-state.png)

#### Table 4.1 — Current-State Architecture Diagram-to-Text Parity Summary
| Node / Element | Protocol / Runtime | Auth / Encryption & Constraint | Limitation Addressed & Mapped NFR(s) |
| :--- | :--- | :--- | :--- |
| **`ClaimsCore` Monolith & SQL Server 2016** | Java EE 2009 on-prem / single SQL Server 2016 DB | Basic perimeter firewall / shared legacy DB credentials | Single-DB lock contention (`< 120` concurrent); `60` engineers blocked on monolithic releases (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`) |
| **`PolicyMaster` COBOL Mainframe** | Nightly flat-file / batch ETL to `ClaimsCore` | On-prem LAN/WAN (`0` event-driven bitemporal ODS) | `<= 24h` staleness on same-day inceptions; synchronous lookup risks MIPS overload (`NFR-03-Read-Latency-200ms`) |
| **Legacy On-Premises DMS** | SMB network shares + raw SQL file pointers | File-server ACLs (`0` REST API or WORM time-lock) | Blocks digital `24–72h` uploads & `10-year` immutable compliance (`NFR-07-Retention-10yr-Audit`) |
| **Partner SFTP & Manual Fraud Spreadsheets** | Overnight `SSH-2` CSV/XML & manual BI SQL extracts | Unscanned file drops & plaintext report exports | Delayed repair estimates, undetected fraud rings, and PII erasure complexity (`NFR-06-Fraud-Latency-300ms`, `NFR-08-PII-Field-Encryption`) |

---

## 5. Proposed Approach & Architecture Principles and Guidelines (`PRN-01`–`PRN-15`)

### 5.1 Architectural Modernization Approach (`5` Cohesive Pillars)
To replace `ClaimsCore` safely in `18` months without rewriting adjacent enterprise systems (`PolicyMaster`, CCaaS, CRM, Billing, `Snowflake` EDW, Consent Hub, ERP), ProtectYou applies five architectural pillars grounded in `ADR-001`–`ADR-007`:
1. **Domain-Aligned Event Backbone & Zero-PII Envelopes (`ADR-001`):** Isolate `5` domain contexts over **Shared Enterprise Kafka** (`24` intake partitions, `25/50 MB/s` client quotas, `Transactional Outbox`, `BACKWARD_TRANSITIVE` schemas), stripping `100%` of plaintext PII from Kafka keys, headers, and DLQs (`NFR-08-PII-Field-Encryption`).
2. **Right-Sized Bounded Contexts & Single-Stack Java 21 (`ADR-002` + `D7-26` Override):** Partition `60` engineers (`4` squads) across `11` deployable units (`5` context repos + `1` `contracts-and-gitops` repo, tapering to `10` at Month `18`) standardized 100% on **Java 21 / Spring Boot 3**, avoiding nano-service RPC tax and dual Python/Java production operations.
3. **Bitemporal Mainframe Decoupling (`ADR-003`):** Shield COBOL `PolicyMaster` behind `policymaster-acl-service` (`Wave-1` Delta → `IBM CDC IIDR` + `Kafka Streams` → PostgreSQL `tstzrange` + `btree_gist` `PolicySnapshot` ODS), eliminating mainframe reads on `~99.5%+` of traffic while preserving exact **`LossEvent.date_of_loss`** accuracy.
4. **Disciplined Polyglot Persistence, Dual-Path Fraud & Crypto-Shredding (`ADR-004`, `ADR-005`):** Match consistency models to domain risk (`CP` ACID `pg-claims-ledger` with zero `UPDATE`/`DELETE`; Scoped CQRS `claim_read_view` for `<= 200ms` reads; `Redis Enterprise` + `Java 21 ONNX JNI` tabular ML `<= 300ms` + async GPU DL ring pipeline; `1–6` HSM KEKs + `pg-privacy-dek-registry` reconciling GDPR erasure with `10-yr` `Blob WORM`).
5. **Incremental Strangler-Fig & Shared Hybrid Azure Landing Zone (`ADR-006`, `ADR-007`):** Cut over new FNOLs market-by-market (`MKT-01`–`MKT-06`) with natural drain of open legacy claims (`Debezium` + echo suppression), `< 15 min` APIM rollback, `$0.00` SOX `IPE`, and `3`-AZ earmarked AKS + Serverless/Spot + Paired-Region DR (`RTO <= 4h`, `RPO <= 1h`).

### 5.2 Architecture Principles and Guidelines (`PRN-01`–`PRN-15` Grouped by Theme)

#### Theme A — Application & Integration Principles (`PRN-04`, `PRN-06`, `PRN-09`, `PRN-11`)
| Principle ID | Principle / Guideline | Architectural Rationale | Concrete Guardrail & Accepted Trade-Off |
| :--- | :--- | :--- | :--- |
| **`PRN-04`** | **Right-Sized Bounded Contexts & 6-Repo Topology** | Align `5` bounded contexts to `4` squads (`60` engineers) to prevent nano-service RPC latency (`ADR-002` `4.85`). | `11` deployable units tapering to `10` at Month 18 (`claimscore-strangler-acl` sunset); `5` context repos + `1` `contracts-and-gitops` repo isolating SOX `CODEOWNERS` on `claims-ledger`. **Trade-off:** Cross-repo PRs for shared schema evolution. |
| **`PRN-06`** | **80/15/5 Automation & Human-Attributed Authority** | Accelerate routine STP claims (`JRN-01-STP-Claims-Intake`) while meeting licensed-adjuster law (`ADR-002`, `ADR-005`). | `~80%` routine claims clear STP; `CoverageDenied` and above-cap reserves MUST record an authenticated human `PER-03-Claims-Adjuster` `actor_id`. Fraud ML (`0–1000`) pauses STP for `PER-04-SIU-Investigator` and **never** auto-denies. **Trade-off:** Manual queue staffing for `~20%` assisted/complex/SIU claims. |
| **`PRN-09`** | **Async-First Cross-Context Events vs. Strict-SLA Sync Gate** | Isolate `ClaimsCore`/`PolicyMaster` and absorb `500` CAT bursts (`ADR-001`). | Async Kafka (`Transactional Outbox` + `Idempotent Consumers` + `BACKWARD_TRANSITIVE`); sync REST/gRPC limited to north-south APIM reads (`NFR-03-Read-Latency-200ms`), `<= 300ms` fraud scoring (`NFR-06-Fraud-Latency-300ms`), and `claims-ledger` `CP` checks. Fail-closed ACL DLQ + `raw_payload_hash`. **Trade-off:** Eventual consistency & Saga compensations. |
| **`PRN-11`** | **Workflow Eventual Consistency & Scoped Saga Compensation** | Coordinate cross-context claim flows without distributed `2PC` locks (`ADR-002` `4.85`). | **Orchestrated Saga** (`claims-adjudication` stateless AKS pods + PostgreSQL `saga_state` + `SKIP LOCKED` sweeper) for core lifecycle + **Choreography** strictly for downstream subscribers; `202 Accepted`/`ETag` primary fallback + `PAYMENT_VOIDED` reversals. **Trade-off:** Explicit compensation & deadline-sweeper engineering. |

#### Theme B — Data & AI Principles (`PRN-03`, `PRN-05`, `PRN-12`, `PRN-13`, `PRN-14`)
| Principle ID | Principle / Guideline | Architectural Rationale | Concrete Guardrail & Accepted Trade-Off |
| :--- | :--- | :--- | :--- |
| **`PRN-03`** | **Bitemporal Date-of-Loss Coverage Verification** | Verify terms active on `LossEvent.date_of_loss`, never FNOL submission date (`ADR-003` `4.70`). | Dual PostgreSQL `tstzrange` + `btree_gist` exclusion axes (`valid_time` + `system_time`) in `PolicySnapshot` ODS; emit `PolicyEndorsementRetroactivelyUpdated` on late changes; `<= 25 req/s` CB ExpressRoute fallback. **Trade-off:** Larger GiST index footprint & temporary `COVERAGE_VERIFICATION_PENDING` on CB open. |
| **`PRN-05`** | **Strict `CP` ACID Financial Ledger vs. Scoped CQRS** | Financial balances (`INDEMNITY`/`ALAE`) cannot accept stale CQRS reads (`ADR-004` `4.80`). | `pg-claims-ledger` uses `SERIALIZABLE`/`REPEATABLE READ` `CP` reads/writes (`zero UPDATE/DELETE` grants); PostgreSQL Read Replicas serve flat single-context reads (`claims-intake`); CQRS `claim_read_view` (`< 500ms` lag) serves `<= 200ms` workbench reads (`claims-adjudication`). **Trade-off:** Projection-lag UX handling & blue-green projection rebuilds. |
| **`PRN-12`** | **Purpose-Fit CDC Selection (`z/OS Mainframe vs. RDBMS`)** | Match CDC engine to source database internals (`ADR-003`, `ADR-006`). | **IBM CDC (`IIDR`)** for `PolicyMaster` z/OS VSAM/IMS/Db2-for-z/OS (bridged in Wave 1 via incremental ETL) vs. **OSS Debezium** for `ClaimsCore` SQL Server 2016, translated behind `ACL` + `Kafka Streams`. **Trade-off:** Dual CDC tooling & IIDR OpEx vs. zero fragile scraping. |
| **`PRN-13`** | **Logical Market Segregation via Partitioning + RLS** | Isolate `MKT-01`–`MKT-06` data without `6x` physical cluster proliferation (`ADR-004`). | `5` context-dedicated PostgreSQL Flexible Servers (`pg-claims-*` + `pg-privacy-dek-registry`), each partitioned by `LIST(market_id)` → `RANGE(submitted_month)` → `HASH(claim_id)` with PostgreSQL **Row-Level Security (`RLS`)**. **Trade-off:** Shared IOPS governance inside each context server. |
| **`PRN-14`** | **Sync Tabular CPU ML (`<= 300ms`) + Async Unstructured GPU DL & `10`-Yr Provenance** | Meet `<= 300ms` fraud SLA (`NFR-06-Fraud-Latency-300ms`) and `10`-yr auditability (`NFR-07-Retention-10yr-Audit`) without blocking CAT bursts (`ADR-005` `4.90`, `D7-26`/`D7-30`). | Run structured **tabular** models synchronously on CPU AKS (**Single-Stack Java 21 + `ORT` JNI** + `Redis`, `280ms` CB → `FRAUD_SCORE_PENDING_ASYNC`); stamp **`model_id`**, **`model_version`**, and **`model_sha256`** onto every `FraudScored` event (archiving `.onnx` checksums in registry); keep heavier quantized GPU-EP **damage-photo CNNs / police-report NLP**, ring graphs, and consortium checks strictly async over Kafka (`PRN-09`). **Trade-off:** Preprocessing bundled in `.onnx` + `.onnx` registry archival + `15–60m` `MEDIUM` cool-down. |

#### Theme C — Security & Privacy Principles (`PRN-01`, `PRN-07`)
| Principle ID | Principle / Guideline | Architectural Rationale | Concrete Guardrail & Accepted Trade-Off |
| :--- | :--- | :--- | :--- |
| **`PRN-01`** | **Immutability-by-Design & PII Crypto-Shredding** | Reconcile `10-year` immutable Kafka/WORM logs (`NFR-07-Retention-10yr-Audit`) with GDPR erasure (`NFR-08-PII-Field-Encryption`, `JRN-06-GDPR-Erasure-Retention`). | Envelope encryption (`1–6` Key Vault HSM KEKs + `(subject_id, claim_id)` wrapped DEKs in `pg-privacy-dek-registry`); shred DEK upon `SubjectErasureRequested` (`legal_hold_flag=false`); `0%` plaintext PII in Kafka headers/DLQs (`ADR-004` `4.90`). **Trade-off:** Dedicated `pg-privacy-dek-registry` HA ops & cache eviction complexity. |
| **`PRN-07`** | **Zero-Trust Everywhere & Enterprise Scope Discipline** | Enforce `NFR-05-Zero-Trust-Security` without scope creep across AS-IS enterprise systems. | Hub-Spoke Private Endpoints + Istio `STRICT` mTLS + Entra ID RBAC/ABAC (`PER-01-Claimant` .. `PER-07-Finance-Compliance-Regulator`). Keep CCaaS, CRM, Billing, Sales/Broker, Consent Hub, ERP/GL, and `Snowflake` EDW AS-IS (`DAT-G1` Data Mesh feeds); omit standalone BRMS. **Trade-off:** Cross-team interface contracts & Git-embedded rule PRs. |

#### Theme D — Infrastructure & Migration Principles (`PRN-02`, `PRN-08`, `PRN-10`, `PRN-15`)
| Principle ID | Principle / Guideline | Architectural Rationale | Concrete Guardrail & Accepted Trade-Off |
| :--- | :--- | :--- | :--- |
| **`PRN-02`** | **Compute Selection: Pre-Warmed AKS vs. Serverless/Spot** | Match Azure compute to latency/burst SLAs vs. FinOps cost (`ADR-007` `4.85`). | Pre-warmed `3`-AZ earmarked AKS pools for Single-Stack Java 21 latency/CAT services (`fnol-intake`, `adjudication`, `ledger`, `fraud-scoring <= 300ms`); Serverless (`Functions`/`ACA`) or AKS Spot pools for async/SFTP/batch (`INF-G2`). **Trade-off:** Spot eviction retries & platform quota governance vs. `24/7` idle VM cost. |
| **`PRN-08`** | **Shared Enterprise Platform with Earmarked CAT Capacity** | Amortize Kubernetes/Kafka control-plane spend across ProtectYou (`ADR-001` `4.45`, `ADR-007` `4.85`). | Shared Enterprise AKS & Kafka with strict namespaces, `ResourceQuotas`, `PodDisruptionBudgets`, earmarked AKS pools, `3–6` AZ Kafka brokers (`RF=3`, `min.isr=2`, `unclean.leader.election=false`, `<= 60%` CPU/`< 70%` disk ceilings, `25/50 MB/s` quotas). **Trade-off:** Platform SRE upgrade coordination vs. lower TCO. |
| **`PRN-10`** | **Cloud-Native Portability & DORA Exit Readiness** | Prevent proprietary PaaS lock-in while using managed Azure services (`ADR-001`, `ADR-004`, `ADR-005`). | Standardize on Apache Kafka API + Avro, Kubernetes (`AKS`), PostgreSQL, **`ONNX`**, OpenTelemetry, and Terraform (rejecting Service Bus, Event Grid, Cosmos SDK lock-in on core workflows). **Trade-off:** Foregoes minor Azure-native wrappers for Confluent Cloud / multi-cloud portability. |
| **`PRN-15`** | **Incremental Strangler-Fig Coexistence & Natural Drain** | Retire `ClaimsCore` across `18` months without big-bang cutover or reserve corruption (`ADR-006` `4.80`). | Route **new FNOLs** by market wave (`Wave 1 MKT-01` Motor STP → `MKT-02..06`); drain open legacy claims naturally in `ClaimsCore` (`Debezium` + `origin_system` echo suppression); `$0.00` daily SOX IPE parity + `< 15m` APIM rollback (`14d` hypercare). **Trade-off:** Dual-run coexistence across 18 months & Month-17 tail batch. |

---

## 6. Target-State Solution Architecture & Domain Boundaries (`C4 L1`, `C4 L2` & ACORD Model)

### 6.1 End-to-End Target Solution Walkthrough
All inbound channels (`PER-01-Claimant`, `PER-02-Intake-Agent`, Broker Portals, CCaaS) pass through **Azure Front Door WAF (`TLS 1.3`) → VNet-injected Azure APIM**, where **`fnol-intake-service`** checks `Idempotency-Key`, tokenizes claimant identities (`subject_id`) using DEKs wrapped by `1–6` Managed HSM KEKs, commits `Transactional Outbox` rows to `pg-claims-intake`, and returns **`202 Accepted`**. **`policymaster-acl-service`** verifies terms active on exact `LossEvent.date_of_loss` against the bitemporal **`PolicySnapshot` ODS**, while **`document-service`** streams staggered `24–72h` evidence straight to **`Blob WORM`**. Next, **`claims-adjudication-command-service`** orchestrates triage and disbursement: calling **`fraud-scoring-service`** (`Java 21 + ORT JNI` tabular ML + Git rules + Redis features within `<= 300ms`, `280ms` CB) and pairing asynchronously with quantized GPU-EP photo CNN / report NLP / blind-index ring alerts (`fraud-feature-stream-processor`). Approximately `~80%` routine claims settle via automated STP (`claims-ledger-service` `CP` double-entry ledger), while `~20%` complex/assisted/litigated claims flow to `PER-03-Claims-Adjuster` or `PER-04-SIU-Investigator` over a `<= 200ms` CQRS `claim_read_view`, alongside **`partner-gateway-acl-service`** (`APIM` webhooks + transitional `Blob Native SFTP v2`) and Purview-cataloged **`ADLS Gen2 Delta Lake`** Data Mesh feeds to `Snowflake`.

### 6.2 Target System Context — C4 Level 1 (`diagrams/rendered/c4-l1-system-context.png`)
Per official `c4model.com` abstraction rules, Level 1 intentionally depicts the entire `ProtectYou Claims Platform` as **one single software-system boundary** interacting with user personas (`PER-01-Claimant`..`PER-07-Finance-Compliance-Regulator`) and AS-IS external systems (`PolicyMaster`, `ClaimsCore`, `Consent Hub`, `Snowflake`, `Entra`, `ERP`); internal Fraud, Document, ACL microservices, `5x` PostgreSQL Flexible Servers, Redis Enterprise, Kafka, and Blob WORM containers sit inside that boundary and zoom open in **Section 6.3 (C4 Level 2)**.

![Target C4 Level 1 System Context](../../diagrams/rendered/c4-l1-system-context.png)

#### Table 6.1 — C4 Level 1 Diagram-to-Text Parity Summary
| System / Actor Node | Category | Protocol & AuthN / Encryption | Interaction Role & Mapped NFR(s) |
| :--- | :--- | :--- | :--- |
| **`PER-01-Claimant` / `PER-02-Intake-Agent` / `PER-03-Claims-Adjuster` / `PER-04-SIU-Investigator` / `PER-07-Finance-Compliance-Regulator`** | Personas | HTTPS `TLS 1.3` + `Entra External ID` / `Entra ID` JWT / `PIM` | Claims intake, `24–72h` uploads, `<= 200ms` workbench, SIU holds, SOX/GDPR governance (`NFR-01-Availability-99.9`, `NFR-03-Read-Latency-200ms`, `NFR-05-Zero-Trust-Security`) |
| **`PER-05-Repairer-Surveyor` / `PER-06-Legal-Recovery-Partner`** | External Partners | OAuth2 Client Creds / B2B mTLS + Transitional `SSH-2`/OpenPGP SFTP | Dispatches, `DamageEstimate` submissions, legal notices (`ALAE`), salvage/subrogation (`NFR-05-Zero-Trust-Security`, `NFR-08-PII-Field-Encryption`) |
| **ProtectYou Claims Platform** | Target System | Azure `3`-AZ AKS + Kafka + `5x` PostgreSQL + Single-Stack Java 21 | Core `5` bounded contexts (`4` squads, `11 -> 10` units) across `MKT-01`–`MKT-06` (`NFR-01-Availability-99.9`..`NFR-08-PII-Field-Encryption`) |
| **`PolicyMaster` / `ClaimsCore` & Legacy DMS** | Legacy & Transitional | ExpressRoute (`IBM IIDR` + `<= 25 req/s` CB; `Debezium` SQL 2016 + DMS read ACL) | Bitemporal `PolicySnapshot` (`ADR-003`) + 18-month natural-drain strangler coexistence (`ADR-006`) |
| **AS-IS Enterprise Systems** | Out-of-Scope Adjacent | APIM REST, Kafka (`SASL_OAUTHBEARER`), Purview Data Mesh | CCaaS/CRM, Sales/Broker, ERP/GL, Consent Hub (`SubjectErasureRequested`), `Snowflake` EDW (`DAT-G1`) |

### 6.3 Target Container Architecture — C4 Level 2 (`diagrams/rendered/c4-l2-containers.png`)
![Target C4 Level 2 Containers](../../diagrams/rendered/c4-l2-containers.png)

#### Table 6.2 — C4 Level 2 Container-to-Text Parity Summary (`4` Squads / `5` Bounded Contexts)
| Bounded Context (Squad) | Deployment Units (`11 -> 10`) | Datastore(s) & Protocol | Auth / Encryption & Mapped NFR(s) |
| :--- | :--- | :--- | :--- |
| **`claims-intake`** (`Squad 1`, 15 eng) | `fnol-intake-service`, `policymaster-acl-service`, `document-service`, `claimscore-strangler-acl` *(retires Month 18)* | `pg-claims-intake` + Replica (`PostgreSQL 16` + `JSONB` + `tstzrange`), `Blob WORM`, `Redis` (`60s`) | Istio `STRICT` mTLS, `SASL_OAUTHBEARER`, CMK + HSM DEKs (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`) |
| **`claims-adjudication`** (`Squad 2`, 15 eng) | `claims-adjudication-command-service` (Orchestrated Saga PM), `claims-query-projection-service` (`CQRS`) | `pg-claims-adjudication` + Replica (`claim_event_stream`, `saga_state`, `claim_read_view`), `Redis` | mTLS, human `actor_id` enforcement, SHA-256 hash chain (`NFR-03-Read-Latency-200ms`, `NFR-07-Retention-10yr-Audit`) |
| **`claims-ledger`** (`Squad 3`, 15 eng) | `claims-ledger-service`, `claims-payment-disbursement-service` | `pg-claims-ledger` (Dedicated SOX `CP`, zero `UPDATE`/`DELETE`), Spot recon batch | mTLS, SOX 2-approver `CODEOWNERS`, maker-checker `SoD` (`NFR-05-Zero-Trust-Security`, `NFR-07-Retention-10yr-Audit`) |
| **`fraud-intelligence`** (`Squad 4 Pod A`, ~8 eng) | `fraud-scoring-service` (`Java 21 + ONNX JNI`), `fraud-feature-stream-processor` | `Redis Enterprise` (`<= 55ms` counters), `ADLS Gen2 Delta Lake` → `Snowflake` Data Mesh | mTLS gRPC (`280ms` CB), keyed `HMAC-SHA256` blind indexes (`NFR-06-Fraud-Latency-300ms`, `NFR-08-PII-Field-Encryption`) |
| **`partner-ecosystem`** (`Squad 4 Pod B`, ~7 eng) | `partner-gateway-acl-service` (AKS + Functions/ACA SFTP bridge) | `pg-partner-ecosystem`, `Blob WORM` quarantine | OAuth2/mTLS, transitional `SSH-2` + OpenPGP SFTP (`NFR-01-Availability-99.9`, `NFR-05-Zero-Trust-Security`) |
| **Platform Backbone & Privacy** | Shared Enterprise Kafka (`3–6` AZ brokers, `25/50 MB/s`), `Schema Registry`, `Key Vault Managed HSM`, `OTel`/Prometheus/Sentinel | `pg-privacy-dek-registry` (`1–2 GB` SoD DB) + `5–15m` Kafka → `Blob WORM` continuous sink | `1–6` HSM KEKs, `RA-GZRS`, `zero` plaintext PII (`NFR-04-DR-RTO4h-RPO1h`, `NFR-08-PII-Field-Encryption`) |

### 6.4 Domain Boundaries & ACORD Entity Cardinality (`APP-G1`, `BIZ-G1`)
![ACORD Domain Model & Entity Cardinality](../../diagrams/rendered/domain-model-cardinality.png)

ProtectYou aligns internal domain events and ACL boundaries to canonical **ACORD P&C** entities (`Policy`, `Coverage`, `LossEvent`, `Party`, `Vehicle`/`Property`, `Claim`, `DamageEstimate`, `Payment`/`LedgerEntry`) without propagating verbose raw ACORD XML into microservice PostgreSQL tables. `claims-ledger` enforces separation between **`INDEMNITY`**, **`ALAE`**, and **`ULAE_ALLOCATION`** across `9` explicit transaction enums (`RESERVE_SET`, `RESERVE_ADJUSTED`, `INDEMNITY`, `ALAE`, `ULAE_ALLOCATION`, `DEDUCTIBLE`, `SALVAGE_RECOVERY`, `SUBROGATION_RECOVERY`, `PAYMENT_VOIDED`).

#### Table 6.3 — Domain Model Boundaries & Cardinality Parity Table (`APP-G1`, `BIZ-G1`)
| Bounded Context | Aggregate Root(s) (`*`) | Child / Value Entities | Parent–Child Cardinality Rules |
| :--- | :--- | :--- | :--- |
| **`claims-intake`** | `PolicySnapshot*`, `FNOLSubmission*`, `ClaimDocument*` | `Coverage`, `Party` (tokenized `subject_id`), `LossEvent`, `Vehicle`/`Property` | `PolicySnapshot 1 : 1..N Coverage`; `PolicySnapshot 1 : 0..N FNOLSubmission` (at exact `LossEvent.date_of_loss`); `FNOLSubmission 1 : 1 LossEvent`; `FNOLSubmission 1 : 1..N Vehicle/Property`; `FNOLSubmission 1 : 0..N ClaimDocument` (`24–72h` staggered) |
| **`claims-adjudication`** | `Claim*`, `DamageAssessment*` | `SagaState` (`Process Manager`), `AuditEventStream` (`SHA-256` hash-chained) | `FNOLSubmission 1 : 0..1 Claim` (cross-context event); `Claim 1 : 1 SagaState`; `Claim 1 : 1..N AuditEventStream`; `Claim 1 : 0..N DamageAssessment` |
| **`claims-ledger`** | `ClaimLedger*`, `PaymentInstruction*`, `RecoveryCase*` | `LedgerEntry` (`9` typed financial enums) | `Claim 1 : 1 ClaimLedger`; `ClaimLedger 1 : 1..N LedgerEntry` (append-only, reversals via `PAYMENT_VOIDED`); `ClaimLedger 1 : 0..N PaymentInstruction`; `ClaimLedger 1 : 0..N RecoveryCase` (post-closure salvage/subrogation allowed) |
| **`fraud-intelligence`** | `FraudEvaluation*` | `FraudRingCluster` (blind-index connected graph) | `Claim 1 : 1 FraudEvaluation`; `FraudEvaluation 0..N : 0..1 FraudRingCluster` (async Path 2 `FraudRingAlertRaised`) |
| **`partner-ecosystem`** | `PartnerDispatch*` | `DamageEstimate` | `Claim 1 : 0..N PartnerDispatch`; `PartnerDispatch 1 : 0..N DamageEstimate`; `DamageEstimate 1 : 0..1 DamageAssessment` |

---

## 7. Journey Implementation Blueprints & Business KPIs

### 7.1 STP & CAT Storm Surge Sequence (`JRN-01-STP-Claims-Intake`, `JRN-02-CAT-Storm-Intake`)
![STP & CAT Storm Sequence](../../diagrams/rendered/sequence-stp-claim.png)

#### Table 7.1 — STP & CAT Storm Sequence Diagram-to-Text Parity Summary (`JRN-01-STP-Claims-Intake`, `JRN-02-CAT-Storm-Intake`)
| Sequence Step & Actors | Runtime Services & Protocols | Auth / Security Control | Outcome & Mapped NFR(s) |
| :--- | :--- | :--- | :--- |
| **1. Concurrent Intake (`500` Burst)** | `PER-01-Claimant`/`PER-02-Intake-Agent` → APIM (`HTTPS TLS 1.3`) → `fnol-intake-service` (`Idempotency-Key` + `Transactional Outbox`) | `Entra External ID`/`Entra ID` JWT + per-subject DEK encryption | Returns `202 Accepted` immediately; emits `FNOLSubmitted` to `claims.intake.fnol.v1` (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`) |
| **2. Bitemporal Policy & Staggered Evidence** | `policymaster-acl-service` queries `PolicySnapshot` at exact `LossEvent.date_of_loss`; `document-service` uploads photos (`24–72h`) → `Blob WORM` | `Istio STRICT` mTLS + `AES-256 CMK` + `<= 25 req/s` CB | Emits `CoverageVerified` (`claims.intake.coverage.v1`) & `DocumentAttached` (`NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`) |
| **3. Sync Fraud & Orchestrated Saga Payout** | `claims-adjudication-command-service` calls `fraud-scoring-service` (`gRPC mTLS <= 300ms` ORT, `280ms` CB) → `claims-ledger-service` (`CP ACID`) | Zero plaintext PII; `model_sha256` stamp on `FraudScored` | `~80%` routine claims settle via `StraightThroughApproved` → `ReserveSet` → `INDEMNITY` (`PaymentIssued`) (`NFR-06-Fraud-Latency-300ms`) |

### 7.2 Complex Adjuster, SIU Fraud, Tail Litigation & GDPR Erasure Flows (`JRN-03-Adjuster-Adjudication`..`JRN-06-GDPR-Erasure-Retention`)
![Adjuster, SIU Fraud, Litigation & GDPR Erasure Flows](../../diagrams/rendered/journeys-complex-erasure.png)

#### Table 7.2 — Complex, SIU, Litigation & Privacy Journeys Diagram-to-Text Parity Summary (`JRN-03-Adjuster-Adjudication`..`JRN-06-GDPR-Erasure-Retention`)
| Journey ID | Personas & Primary Contexts | Implementation Mechanism & Protocol | NFRs Exercised |
| :--- | :--- | :--- | :--- |
| **`JRN-03-Adjuster-Adjudication`** | `PER-03-Claims-Adjuster` (`claims-adjudication`, `claims-ledger`) | `claims-query-projection-service` serves `claim_read_view` (`<= 200ms` P95); `claims-adjudication-command-service` enforces mandatory human `actor_id` + SOX `SoD` on `CoverageDenied` / above-cap `ReserveAdjusted` (`claims.adjudication.lifecycle.v1` → `claims.ledger.transactions.v1`) | `NFR-03-Read-Latency-200ms`, `NFR-05-Zero-Trust-Security`, `NFR-07-Retention-10yr-Audit` |
| **`JRN-04-Fraud-Escalation-SIU`** | `PER-04-SIU-Investigator` (`fraud-intelligence`, `claims-adjudication`) | Sync Path 1 tabular ORT (`HIGH`) or Async Path 2 GPU CNN/NLP + blind-index ring graph (`FraudRingAlertRaised` within `15–60m` cool-down) emits `claims.fraud.alerts.v1` to freeze STP payout and enable `legal_hold_flag` | `NFR-06-Fraud-Latency-300ms`, `NFR-05-Zero-Trust-Security`, `NFR-07-Retention-10yr-Audit` |
| **`JRN-05-Litigation-Recovery`** | `PER-06-Legal-Recovery-Partner`, `PER-05-Repairer-Surveyor` (`partner-ecosystem`, `claims-ledger`) | APIM mTLS / transitional `Blob Native SFTP v2` (`OpenPGP` + Defender) → `partner-gateway-acl-service` emits `LegalNoticeReceived` on `claims.partner.events.v1`, triggers `ClaimReopened`, sets `legal_hold_flag`, and posts separate `ALAE` / `INDEMNITY` / `SALVAGE_RECOVERY` / `SUBROGATION_RECOVERY` | `NFR-05-Zero-Trust-Security`, `NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption` |
| **`JRN-06-GDPR-Erasure-Retention`** | `PER-01-Claimant`, `PER-07-Finance-Compliance-Regulator` (`cross-cutting-platform`) | AS-IS Consent Hub emits `SubjectErasureRequested` on `claims.privacy.erasure.v1`; DPO confirms `legal_hold_flag=false`, deletes `(subject_id, claim_id)` DEK row in `pg-privacy-dek-registry`, emits `SubjectErased` to evict Redis TTL caches, preserving `10-year` non-PII financial ledgers & WORM hash chains | `NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption` |

### 7.3 Target Business KPIs & Measurement Approach (`BIZ-B1`–`BIZ-G3`)
| Business KPI | Legacy Baseline (`ClaimsCore`) | Target Post-Cutover SLO | Telemetry & Measurement Source |
| :--- | :--- | :--- | :--- |
| **Straight-Through Processing (`STP`) Share** | Manual-heavy triage (`< 25%` automated) | `~80%` routine claims (`JRN-01-STP-Claims-Intake`) | `StraightThroughApproved / ClaimOpened` ratio in `ADLS Gen2` Gold Data Products |
| **Routine Claim Settlement Cycle Time** | Multi-day batch & manual queues | Same-day (`<= 4h–24h` net of cool-down window) | `PaymentIssued.occurred_at - FNOLSubmitted.occurred_at` P50/P95 in `Purview`/`Snowflake` |
| **Fraud Detection Precision vs. Loss Ratio** | Ad-hoc manual SIU spreadsheets | `<= 300ms` real-time catch + ring recovery (`JRN-04-Fraud-Escalation-SIU`) | `PER-04-SIU-Investigator` confirmed-fraud conversion & `PSI <= 0.25` drift (`D5`) |
| **CAT Intake Abandonment Rate (`500` Burst)** | `< 120` concurrent saturation (`HTTP 5xx`) | `0%` dropped FNOL (`>= 99.9%` `202 Accepted`) | APIM synthetic + `500`-VU `k6` pre-prod gate (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`) |

---

## 8. Infrastructure Topology, Resilience, Disaster Recovery & Observability (`D4` Synthesis)

![Hub-Spoke Network, Prod/Non-Prod Segregation & Active-Passive Paired DR](../../diagrams/rendered/hub-spoke-network-dr.png)

ProtectYou deploys on **Microsoft Azure** inside a Hub-Spoke landing zone governed by Management Group Azure Policies and Terraform/OPA guardrails (`D4` Sections 1–4):
- **Prod vs. Non-Prod Isolation (`INF-G1`):** `Production` (`3`-AZ Primary + Paired DR) and `Non-Production` (`Dev`, `QA`, `K6` Pre-Prod) sit in separate Subscriptions with zero VNet peering, isolated Entra ID apps/Key Vaults, and strictly synthetic/anonymized data in `Non-Production` (`0%` Prod PII).
- **North-South vs. East-West Enforcement:** External traffic enters via Front Door `WAF` + `APIM` (`API` ingress) or Azure Firewall IP-allowlisted **Blob Storage Native SFTP (`v2`) + Defender Scan** (`SSH-2`/OpenPGP SFTP ingress), and exits exclusively via spoke `UDR 0.0.0.0/0` → Azure Firewall + **Static NAT Gateway** deterministic outbound IPs. Internal microservice and database traffic stays East-West on `Istio STRICT` mTLS + Calico `NetworkPolicies` + Private Endpoints (`0` public PaaS IPs).
- **Resilience Mechanisms (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`):** `Transactional Outbox` + `202 Accepted` intake buffer, `24`-partition Kafka (`RF=3`, `min.isr=2`, `unclean.leader.election=false`, `25/50 MB/s` client quotas), `280ms` Fraud CB (`FRAUD_SCORE_PENDING_ASYNC`), `500ms` `PolicyMaster` CB (`COVERAGE_VERIFICATION_PENDING`), `PodDisruptionBudgets`, and pre-warmed `3`-AZ `Standard_D8s_v5` AKS pools (`min=3`, `max=24`).
- **HA & Active-Passive Paired-Region DR (`NFR-04-DR-RTO4h-RPO1h`, `AMB-02`):** Local `3`-AZ redundancy absorbs zonal failure in **`< 5 min` (`RPO ~0`)**. Regional failure triggers GitOps Terraform standby AKS scale-up, async PostgreSQL read-replica promotion (`RPO <= 15m`), Kafka Cluster Linking / `MM2` offset cutover (`RPO <= 5m`), `RA-GZRS` Blob WORM access, and Front Door DNS failover within **`1.5–2.5 hours`** (`<= 4h` RTO / `<= 1h` RPO), verified via quarterly Azure Chaos Studio GameDays and OpenTelemetry/Prometheus/Sentinel SIEM telemetry (`D4` §3).

#### Table 8.1 — Hub-Spoke & Resilience Infrastructure Parity Summary
| Zone / Resilience Layer | Azure Components & Protocols | Auth / Encryption & Controls | Role & Mapped NFR(s) |
| :--- | :--- | :--- | :--- |
| **`Prod Hub VNet` (`N-S` Edge)** | Front Door WAF, VNet `APIM`, Azure Firewall, `Static NAT Gateway`, ExpressRoute | `TLS 1.3`, OAuth2/JWT, IP allowlists, FQDN filter, deterministic NAT IPs | Perimeter ingress (`<= 200ms` APIs & `SSH-2` SFTP) & deterministic outbound egress (`NFR-01-Availability-99.9`, `NFR-05-Zero-Trust-Security`) |
| **`Prod Workload & Data Spokes` (`E-W`)** | `3`-AZ AKS (`Java 21`), `Functions/ACA`, `Blob Native SFTP v2`, `5x` PostgreSQL, Kafka (`3–6` brokers), Redis, HSM, Blob WORM | `Istio STRICT` mTLS, Calico policies, Private Endpoints (`0` public IPs), `SASL_OAUTHBEARER`, CMK + `RLS` | Low-latency East-West mesh, dual-path ML, `CP` ledger, crypto-shredding (`NFR-02-Throughput-500-Concurrent`..`NFR-08-PII-Field-Encryption`) |
| **`Non-Production` & `Paired Region DR`** | Isolated `Non-Prod` Hub/Spokes + Warm-Standby Paired DR (`PG` Replicas, `MM2`, `RA-GZRS`, `HSM`) | Policy denies `Prod`–`Non-Prod` peering (`0%` PII); automated DNS failover `< 4h` | `500`-VU `k6` validation & single-geo disaster recovery (`NFR-04-DR-RTO4h-RPO1h`) |

---

## 9. Product-Aligned Operating Model (`60` Engineers / `4` Spotify Squads Front-to-Back)

ProtectYou organizes its **60 engineers into 4 autonomous, product-aligned Spotify squads (~15 engineers each)** practicing full **"you build it, you run it"** front-to-back ownership across APIs, Kafka schemas, databases, Terraform IaC, Sentinel/Prometheus alerts, and fortnightly production releases (`ADR-002`, `PRN-04`):

#### Table 9.1 — Squad Ownership, Repository Boundaries & Ways of Working
| Squad (Headcount) | Bounded Context(s) & Owned Repos | Front-to-Back Product Accountability | Cross-Squad Governance & On-Call Cadence |
| :--- | :--- | :--- | :--- |
| **Squad 1 (`~15` eng): Intake & Legacy Bridge** | `claims-intake` (`claimscore-intake-repo`: `fnol-intake`, `policymaster-acl`, `document`, `claimscore-strangler-acl`) | Owns APIM FNOL ingestion, bitemporal `PolicySnapshot`, `IBM IIDR`/`Debezium` CDC pipelines, `Blob WORM`, and `500`-VU `k6` CAT readiness | Pairs with Enterprise Mainframe team for `IBM IIDR` upgrades; primary tier-1 on-call for FNOL `99.9%` availability SLO |
| **Squad 2 (`~15` eng): Core Adjudication & Adjuster Workbench** | `claims-adjudication` (`claims-adjudication-repo`: Saga PM + CQRS projections) | Owns Orchestrated Saga state machine, adjuster `claim_read_view` (`<= 200ms`), `AuditEventStream` hash chain, and tail claim reopenings | Partners weekly with Claims Operations (`PER-03-Claims-Adjuster`) in UX Guild; owns `NFR-03-Read-Latency-200ms` error budget |
| **Squad 3 (`~15` eng): Claims Financial Ledger & SOX** | `claims-ledger` (`claims-ledger-repo`: ledger + disbursement + Spot recon) | Owns `pg-claims-ledger` `CP` double-entry tables, `INDEMNITY`/`ALAE` split, banking rails, and daily `$0.00` SOX `IPE` reconciliation | Enforces `>= 2` PR approvals (`Squad 3` lead + Finance/SOX `CODEOWNERS`); `P1` reconciliation triage with `PER-07-Finance-Compliance-Regulator` |
| **Squad 4 (`~15` eng): Fraud & Partner Ecosystem (`2` Pods)** | **Pod A (`~8`):** `fraud-intelligence` (`Java 21 + ORT JNI` + stream processor)<br/>**Pod B (`~7`):** `partner-ecosystem` (`partner-gateway-acl` + SFTP/webhooks) | **Pod A** co-owns offline Python/`.onnx` model promotion (`SHA-256` + `PSI <= 0.25` drift) with Data Science & SIU; **Pod B** owns partner REST onboarding & `18`-month SFTP retirement | Bi-weekly Fraud/SIU tuning sync (`PER-04-SIU-Investigator`); monthly Partner Migration Burndown review (`MKT-01`–`MKT-06`) |
| **Cross-Squad Chapter & Platform Alignment** | `contracts-and-gitops` shared repo + Shared Enterprise Platform Team | All `4` squads contribute OpenAPI/AsyncAPI/Avro contracts (`BACKWARD_TRANSITIVE`) and ArgoCD/OPA policies via PRs | Fortnightly release train via trunk-based CI + feature flags; Architecture & Security Guild tracks DORA (`Deployment Frequency`, `Lead Time`, `CFR`, `MTTR`) |

---

## 10. Migration Strategy, Phased Delivery Roadmap & Incremental Business Value

### 10.1 Strangler-Fig Migration Strategy (`ADR-006`)
Rather than attempting a high-risk big-bang cutover (`ADR-006` `1.65/5.00`) or simultaneous 6-market partial slicing (`2.45/5.00`), ProtectYou executes a **market-by-market Strangler-Fig migration (`4.80/5.00`)** over **`18` months**:
1. **Route New FNOLs by Market Wave:** APIM weighted/market routing directs **new FNOLs** for an active wave market to Azure `claims-intake`, while remaining markets stay cleanly on `ClaimsCore`.
2. **Natural Drain Over Big-Bang Data Migration:** Claims already open inside `ClaimsCore` before a market's wave cutover **drain naturally inside `ClaimsCore`** until closure. **OSS `Debezium` (SQL Server 2016 CDC)** replicates closed/historical deltas downstream using `(origin_system, correlation_id, source_tx_seq)` **echo suppression** so bidirectional sync never loops.
3. **`< 15 min` Instant Rollback & Daily `$0.00` SOX `IPE`:** Each wave enters a **`14`-day hypercare** window where daily automated `IPE` scripts prove `$0.00` variance across `INDEMNITY`/`ALAE`/`RESERVE_SET`; any severe defect flips APIM routing back to `ClaimsCore` in `< 15 min`. Only after all `6` markets operate stably in Azure does `Wave 7` (`Months 17–18`) batch-extract remaining long-tail litigated claims (`~1–2%`), disable `Blob Native SFTP`, and retire `ClaimsCore` + `claimscore-strangler-acl`.

### 10.2 Phased Delivery Plan & Incremental Business Value Realization (`6` Phases / `18` Months)
| Delivery Phase & Timeline | Technical Deliverables & Gate | Incremental Business Value Unlocked | Verified KPI / Gate |
| :--- | :--- | :--- | :--- |
| **Phase 0–1: Cloud Foundation & Shadow Parity** (`Months 1–4`) | Hub-Spoke (`Prod`/`Non-Prod`), Shared AKS/Kafka onboarding, `6` repos, Wave-1 `PolicySnapshot` bridge, `ClaimsCore` Debezium shadow stream, CI `k6` pipeline | Zero customer disruption; proves `<= 200ms` CQRS read SLAs, `<= 300ms` fraud ONNX latency, and `$0.00` shadow ledger parity ahead of live traffic | Shadow `k6` (`500` VUs), OPA Policy pass, Chaos AZ drill (`< 5m`) |
| **Wave 1: `MKT-01` Motor STP Pilot** (`Months 5–7`, `~14%` vol) | Live Motor STP FNOLs (`MKT-01`), Sync Path 1 tabular fraud ONNX, same-day `claims-ledger` payouts, `14d` APIM rollback safety net | First live value unlock: cuts `MKT-01` routine Motor settlement cycle from multi-day batch to same-day (`<= 4h–24h`) and shifts triage toward `~80%` STP | `$0.00` daily SOX `IPE` variance across `14d` hypercare; `>= 99.9%` intake |
| **Wave 2: `MKT-02` High-CAT & `IBM IIDR` Activation** (`Months 8–10`, `~25%` vol) | Activate **`IBM CDC (IIDR)`** real-time `PolicyMaster` feed + `MKT-02` coastal Motor/Property + `24`-partition storm autoscaling + Async GPU DL | Eliminates `24h` same-day policy staleness and proves zero-drop CAT surge survival (`500` concurrent submissions) for ProtectYou's largest (`25%`) market | Live `MKT-02` peak burst `HTTP 5xx < 0.1%`; `IBM IIDR` `< 60s` replication lag |
| **Waves 3–4: `MKT-03` & `MKT-04` Complex & Litigation** (`Months 11–13`, `~37%` cum. `76%`) | Localized `<= 24h` acks & tax/levy `INDEMNITY`/`ALAE` split (`MKT-03`); full `PER-06-Legal-Recovery-Partner` reopenings, `ALAE`, and `SUBROGATION_RECOVERY` (`MKT-04`) | Automates statutory acknowledgment compliance (`MKT-03`), captures missed third-party subrogation/salvage recoveries, and enforces litigation `legal_hold_flag` separation (`MKT-04`) | Purview Gold feeds live; `100%` human `actor_id` audit on denials/reserves |
| **Waves 5–6: `MKT-05` & `MKT-06` & SFTP Sunset** (`Months 14–16`, `100%` new FNOLs) | Transitional `Blob Native SFTP v2` bridge (`MKT-05` high SFTP share) + market-scoped `RLS`/KEK isolation (`MKT-06`) + partner API migration burn-down | `100%` of ProtectYou's `~850k/yr` new claims run on cloud-native Azure platform; retires `~70%` overnight batch partner friction | Paired-Region DR GameDay (`RTO <= 2.5h`, `RPO <= 15m`); SFTP partner count `-> 0` |
| **Wave 7: Tail Drain & `ClaimsCore` Decommission** (`Months 17–18`) | Bulk-extract remaining `< 2%` open tail claims into Azure, sunset `claimscore-strangler-acl` & `Debezium`, revoke `Blob SFTP`, turn off `ClaimsCore` | Full legacy decommissioning savings (`~$0` dual-run infrastructure, zero Java EE 2009/SQL 2016 tech debt, unified 10-unit engineering velocity) | Final `$0.00` CFO/SOX sign-off + Legacy VM/SQL shutdown (`11 -> 10` units) |

---

## 11. Consolidated Tech Stack, TCO & Commercial Software Licensing (`finops_model.xlsx`)

### 11.1 Cloud Infrastructure Run-Rate vs. Year-3 Optimization (`D4` §4 & `finops_model.xlsx`)
`[ASSUMPTION: Cloud figures reflect Azure West Europe retail reference baselines modeled in docs/D4_InfrastructureDesign/finops_model.xlsx across AKS, 5x PostgreSQL Flexible Servers, Shared Kafka allocation, Redis Enterprise E10, Hub Networking/APIM/HSM/Sentinel, and RA-GZRS Blob WORM + ADLS Gen2.]`

- **Steady-State Azure Platform Run Rate:** **`$14,850 / mo` (`$178.2k / yr`)** Pay-As-You-Go → **`$10,320 / mo` (`$123.8k / yr`)** by Year 3 via `3`-Year Compute Reserved Instances (`AKS` + `PostgreSQL`), `70%` Spot/Serverless batch offloading, shared Enterprise Kafka/Hub amortization, and `Hot -> Cool (2y) -> Archive WORM (5y)` storage tiering (`~30.5%` net savings; `$345k+` avoided cumulative spend over 3 years).
- **Transitional Dual-Run & SFTP Bridge Delta (Months `1–18`):** Keeping `ClaimsCore` running during Waves `1–6` plus temporary `Azure Blob Native SFTP v2` endpoints (`~$0.30/hr` / `~$219/mo` per active SFTP storage account) adds bounded transitional OpEx that drops to **`$0`** at Month `18`.

### 11.2 Software Licensing Classification (`Commercial Licenses vs. Azure PaaS vs. Open-Source`)
| Category | Components / Software | Licensing & Cost Treatment | Governance / FinOps Rationale |
| :--- | :--- | :--- | :--- |
| **1. Commercial Software Licenses (Existing / Required)** | **`IBM CDC (IIDR)`** (`PolicyMaster` z/OS VSAM/IMS/Db2) | **Licensed Commercial Software** `[ASSUMPTION: Existing IBM z/OS entitlement extended or incremental PVU/capacity license procured for Claims CDC feed]` | Required to parse z/OS mainframe logs cleanly without custom COBOL polling (`ADR-003`) |
| **2. Enterprise Platform Chargeback / Metered PaaS** | **Shared Enterprise Kafka** *(or Confluent Cloud Private Link fallback)*, **Azure Cache for Redis Enterprise (`E10`)**, **Azure Key Vault Managed HSM**, **Microsoft Sentinel**, **Azure API Management (`APIM`)**, **Microsoft Defender for Storage** | **Metered Azure PaaS / Internal Platform Allocation** (captured inside the `$14.85k -> $10.32k/mo` FinOps budget in `D4`) | Amortizes control planes and enterprise security tooling across ProtectYou lines of business (`ADR-001`, `ADR-007`) |
| **3. Zero-License Open-Source Core Stack (`$0` License Fee)** | **Java 21 (Eclipse Temurin / MS OpenJDK)**, **Spring Boot 3**, **`ONNX Runtime Java` (`JNI`)**, **Apache Kafka Streams**, **OSS Debezium (SQL Server 2016)**, **PostgreSQL 16 (`tstzrange`, `btree_gist`, `PgBouncer`, `RLS`)**, **Istio / Calico / OpenTelemetry / OPA / Terraform** | **`$0` Commercial Runtime Licensing** (standard Apache 2.0 / MIT / PostgreSQL OSS licenses; support covered by Azure AKS/PostgreSQL PaaS SLAs) | Eliminates commercial middleware/BPM/ESB seat taxes (`ClaimsCore` Java EE legacy licenses retired at Month `18`) |
| **4. Explicitly Avoided Commercial Licenses** | Separate Enterprise **BRMS** (`Drools`/`IBM ODM`) and dedicated **Commercial MFT** (`GoAnywhere`/`Axway` VMs) | **$0 Procured** (replaced by Git-embedded declarative Java rules and `18`-month `Azure Blob Native SFTP v2`) | Prevents unnecessary fixed vendor license lock-in and OS VM patching drag (`D4` §1.2, `00-specs/market-assumptions.md` §4) |

---

## 12. Governance: RAID Log & Accepted Architecture Decision Records Index (`D6_ADRs`)

### 12.1 Program RAID Log (`Risks`, `Assumptions`, `Issues`, `Dependencies`)
| Type & ID | Description & Architectural Impact | Severity | Concrete Mitigation / Owner & Target Gate |
| :--- | :--- | :---: | :--- |
| **Risk `R-01`** | **Shared Enterprise AKS / Kafka Noisy Neighbor During `500` CAT Surge (`NFR-02-Throughput-500-Concurrent`):** Other enterprise tenants starve Claims pods/brokers during coastal storms (`MKT-02`) | High | Dedicated namespaces, `ResourceQuotas`, `PodDisruptionBudgets`, earmarked `3`-AZ `Standard_D8s_v5` floor (`min=3`), and Kafka `25/50 MB/s` client quotas (`ADR-007`); Confluent Cloud Dedicated fallback trigger (`>= 2` CAT breaches) (**Platform SRE + Squad 1**, Month 4 gate) |
| **Risk `R-02`** | **Mainframe `IBM IIDR` Procurement or CICS/IMS Delay (`ADR-003`):** Late mainframe CDC delivery stalls `Wave 2` (`MKT-02`) same-day endorsement accuracy | High | Decouple `Wave 1` (`MKT-01`, Month `5`) onto incremental Delta batch bridge into `PolicySnapshot` (`PRN-12`), activating `IBM IIDR` cleanly in `Wave 2` (`Month 8`) (**Squad 1 + Mainframe Team**, Month 7 gate) |
| **Risk `R-03`** | **`18`-Month `ClaimsCore` Coexistence Drift (`ADR-006`):** Bidirectional writes corrupt reserves or cause echo loops across open claims | High | Strict single-master ownership (`new FNOL` in Azure vs. `open legacy` drain in `ClaimsCore`), `(origin_system, correlation_id, source_tx_seq)` echo suppression, daily `$0.00` SOX `IPE`, and `< 15m` APIM rollback (`14d` hypercare) (**Squad 1 + Squad 3**, Every Wave) |
| **Assumption `A-01`** | **Single Geopolitical Boundary & Shared Enterprise Platforms (`AMB-02`, `market-assumptions.md`):** `MKT-01`–`MKT-06` permit Primary + Paired-Region DR (`NFR-04-DR-RTO4h-RPO1h`); `Snowflake` EDW, Consent Hub, and CCaaS remain AS-IS | Medium | Logical `LIST(market_id)` + `RLS` + `1–6` market-scoped HSM KEKs isolate `MKT-06` transfers (`ADR-004`); formal legal sign-off locked prior to `Wave 1` provisioning (**Enterprise Legal + Lead Architect**, Month 2) |
| **Issue `I-01`** | **Legacy API-less DMS & `~70%` Overnight Partner SFTP Coupling (`claims-intake`, `partner-ecosystem`):** `PER-05-Repairer-Surveyor` & `PER-06-Legal-Recovery-Partner` cannot immediately move to REST | Medium | Deploy read-through Legacy DMS ACL (`Blob WORM` for `100%` new uploads) + `18`-month **Azure Blob Native SFTP (`v2`) + Defender + OpenPGP** bridge; contractual partner API migration incentives per wave (`MKT-05` last) (**Squad 4 Pod B**, Months 5–16) |
| **Dependency `D-01`** | **Enterprise Consent Hub `SubjectErasureRequested` & Identity Federation (`NFR-05-Zero-Trust-Security`, `NFR-08-PII-Field-Encryption`):** Claims erasure and adjuster SSO depend on AS-IS Consent Hub & Entra ID schemas | Medium | Lock Avro schema (`claims.privacy.erasure.v1`) and Entra ID `PER-01-Claimant`..`PER-07-Finance-Compliance-Regulator` scopes inside `contracts-and-gitops` before `Wave 1` UAT (**Security Architect + Squad 1/2**, Month 3) |

### 12.2 Accepted Architecture Decision Records Index (`docs/D6_ADRs/`)
| ADR ID | Title | Selected Decision Summary | MCDA Winner Score |
| :--- | :--- | :--- | :---: |
| **`ADR-001`** | Event Backbone, Topic Partitioning & Zero-PII Envelopes | Shared Enterprise Kafka (`25/50 MB/s` quotas, Confluent Cloud fallback), `claim_id` partitioning, `BACKWARD_TRANSITIVE`, `raw_payload_hash` | `4.45 / 5.00` |
| **`ADR-002`** | Bounded Contexts, 6-Repo Topology, Saga & Core Stack | `5` contexts / `4` squads (`11->10` units), `6` repos, Scoped Hybrid Saga (`Orchestrated` core + `Choreographed` downstream), Single-Stack Java 21 | `4.85` / `4.85` |
| **`ADR-003`** | `PolicyMaster` Integration, CDC Tooling & Bitemporal ODS | Wave-1 Delta → `IBM CDC (IIDR)` + `Kafka Streams` → PostgreSQL `tstzrange`+`btree_gist` `PolicySnapshot` (`<= 25 req/s` CB fallback) | `4.70 / 5.00` |
| **`ADR-004`** | Polyglot Persistence, CAP, CQRS, Partitioning & Crypto-Shredding | `5` dedicated PostgreSQL Flexible Servers (`pg-claims-*` + `pg-privacy-dek-registry`), `CP` ledger, Scoped CQRS, `LIST/RANGE/HASH` + `RLS`, Envelope Crypto-Shredding | `4.80` / `4.90` |
| **`ADR-005`** | Real-Time Fraud Scoring (`<= 300ms`) & Build-vs-SaaS | In-cluster AKS **Java 21 + `ONNX JNI`** (`<= 120ms` tabular CPU) + Git rules + Redis (`<= 55ms`) + async quantized GPU CNN/NLP & blind-index ring graph (`280ms` CB fallback, `model_sha256` stamp) | `4.90 / 5.00` |
| **`ADR-006`** | Strangler-Fig Migration & 6-Market 18-Month Rollout | Market-by-market waves (`MKT-01` Motor STP first), natural drain, `Debezium` SQL 2016 echo suppression, `$0.00` SOX IPE, `< 15m` rollback | `4.80 / 5.00` |
| **`ADR-007`** | Azure Compute, Kafka Broker Sizing, Hub-Spoke & Paired DR | Shared Enterprise AKS (`3`-AZ earmarked pools) + Serverless/Spot, `3–6` AZ Kafka brokers, Hub-Spoke `Prod`/`Non-Prod` Istio mTLS + Static NAT/Blob SFTP, Active-Passive Paired DR (`RTO <= 4h`/`RPO <= 1h`) | `4.85 / 5.00` |
