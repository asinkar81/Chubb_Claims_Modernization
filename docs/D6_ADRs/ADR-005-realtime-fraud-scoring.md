# ADR-005: Real-Time Fraud Scoring Architecture (`<= 300ms` SLA) & Build-vs-SaaS Evaluation

- **Status:** Accepted *(Phase 2 Human Sign-Off Complete — 2026-12-21)*
- **Date:** 2026-12-20
- **Priority:** `P1-High`
- **Impacted NFRs:** `NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`, `NFR-05-Zero-Trust-Security`, `NFR-06-Fraud-Latency-300ms`, `NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`
- **Impacted Contexts:** `fraud-intelligence`, `claims-adjudication`, `claims-intake`
- **Impacted Personas & Journeys:** `PER-01-Claimant`, `PER-03-Claims-Adjuster`, `PER-04-SIU-Investigator`, `PER-07-Finance-Compliance-Regulator` | `JRN-01-STP-Claims-Intake`, `JRN-02-CAT-Storm-Intake`, `JRN-04-Fraud-Escalation-SIU`
- **Rubric Coverage:** `DAT-B4`, `DAT-S4`, `DAT-G2`, `INT-B3`, `INT-G5`, `BIZ-S3`

---

## Context

Legacy `ClaimsCore` relies on **manual fraud review**, delaying legitimate payouts and missing multi-claim organized rings across ProtectYou's **~850,000 claims/year** and **6 regional markets (`MKT-01`–`MKT-06`)**. Target `80/15/5` Straight-Through Processing (`JRN-01-STP-Claims-Intake`) requires real-time automated fraud evaluation before approving same-day payouts, bounded by **`NFR-06-Fraud-Latency-300ms`** (`<= 300ms` synchronous scoring response on the adjudication path, including ML inference) even during **`500`-concurrent CAT storm surges (`NFR-02-Throughput-500-Concurrent`)**.

This decision must solve three operational constraints simultaneously:
1. **Strict Latency & Tail-Burst Protection:** Synchronous calls across internet APIs or cold-starting external model endpoints risk blowing the `300ms` budget or halting FNOL intake (`NFR-01-Availability-99.9`).
2. **Day-1 Cold-Start Label Bias:** `[ASSUMPTION: Legacy manual SIU reviews in ClaimsCore produced sparse, inconsistent historical fraud labels skewed toward high-value cases and omitting undetected soft fraud.]` Pure Day-1 ML without deterministic guardrails risks mis-scoring newly automated `MKT-01` claims.
3. **Regulatory Explainability & Human Authority:** Regulators (`PER-07-Finance-Compliance-Regulator`) and SIU investigators (`PER-04-SIU-Investigator`) require deterministic reason codes (`BIZ-S3`) and zero automated fraud-only denials (`PRN-06`).

---

## Decision

We lock four cohesive fraud-scoring decisions (`D5.1`–`D5.4`):

- **`D5.1` Synchronous Structured Tabular Inference (`Java 21 + ORT JNI` on CPU AKS) vs. Asynchronous Unstructured Deep Learning (`NFR-06-Fraud-Latency-300ms`, `INT-B3`):**
  Split inference cleanly by workload latency and hardware profile:
  - **Synchronous Real-Time Path (`<= 300ms` on CPU AKS Nodes):** Run **`fraud-scoring-service`** on **Java 21 / Spring Boot 3 (Virtual Threads) + `ONNX Runtime` (`ORT`) Java (`JNI`)** executing fast structured **tabular models** (velocity anomalies, duplicate-claim patterns, policy-inception timing, repair-cost outliers) directly on pre-warmed **CPU AKS nodes** (`ADR-007`) inside the Hub-Spoke VNet and Istio STRICT mTLS mesh (`NFR-05-Zero-Trust-Security`). *(Human Override `D7-26` enforces Single-Stack Java 21 uniformity, while offline Python training on `ADLS Gen2 Delta Lake` exports complete preprocessing + model graphs to `.onnx`.)* Rejects Azure ML Managed Online Endpoints and synchronous external 3rd-party SaaS fraud APIs on the real-time path, enforcing the `NFR-06-Fraud-Latency-300ms` budget breakdown:
    - `<= 25ms`: Caller-to-service mTLS gRPC/REST network hop (`claims-adjudication` → `fraud-scoring-service`)
    - `<= 55ms`: Online feature hydration from **Azure Cache for Redis Enterprise**
    - `<= 120ms`: **ORT Java (`JNI` C++ core)** tabular inference on CPU (`0–1000` score + feature contributions)
    - `<= 40ms`: Git-embedded **Deterministic Rules Overlay** (`Java 21`) & Top-K reason-code mapping
    - `<= 60ms`: Serialization and P95 latency headroom (**Total `<= 300ms`**, wrapped by a `280ms` `Resilience4j` circuit breaker).
  - **Asynchronous Unstructured Deep-Learning Path (`DocumentAttached` / `FNOLSupplemented`):** Keep heavier deep-learning models—such as **damage-photo CNNs** (duplicate/staged photo detection) and **NLP analysis** of police reports/adjuster narratives—off the synchronous adjudication path. Those unstructured workloads apply **INT8/FP16 quantization and GPU Execution Providers (`CUDA`/`TensorRT` via ORT)** asynchronously behind Kafka so heavy image/text inference never blocks `500`-concurrent CAT storm FNOL adjudication (`NFR-02-Throughput-500-Concurrent`).

- **`D5.2` Day-1 Cold-Start Strategy — Deterministic Rules Overlay & Zero Auto-Denial (`BIZ-S3`, `PRN-06`):**
  Train models offline (`LightGBM`/`XGBoost` in Python on **ADLS Gen2 Delta Lake**, bundling preprocessing transforms via `skl2onnx`/`onnxmltools` into portable **`ONNX`** artifacts) while preventing Day-1 label sparsity from causing false positives or leakage:
  - **Mandatory Rules Overlay:** Git-versioned declarative rules (`ADR-002` `D2.4` — no standalone BRMS) execute deterministically after ONNX inference (e.g., `policy_inception <= 72h before LossEvent.date_of_loss`, `multi-claim blind-index IBAN/VIN velocity spike`, `known watchlisted repairer/entity token`), guaranteeing predictable Day-1 screening in `MKT-01` Wave 1 while ONNX models run in shadow/calibrated mode until `PER-04-SIU-Investigator` confirms precision/recall thresholds per market.
  - **Explainable Output, Human Attribution & `10`-Year Model Auditability (`PRN-06`, `NFR-07-Retention-10yr-Audit`):** Returns deterministic risk score (`0–1000`), tier (`LOW` / `MEDIUM` / `HIGH`), and top `3` human-readable reason codes (`FraudScored` / `FraudHighRiskFlagged`). To guarantee **`10`-year regulatory reproducibility (`NFR-07-Retention-10yr-Audit`)**, store a cryptographic **`SHA-256` checksum** for every deployed `.onnx` file in the Model Registry (retaining released `.onnx` artifacts in WORM/immutable registry storage) and stamp **`model_id`**, **`model_version`**, and **`model_sha256`** onto every **`FraudScored` event** and `FraudEvaluation` record so auditors (`PER-07-Finance-Compliance-Regulator`, `JRN-05-Litigation-Recovery`) can prove years later which exact binary scored any disputed claim. Fraud ML **never auto-denies a claim**: `HIGH` tiers pause STP disbursement and escalate to `PER-04-SIU-Investigator` (`JRN-04-Fraud-Escalation-SIU`); any subsequent denial (`CoverageDenied`) MUST carry a licensed human `actor_id` (`PER-03-Claims-Adjuster`).

- **`D5.3` Dual-Path Feature Store & Asynchronous Ring / Consortium Pipeline (`DAT-S4`, `DAT-G2`):**
  Decouple sub-second online feature serving from multi-hop graph analysis and external enrichment (`PRN-09`):
  - **Online Streaming Feature Store (`Redis Enterprise`):** `fraud-feature-stream-processor` consumes Kafka events (`FNOLSubmitted`, `ClaimOpened`, `RepairEstimateReceived`, `PaymentIssued`) and updates sliding-window counters (`7d`/`30d`/`90d` velocity by tokenized `subject_id`, blind-indexed vehicle VIN/property hash, and payout IBAN token—zero plaintext PII per `NFR-08-PII-Field-Encryption`). Note: Redis stores pre-computed aggregate counters only and enforces `SubjectErased` invalidation on `JRN-06-GDPR-Erasure-Retention`.
  - **Async Deep-Graph Ring Detection, Unstructured CNN/NLP & Optional Consortium Enrichment (`DAT-G2`):** Asynchronous Kafka consumers (`DocumentAttached`, `FNOLSupplemented`, `ClaimOpened`) + **ADLS Gen2 Delta Lake** pipelines execute multi-hop entity-resolution ring detection, quantized GPU-EP (`CUDA`/`TensorRT`) CNN photo/NLP document scoring, and **optional asynchronous 3rd-party consortium checks**, emitting `FraudHighRiskFlagged` / `FraudRingAlertRaised` post-FNOL without blocking the `<= 300ms` online tabular path.

- **`D5.4` `280ms` Circuit-Breaker Graceful Degradation (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`):**
  `claims-adjudication-command-service` enforces a `Resilience4j` **Circuit Breaker (`280ms` timeout, opens `30s` at `>= 50%` timeout/5xx across `10` calls)** on `fraud-scoring-service`. When tripped during extreme CAT surges or pod restarts, intake **never fails**: the claim advances as `FRAUD_SCORE_PENDING_ASYNC`, **withholds automated STP disbursement** (`PRN-06`), routes high-severity claims to `adjuster_task_queue`, and reconciles asynchronously once Kafka catches up.

---

## Alternatives Considered

### Table A — Real-Time Fraud Scoring Execution Options
| Option | Strengths | Concrete Rejection / Trade-Off Rationale |
| :--- | :--- | :--- |
| **1. In-Cluster AKS (`Java 21 + ONNX Runtime JNI`) + Rules Overlay + Redis Enterprise + Async Ring/Consortium *(Selected)*** | Zero cross-gateway proxy hops (`<= 120ms` inference inside `<= 300ms` SLA); scales via AKS HPA on earmarked CAT pools (`NFR-02-Throughput-500-Concurrent`); single Java 21 runtime across all 4 squads (`0` Python GIL/dual-CI overhead); zero external PII egress; open `ONNX` model portability (`PRN-10`). | Requires bundling preprocessing into `.onnx` pipelines (avoiding training–serving skew without Python runtime), `Squad 4 Pod A` model versioning, and Redis feature hydration lag monitoring. |
| **2. Azure Machine Learning (`AML`) Managed Online Endpoints (Private Link)** | Managed A/B traffic splitting, built-in model endpoint registry, and Azure-native autoscaling telemetry. | Managed endpoint gateway hops (`30–70ms` extra P95) + slower node/container cold-scale reaction under sudden `500`-concurrent CAT storms risk breaching `NFR-06-Fraud-Latency-300ms`, while adding AML endpoint management overhead alongside AKS (`ADR-007`). |
| **3. Synchronous External 3rd-Party SaaS Fraud API (Online Path)** | Pre-trained cross-industry fraud scores on Day 1 without internal training history. | External WAN TLS round-trips + vendor rate limits fail `<= 300ms` P95 under `500`-concurrent CAT bursts (`NFR-02-Throughput-500-Concurrent`), couple `99.9%` intake/STP uptime to a third party, incur per-call SaaS OpEx on `850k+` claims/yr, and export sensitive PII/claim data outside ProtectYou's Zero-Trust boundary (`NFR-05-Zero-Trust-Security`, `NFR-08-PII-Field-Encryption`). |

### Table A.1 — Weighted Decision Matrix (MCDA — Real-Time Fraud Scoring Architecture)
`[ASSUMPTION: Weighted 1–5 evaluation rubric (1 = Poor, 3 = Adequate, 5 = Strong) tailored specifically to <= 300ms ML inference latency, CAT burst isolation, Day-1 cold-start governance, PII containment, and open ML portability.]`

| Evaluation Criterion | Weight | In-Cluster AKS (`ONNX`) + Rules + Redis | AML Managed Online Endpoints | Sync External SaaS Fraud API |
| :--- | :---: | :---: | :---: | :---: |
| **1. `<= 300ms` Tail Latency & Budget Margin (`NFR-06-Fraud-Latency-300ms`)** | **25%** | **5** (`1.25`) | 3 (`0.75`) | 2 (`0.50`) |
| **2. `500`-Concurrent CAT Burst & External Failure Isolation (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`)** | **20%** | **5** (`1.00`) | 3 (`0.60`) | 1 (`0.20`) |
| **3. Day-1 Cold-Start Explainability & Rules Governance (`BIZ-S3`, `PRN-06`)** | **20%** | **5** (`1.00`) | 4 (`0.80`) | 4 (`0.80`) |
| **4. Zero-Trust PII Containment (`NFR-05-Zero-Trust-Security`, `NFR-08-PII-Field-Encryption`)** | **15%** | **5** (`0.75`) | **5** (`0.75`) | 2 (`0.30`) |
| **5. Run Cost (`850k+` Checks/Yr) & MLOps Control (`Squad 4`)** | **10%** | **4** (`0.40`) | 3 (`0.30`) | 2 (`0.20`) |
| **6. Cloud-Native Open-Standard Portability (`ONNX`, `PRN-10`)** | **10%** | **5** (`0.50`) | 3 (`0.30`) | 1 (`0.10`) |
| **Weighted Total (`max 5.00`)** | **100%** | **4.90** | **3.50** | **2.10** |

### Table B — Sub-Decision Alternatives (`D5.1a`–`D5.4`)
| Sub-Decision | Chosen Pattern | Rejected Alternative & Why Rejected |
| :--- | :--- | :--- |
| **`D5.1a` Inference Language Runtime *(Human Override `D7-26`)*** | Single-Stack **Java 21 / Spring Boot 3** + `ONNX Runtime Java` (`JNI`) | **Python 3.12 (FastAPI + ONNX):** Eliminates training–serving code rewrite for `SHAP`/Python transforms, *but* introduces a 2nd production runtime (separate CI/CD, CVE patching, OTel SDKs, Uvicorn multi-worker RAM & GIL overhead under `500`-concurrent CAT bursts) and silos `Squad 4 Pod A` away from ProtectYou's `60` Java engineers. *(Offline training stays Python/`ADLS Gen2`, exporting bundled `.onnx` pipelines.)* |
| **`D5.2` Day-1 Cold-Start & Auditability** | Calibrated Tabular `ONNX` (`model_id`+`version`+`SHA-256`) + Rules Overlay | **ML-Only Day 1 / Unversioned Scoring:** Sparse `ClaimsCore` SIU labels cause unstable `MKT-01` STP spikes, and unchecksummed models fail `10-yr` `NFR-07-Retention-10yr-Audit` claim-dispute proof. |
| **`D5.3` Online Features, Ring & Unstructured AI** | Redis Counters + Async Ring + Quantized GPU DL (Photos/NLP) | **Synchronous Photo CNNs / NLP / Graph DB on FNOL Path:** GPU/vision/NLP latency + multi-hop graph queries under `500` CAT bursts violate `<= 300ms` (`NFR-06-Fraud-Latency-300ms`) and add unnecessary online GPU node cost. |
| **`D5.4` Timeout Degradation** | `280ms` CB → `FRAUD_SCORE_PENDING_ASYNC` + STP Payout Hold | **Fail-Closed FNOL Rejection:** Violates `NFR-01-Availability-99.9` (`HTTP 5xx`). **Fail-Open Auto-STP:** Exposes ProtectYou to unscreened CAT-storm payout fraud. |

---

## Consequences & Trade-Offs (1:1 Mapped to Decisions)

| Decision | Positive Outcomes & NFRs Satisfied | Accepted Negative Consequence / Cost / Penalty | Mitigation Control |
| :--- | :--- | :--- | :--- |
| **`D5.1` In-Cluster AKS (`Java 21 + ONNX JNI`)** | Meets `<= 300ms` (`NFR-06-Fraud-Latency-300ms`) inside the VNet, absorbs `500` concurrent CAT bursts (`NFR-02-Throughput-500-Concurrent`), keeps **100% single-stack Java 21** uniformity across all `4` squads (`0` Python GIL/dual-CI overhead), avoids per-call SaaS OpEx, and keeps models portable (`PRN-10`). | Requires feature preprocessing to be exported inside `.onnx` pipelines (or deterministic Java builders) and prevents running native Python `SHAP`/PyTorch transforms inline inside `fraud-scoring-service`. | Standardize CI `.onnx` parity contract tests (`Python ADLS training` vs. `ONNX Java JNI` fixture test vectors before image promotion) + HPA on CPU/request concurrency. |
| **`D5.2` Rules Overlay, Zero Auto-Denial & `SHA-256` Stamping** | Delivers audit-explainable scores (`BIZ-S3`) from Day 1, preserves human attribution (`PRN-06`), and cryptographically proves exact `.onnx` provenance across `10` years (`NFR-07-Retention-10yr-Audit`). | Requires immutable `.onnx` binary archival + SHA-256 registry retention alongside `10-yr` WORM logs; rules-only early waves may raise SIU queues (`> 5%`) until calibrated. | Automate `.onnx` SHA-256 registration in CI/CD before promotion; shadow-score ONNX alongside rules in Wave 1 (`MKT-01`) with weekly `PER-04-SIU-Investigator` tuning. |
| **`D5.3` Dual-Path Tabular CPU + Async Ring/GPU DL** | Keeps online tabular lookups `<= 55ms` on CPU AKS (`DAT-S4`) while running quantized GPU-EP photo CNN/NLP models & ring detection async (`DAT-G2`) without blocking CAT bursts. | Async ring alerts, photo CNN/NLP flags, or 3rd-party consortium hits arrive after initial FNOL (`eventual`), risking race conditions against same-day STP payouts. | Enforce a configurable short settlement cool-down window (`15–60 min` before bank rail release on borderline `MEDIUM` scores) so async `FraudRingAlertRaised` / CNN flags intercept payout before disbursement. |
| **`D5.4` `280ms` CB + Async Hold** | Guarantees zero dropped FNOL claims under ML overload (`NFR-01-Availability-99.9`) without blind unscreened STP payouts. | Extreme ML degradation temporarily shifts STP claims to delayed async clearance or `PER-03-Claims-Adjuster`/`PER-04-SIU-Investigator` queues. | Dedicated Kafka retry consumer backfills `FraudScored` cleanly once `fraud-scoring-service` recovers (`30s` half-open CB probe). |

---

## Resulting Architecture Principles & Guidelines *(Graduated to `D1_ArchitectureOverview`)*

1. **`PRN-06` 80/15/5 Automation & Human-Attributed Authority *(Confirmed via `ADR-005`)*:** Automated fraud scoring (`0–1000` + reason codes) may pause STP and refer to `PER-04-SIU-Investigator` (`JRN-04-Fraud-Escalation-SIU`), **never** auto-deny coverage without a human `PER-03-Claims-Adjuster` `actor_id`.
2. **`PRN-14` Sync Structured Tabular CPU (`<= 300ms`) + Async Unstructured DL & `10`-Yr Model Provenance *(Refined)*:** Synchronous FNOL scoring MUST execute structured **tabular** models in-cluster on CPU AKS (**Single-Stack Java 21 + `ORT` JNI** + `Redis`, `<= 300ms` SLA, `280ms` CB → `FRAUD_SCORE_PENDING_ASYNC`), stamp **`model_id`**, **`model_version`**, and **`model_sha256`** onto every `FraudScored` event (`NFR-07-Retention-10yr-Audit`), and isolate heavier unstructured AI (quantized GPU-EP photo CNNs / report NLP), ring graphs, and external consortium APIs onto asynchronous Kafka pipelines (`PRN-09`).

---

## Architectural Fitness Functions (`APP-G4`, `DAT-S4`, `NFR-06-Fraud-Latency-300ms`)

| Fitness Function | Execution Stage | Pass/Fail Gate |
| :--- | :--- | :--- |
| **1. `300ms` Inference + Feature Latency Gate Under CAT Burst** | Pre-Prod (`k6` + Locust) | Under `500` concurrent claim bursts (`NFR-02-Throughput-500-Concurrent`), `fraud-scoring-service` P95 remains `<= 280ms` (`<= 300ms` max `NFR-06-Fraud-Latency-300ms`) with `< 0.5%` circuit-breaker fallback rate. |
| **2. `280ms` Circuit-Breaker Non-Blocking Intake Chaos Test** | Pre-Prod / GameDay | Injecting `400ms` artificial delay into `fraud-scoring-service` MUST result in `0` failed FNOL submissions, `100%` `FRAUD_SCORE_PENDING_ASYNC` + STP hold flags, and clean async score reconciliation. |
| **3. Model Calibration, `SHA-256` Provenance & Zero-PII Gate** | CI/CD MLOps + Weekly Scheduled | Fails `ONNX` promotion if input schema contains plaintext PII (`NFR-08-PII-Field-Encryption`), missing Top-K reason codes, unregistered `.onnx` `SHA-256` checksum, or `FraudScored` event missing `model_id`/`model_version`/`model_sha256` (`NFR-07-Retention-10yr-Audit`), or `PSI > 0.25`. |

---

## Revisit When

1. **Dedicated Async GPU Node Pool Scaling for Unstructured Photo CNNs / Report NLP:** Damage-photo uploads (`DocumentAttached`) and adjuster/police NLP volume grow beyond burst batch budgets → scale AKS GPU (`NCasT4_v3`/Spot GPU) inference pools with INT8/FP16 `TensorRT`/`CUDA` ORT Execution Providers strictly on the asynchronous Kafka lane while keeping tabular ONNX inline on CPU AKS.
2. **Consortium Real-Time Mandate:** A regional regulator or motor bureau mandates synchronous real-time pre-payout fraud consortium clearance in a specific market (`MKT-01`–`MKT-06`) → place that market's consortium check behind an async pre-disbursement gate in `claims-payment-disbursement-service` rather than blocking FNOL intake.
3. **Rule Churn Exceeds Git PR Cadence:** SIU requires hourly fraud-rule emergency overrides during an active organized attack → expose a signed GitOps/feature-flag threshold table with `<= 60s` hot reload and SOX `CODEOWNERS` audit trail.
