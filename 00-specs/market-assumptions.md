# ProtectYou Insurance — Market, Legacy & Ecosystem Assumptions

> **Phase 1 Grounding Artifact**  
> All assumptions below cover details intentionally left unspecified in `CECI THA - Solution Architect (ProtectYou).docx` and are explicitly tagged `[ASSUMPTION: ...]` per [AGENTS.md](file:///Users/ashutoshsinkar/Chubb_Claims_Modernization/AGENTS.md#L45-L47).

---

## 1. Six Regional Markets Profile (`MKT-01` – `MKT-06`)

`[ASSUMPTION: ProtectYou operates across 6 regional markets (MKT-01 through MKT-06) within a unified overarching privacy regime modeled on GDPR/EU-DORA principles, while maintaining distinct local insurance statutory reporting, language/currency formats, and motor/property mix. Country names are intentionally abstracted as MKT-01..MKT-06 rather than invented.]`

| Market ID | Est. Annual Claims | Motor / Property Split | CAT Storm Exposure | Regulatory & Local Nuance `[ASSUMPTION]` | Wave / Pilot Role (`ADR-006`) |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **`MKT-01`** | ~120,000 (14%) | 75% Motor / 25% Property | Low–Moderate | Standard GDPR-equivalent privacy; 10-yr statutory retention; single currency; mature repairer API readiness. | **Wave 1 Pilot Market** (New Motor STP FNOLs first) |
| **`MKT-02`** | ~210,000 (25%) | 65% Motor / 35% Property | High (Coastal/Storm) | Strict local-language statutory notices; high CAT burst concurrency (`NFR-02-Throughput-500-Concurrent`); 10-yr WORM audit. | Wave 2 (High-volume stress validation) |
| **`MKT-03`** | ~180,000 (21%) | 60% Motor / 40% Property | Moderate | Mandatory claim-acknowledgment SLA (`<= 24h`) and local tax/levy split on `INDEMNITY` vs. `ALAE`. | Wave 3 |
| **`MKT-04`** | ~140,000 (16%) | 70% Motor / 30% Property | Moderate | Heavy legal-counsel involvement on third-party bodily injury (`ALAE` + `SUBROGATION_RECOVERY`). | Wave 4 |
| **`MKT-05`** | ~115,000 (14%) | 55% Motor / 45% Property | High (Flood/Wind) | Legacy SFTP repairer dominance requiring longer transitional Partner ACL coexistence. | Wave 5 |
| **`MKT-06`** | ~85,000 (10%) | 65% Motor / 35% Property | Low | `[ASSUMPTION: MKT-06 enforces heightened cross-border PII transfer scrutiny requiring logical market_id partitioning + encryption keys scoped without cross-market PII leakage, while remaining within the single Azure primary/paired geopolitical region per NFR-04.]` | Wave 6 |
| **TOTAL** | **~850,000 / yr** | **~65% Motor / ~35% Property** | **Peak CAT 500 concurrent** | **All 6 markets enforce >= 10-year retention (`NFR-07-Retention-10yr-Audit`) and GDPR-equivalent PII rules (`NFR-08-PII-Field-Encryption`).** | **18-Month Horizon** |

---

## 2. Traffic, CAT Surge & 80/15/5 Claims Complexity Assumptions

- **Baseline Daily Volume:** `850,000 / 365 ≈ 2,329 claims/day` average (`~97 claims/hour` steady-state), with daytime business-hour peaks ~3x average (`~300 claims/hour`).
- **CAT Storm Surge (`AMB-01` Resolution for `NFR-02-Throughput-500-Concurrent`):** `[ASSUMPTION: "500 concurrent claim submissions without degradation" is modeled as 500 simultaneous in-flight FNOL HTTP POST requests (~500–1,000 req/s burst depending on 0.5–1.0s P95 intake write latency) sustained during severe regional CAT storm events, with 5x read-status polling amplification from anxious claimants (PER-01-Claimant) and call-center agents (PER-02-Intake-Agent).]`
- **80/15/5 Automation Distribution:** `[ASSUMPTION: ~80% of Motor/Property claims are low-severity straightforward losses eligible for STP triage and fast-track INDEMNITY settlement (JRN-01-STP-Claims-Intake); ~15% require licensed adjuster review (JRN-03-Adjuster-Adjudication); ~5% involve total loss, bodily injury, litigation (JRN-05-Litigation-Recovery), or SIU fraud holds (JRN-04-Fraud-Escalation-SIU).]`
- **Staggered FNOL Arrival:** `[ASSUMPTION: Initial FNOL captures minimal loss attributes; photos, police reports, and repair estimates arrive asynchronously over 24–72 hours via FNOLSupplemented and DocumentAttached events.]`

---

## 3. Legacy Estate Baseline Assumptions (`ClaimsCore`, `PolicyMaster`, DMS, SFTP)

- **`ClaimsCore` (Java EE 2009 + SQL Server 2016):** `[ASSUMPTION: Single-region on-prem deployment handling ~2,329 claims/day steady-state, constrained to < 120 concurrent intake writes before SQL Server lock contention degrades response times; cannot sustain 500 concurrent CAT submissions or 10-year hot table growth without manual archiving.]`
- **`PolicyMaster` (COBOL Mainframe):** `[ASSUMPTION: Runs nightly batch ETL to ClaimsCore, creating up to 24h coverage-staleness on same-day policy inceptions or mid-term endorsements; synchronous mainframe MIPS capacity is cost-constrained and cannot absorb 500 concurrent FNOL burst lookups without severe latency and MIPS cost spikes.]`
- **Legacy On-Prem DMS:** `[ASSUMPTION: Stores historical claim evidence via proprietary file shares/DB pointers with no REST API; new claims store artifacts directly in Azure Blob Storage (WORM), while historical documents remain accessible via a read-through Legacy DMS ACL until 10-year expiry or phased migration.]`
- **Partner SFTP Exchange:** `[ASSUMPTION: ~70% of repairers (PER-05-Repairer-Surveyor) and legal firms (PER-06-Legal-Recovery-Partner) initially exchange CSV/XML files via overnight/hourly SFTP; transition to API-first REST/webhooks occurs incrementally per market wave over 18 months.]`

---

## 4. Enterprise Ecosystem Boundary Assumptions (Out of Replacement Scope)

`[ASSUMPTION: The Claims Modernisation Initiative replaces ONLY ClaimsCore, Legacy DMS ingestion, manual fraud review, partner SFTP batch coupling, and overnight claims batch reporting. Adjacent enterprise platforms remain AS-IS and out of replacement scope; only their claims-facing touchpoints are retrofitted behind APIM, Kafka domain events, Medallion data products, and the transitional claimscore-strangler-acl so ClaimsCore can retire at Month 18 without triggering a wider enterprise rewrite.]`

1. **Contact Center / Omni-Channel CCaaS (e.g., Genesys) & Enterprise CRM / Notifications:** `[ASSUMPTION: Existing CCaaS telephony/agent-desktop (PER-02-Intake-Agent) and CRM/SMS/email/push hubs remain AS-IS, retrofitted from legacy ClaimsCore screen-pops to APIM REST APIs (<=200ms P95 reads per NFR-03-Read-Latency-200ms, POST /v1/claims/fnol) and Kafka status events; CRM/CCaaS never owns claim adjudication state or reserves.]`
2. **Enterprise Billing / Premium Accounting:** `[ASSUMPTION: Policy billing, grace-period, and non-payment delinquency status as of LossEvent.date_of_loss remain owned by Billing/PolicyMaster and are surfaced inside the PolicySnapshot feed rather than direct coupling from claims microservices to a Billing database.]`
3. **Sales / Policy Quoting, Broker Portals & Commissions:** `[ASSUMPTION: Sales/Broker portals and Commissions systems remain AS-IS; broker claim-status lookups and broker-assisted FNOLs retrofit onto APIM OAuth2/OIDC endpoints, while Commissions/actuarial loss-ratio feeds shift from ClaimsCore overnight SQL extracts to governed Medallion Gold data products.]`
4. **Enterprise Data Platform / EDW (e.g., Snowflake on Azure / Shared Data Lakehouse — Enterprise Data Architecture Office):** `[ASSUMPTION: An Enterprise Data Architecture Office operates ProtectYou's central analytical warehouse/lakehouse (e.g., Snowflake on Azure or shared Enterprise Fabric/Databricks) for cross-LOB Corporate BI, actuarial, and statutory reporting. Claims does NOT build a rival corporate warehouse; instead, under a Data Mesh model (DAT-G1), Claims squads publish schema-governed, Microsoft Purview-cataloged Claims Domain Data Products (via Kafka Connect -> ADLS Gen2 Delta/Parquet staging or Snowpipe Streaming), while retaining full ownership of the low-latency streaming fraud feature pipeline (Redis Online Feature Store, NFR-06-Fraud-Latency-300ms).]`
5. **Enterprise ERP / General Ledger & Banking Payment Rails:** `[ASSUMPTION: claims-ledger emits idempotent PaymentInstruction requests to enterprise payment rails and publishes daily SOX control-total reconciliation batches (INDEMNITY, ALAE, ULAE_ALLOCATION, SALVAGE_RECOVERY, SUBROGATION_RECOVERY) to the corporate General Ledger.]`
6. **Enterprise Consent & Privacy Management (DSAR / GDPR Hub):** `[ASSUMPTION: An existing Enterprise Consent & Privacy Management platform (e.g., OneTrust / Enterprise DSAR Hub) remains AS-IS outside Claims, capturing customer consent preferences and DSAR erasure requests across lines of business and publishing authoritative SubjectErasureRequested events to Claims; Claims executes local legal_hold_flag verification and DEK destruction in an isolated subject_dek_registry PostgreSQL store wrapped by 1–6 Azure Key Vault Managed HSM KEKs (never storing millions of raw DEK objects in Key Vault).]`
7. **Rules Governance (No Standalone Enterprise BRMS):** `[ASSUMPTION: Procuring a separate heavyweight BRMS/Rules Engine (e.g., Drools/IBM ODM) is out of scope as unnecessary licensing and latency overhead for 4 squads; 80/15/5 STP eligibility caps and fraud hard-rules are implemented as Git-versioned declarative rule sets embedded inside claims-adjudication and fraud-intelligence (preserving NFR-03-Read-Latency-200ms/NFR-06-Fraud-Latency-300ms latency and SOX change control).]`

---

## 5. Single-Region Failover & Data Residency (`AMB-02` Resolution for `NFR-04-DR-RTO4h-RPO1h`)

- `[ASSUMPTION: All 6 regional markets reside within a single overarching geopolitical/regulatory boundary (e.g., EU/EEA or single regional Azure geography), allowing primary 3-Availability-Zone deployment in Azure Primary Region + active-passive failover to its Azure Paired Region within the same geography (RTO <= 4h, RPO <= 1h per NFR-04-DR-RTO4h-RPO1h) without violating cross-border data residency mandates.]`

---

## 6. Enterprise Platform Shared-Tenancy & Compute Assumptions (`ADR-001`, `ADR-007`)

- **Shared Enterprise Platform Team:** `[ASSUMPTION: ProtectYou operates an Enterprise Platform Engineering team providing a shared Azure Landing Zone, shared multi-tenant AKS cluster control plane, and shared Enterprise Kafka backbone across business units. ProtectYou's 4 Claims squads consume these as shared platform services rather than maintaining bespoke control planes or raw Kafka brokers.]`
- **Cost vs. CAT-Storm Capacity Trade-Off (`NFR-02-Throughput-500-Concurrent`, `NFR-05-Zero-Trust-Security`):** `[ASSUMPTION: Shared-tenant AKS and Kafka drastically reduce fixed control-plane and base cluster costs, at the compromise of noisy-neighbor contention risk during 500-concurrent CAT bursts (NFR-02-Throughput-500-Concurrent). Claims workloads mitigate this via dedicated namespace isolation, Istio STRICT mTLS + NetworkPolicies (NFR-05-Zero-Trust-Security), earmarked minimum-capacity AKS node pools for latency-critical services (fnol-intake, claims-adjudication, claims-ledger, fraud-scoring), and Kafka client throughput quotas.]`
- **Serverless Offloading Scope:** `[ASSUMPTION: Non-latency-critical async/event/SFTP/batch workloads (e.g., legacy SFTP file ingestion, async document post-processing, SOX daily batch reconciliation) are candidates for lighter serverless compute (Azure Container Apps / Azure Functions) or AKS Spot pools rather than paying 24/7 dedicated AKS node costs.]`
