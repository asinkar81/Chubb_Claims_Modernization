# ADR-007: Azure Compute (`AKS` vs. Serverless & Shared-Platform Tenancy), Kafka Broker Sizing, Hub-Spoke Network, Observability & `NFR-04-DR-RTO4h-RPO1h` DR

- **Status:** Accepted *(Phase 2 Human Sign-Off Complete — 2026-12-21)*
- **Date:** 2026-12-21
- **Priority:** `P0-Critical`
- **Impacted NFRs:** `NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`, `NFR-03-Read-Latency-200ms`, `NFR-04-DR-RTO4h-RPO1h`, `NFR-05-Zero-Trust-Security`, `NFR-06-Fraud-Latency-300ms`
- **Impacted Contexts:** `cross-cutting-platform`, `claims-intake`, `claims-adjudication`, `claims-ledger`, `fraud-intelligence`, `partner-ecosystem`
- **Impacted Personas & Journeys:** `PER-01-Claimant` .. `PER-07-Finance-Compliance-Regulator` | `JRN-01-STP-Claims-Intake` .. `JRN-06-GDPR-Erasure-Retention`
- **Rubric Coverage:** `INF-B1`, `INF-B2`, `INF-B3`, `INF-B4`, `INF-S1`, `INF-S2`, `INF-S3`, `INF-G1`, `INF-G2`, `INF-G3`, `INF-G5`, `SEC-S1`, `SEC-G1`

---

## Context

ProtectYou's modernized **Single-Stack Java 21 / Spring Boot 3** claims estate (`ADR-002`, `D7-26` Override) must run on **Microsoft Azure** across **6 regional markets (`MKT-01`–`MKT-06`)** with **60 engineers / 4 squads** while satisfying competing operational mandates:
1. **Latency & Burst Concurrency vs. FinOps Cost:** Steady-state daily volume is modest (`~2,329` claims/day), yet catastrophic weather events spike intake to **`500` concurrent FNOLs (`NFR-02-Throughput-500-Concurrent`)** alongside **`<= 200ms` P95 reads (`NFR-03-Read-Latency-200ms`)** and **`<= 300ms` fraud scoring (`NFR-06-Fraud-Latency-300ms`)**. Running 24/7 over-provisioned single-tenant infrastructure for all workloads wastes CapEx/OpEx, while pure serverless cold-starts violate latency SLAs.
2. **Enterprise Shared Platform Tenancy:** `[ASSUMPTION: ProtectYou's Enterprise Platform Engineering team provides a shared multi-tenant Azure Landing Zone, shared AKS control plane, and shared Enterprise Kafka cluster.]` Consuming shared platform infrastructure cuts fixed Ops/FinOps spend for 4 squads, *provided* noisy-neighbor contention during CAT storms is engineered out.
3. **Physical Kafka Sizing & Single-Region Paired DR (`AMB-02`):** Must substantiate physical broker/disk sizing (`INF-G5`, `ADR-001` handoff), Zero-Trust Hub-Spoke microsegmentation (`NFR-05-Zero-Trust-Security`), OpenTelemetry/Sentinel observability, and `RTO <= 4h` / `RPO <= 1h` failover (`NFR-04-DR-RTO4h-RPO1h`) inside a single geopolitical geography.

---

## Decision

We lock five cohesive infrastructure, network, observability, and DR decisions (`D7.1`–`D7.5`):

- **`D7.1` Hybrid Compute on Shared Enterprise AKS + Serverless / Spot Pools (`PRN-02`, `PRN-08`, `INF-B3`, `INF-S2`, `INF-G2`):**
  Reject both 24/7 single-tenant dedicated AKS clusters for everything and full serverless everywhere. Adopt **Hybrid Compute consuming the Enterprise Platform Shared AKS Control Plane**:
  - **Pre-Warmed Earmarked Claims AKS Node Pools (`3` AZs):** Run latency- and CAT-burst-sensitive services (`fnol-intake-service`, `policymaster-acl-service`, `claims-adjudication-*`, `claims-ledger-*`, `fraud-scoring-service` `ONNX JNI <= 300ms`) in dedicated Claims namespaces (`claims-intake`, `claims-adjudication`, `claims-ledger`, `fraud-intelligence`) backed by **earmarked minimum-capacity node pools** (pre-warmed across `3` AZs, e.g., General/Memory-optimized `D4s_v5`/`D8s_v5` baseline pools with `PriorityClass`, `ResourceQuotas`, `PodDisruptionBudgets`, and KEDA/HPA scaling from `3` to `24+` pods on CPU/HTTP concurrency/Kafka lag)—preventing Enterprise Platform noisy-neighbor eviction during CAT storms.
  - **Serverless (`Azure Functions` / `Azure Container Apps`) & AKS Spot Pools (`INF-G2`):** Route non-latency-critical, bursty async/batch workloads (`partner-gateway-acl-service` transitional SFTP drops, `document-service` async thumbnail/virus scanning, `sox_reconciliation_batches`, and cold Blob WORM rehydration) to **Azure Functions / Container Apps (scale-to-zero)** or **AKS Spot/Preemptible node pools**, cutting non-critical compute spend by ~`60%–80%`.

- **`D7.2` Physical Kafka Broker Sizing, AZ Resilience & Noisy-Neighbor Ceilings (`INF-G5`, `ADR-001` Handoff):**
  Size Claims' dedicated partition allocation on the **Shared Enterprise Kafka Cluster** *(and identical parity footprint for the Dedicated Confluent Cloud Private Link fallback in `ADR-001`)* to sustain `25 MB/s` client ingress and `50 MB/s` consumer egress (`NFR-02-Throughput-500-Concurrent`):
  - **Broker & AZ Topology:** Minimum **`3`–`6` Kafka brokers distributed across `3` Availability Zones (`broker.rack` AZ rack-awareness)** with **`replication.factor = 3`**, **`min.insync.replicas = 2`**, and **`unclean.leader.election.enable = false`** (zero silent unacknowledged-message loss on AZ failure).
  - **Bandwidth & NVMe Headroom Math:** `25 MB/s` ingress × `3x` inter-broker replication requires **`75 MB/s` sustained cluster write/replication bandwidth** plus **`50 MB/s` consumer egress**. Storage scales across brokers at **`>= 2–4 TB` pooled NVMe** (`~20 GB/yr` steady-state + multi-day CAT storm replay across `14–30d` hot retention before continuous WORM archival, capped by per-topic `log.retention.bytes`).
  - **Noisy-Neighbor & Operational Ceilings:** Enforce broker-side client quotas (`producer_byte_rate`, `consumer_byte_rate`), maintain **`<= 60%` broker CPU** and **`< 70%` disk utilization** headroom, and wire Azure Managed Prometheus alerts on `UnderReplicatedPartitions > 0`, `OfflinePartitionsCount > 0`, and consumer-group lag thresholds.

- **`D7.3` Zero-Trust Hub-Spoke Network, Service Mesh & Observability (`NFR-05-Zero-Trust-Security`, `INF-B2`, `INF-S1`, `INF-G1`, `SEC-S1`, `SEC-G1`):**
  - **Governance & Hub-Spoke Topology:** Enforce an **Azure Management Group hierarchy** (`Tenant Root` → `Platform` / `ProtectYou Claims Landing Zone` → `Prod` / `Non-Prod`) with inherited **Azure Policy** guardrails (`INF-G1`: deny public IPs on PaaS, enforce TLS 1.3 / AES-256 CMK). Route north-south traffic through **Azure Front Door (WAF)** → **Hub VNet** (**Azure Firewall**, Bastion, ExpressRoute Private Peering to on-prem `PolicyMaster`/`ClaimsCore`/`Legacy DMS`, **Azure API Management (APIM)**) into isolated **Spoke VNets** (`AKS Workload Spoke` + `PaaS Private Endpoints Spoke`—zero public endpoints on PostgreSQL, Redis, Key Vault Managed HSM, Kafka Private Link, Blob WORM, or ADLS Gen2).
  - **East-West Zero Trust:** Enforce **Istio `STRICT` mTLS** with short-lived SPIFFE workload certificates + Calico/Cilium `NetworkPolicies` (isolating `claims-ledger` pods from direct `claims-intake` DB traffic) + Entra ID Workload Identities (`NFR-05-Zero-Trust-Security`).
  - **Unified Observability & DORA Plane:** Single-Stack Java 21 OpenTelemetry SDKs (`W3C traceparent` + tokenized `correlation_id`, zero PII) export to **Azure Monitor / Log Analytics**, **Azure Managed Prometheus & Grafana** (SLO burn-rate alerts for `NFR-01-Availability-99.9`–`NFR-06-Fraud-Latency-300ms`), **Microsoft Sentinel** (`SEC-G4` KQL rules), and DORA deployment metrics across all `4` squads.

- **`D7.4` 3-AZ Local HA & Active-Passive Paired-Region DR (`NFR-04-DR-RTO4h-RPO1h`, `AMB-02`, `INF-B4`, `INF-S3`, `INF-G3`):**
  - **Zonal Failures (`~99%` of cloud incidents):** All primary tiers deploy across **3 Availability Zones** in the primary Azure geopolitical region (`RPO ~0`, automated `< 5 min` failover).
  - **Regional Failures (`RTO <= 4h`, `RPO <= 1h`):** Adopt **Active-Passive Warm Standby in the Azure Paired Region** (same geopolitical boundary per `AMB-02` / `NFR-04-DR-RTO4h-RPO1h`), rejecting multi-region Active-Active:
    - *Data Layer:* `5` context-dedicated PostgreSQL Flexible Servers replicate via **geo-redundant async Read Replicas** (`RPO <= 5–15 min` typical, strictly `< 1h`); Blob WORM & ADLS Gen2 use **GZRS (`RA-GZRS`)**; Shared Enterprise Kafka / Confluent Cloud replicates topics & consumer offsets via **Cluster Linking / MirrorMaker2 (`MM2`)** (`RPO <= 1–5 min`).
    - *Compute & Cutover (`RTO <= 1.5–2.5h` verified budget):* Secondary Paired-Region AKS standby pools scale via GitOps (`Terraform` + ArgoCD), promote PostgreSQL replicas, verify `subject_dek_registry` & Key Vault Managed HSM replication, and flip **Azure Front Door** DNS health-probes within `<= 4h`.
    - *Chaos Validation (`INF-G3`):* Quarterly Chaos Engineering DR GameDays measure actual wall-clock `RTO`/`RPO` alongside AZ blackout injection and feed DORA reliability metrics.

- **`D7.5` Modular GitOps IaC & FinOps Levers (`INF-B5`, `INF-S4`, `INF-S5`, `INF-G4`, `INF-G5`):**
  Manage 100% of Azure infrastructure via modular **Terraform** (`iac-reference/modules/`: `hub-spoke-network`, `aks-workload-pools`, `postgresql-context`, `kafka-quotas`, `security-hsm-worms`) deployed through GitOps drift-detection pipelines with **OPA / Conftest + Azure Policy-as-Code** gates (`INF-G4`). Apply three structural FinOps levers: `(1)` shared Enterprise AKS/Kafka platform amortization, `(2)` `1`–`3` Year **Reserved Instances (RIs)** on steady baseline AKS & `5` PostgreSQL Flexible Servers, and `(3)` **Serverless + AKS Spot** elasticity for async/batch workloads + Year-3 right-sizing (exact SKU unit-cost table produced in `finops_model.xlsx`, `D4` Phase 3C).

---

## Alternatives Considered

### Table A — Azure Compute & Multi-Region DR Topology Options
| Option | Strengths | Concrete Rejection / Trade-Off Rationale |
| :--- | :--- | :--- |
| **1. Hybrid Shared Enterprise AKS (Earmarked Pools) + Serverless/Spot + Active-Passive Paired DR *(Selected)*** | Combines sub-second pre-warmed AKS latency (`<= 200ms`/`<= 300ms`) with shared-platform + Spot/Serverless FinOps efficiency; avoids `CP` ledger split-brain; satisfies `NFR-04-DR-RTO4h-RPO1h` cleanly within `AMB-02`. | Requires namespace/pool quota governance with Enterprise Platform team to prevent CAT noisy-neighbor preemption and quarterly `RTO <= 4h` DR drills to keep warm-standby runbooks sharp. |
| **2. Dedicated Single-Tenant Claims AKS Cluster (All Services 24/7 on Dedicated Pools)** | Maximum physical control-plane and cluster-upgrade independence for `4` squads. | Doubles base AKS control-plane/monitoring/ingress overhead (`FinOps`) and forces `60` product engineers to manage AKS K8s minor-version upgrades rather than leveraging Enterprise Platform SREs (`market-assumptions.md`). |
| **3. Full Serverless Compute (`Azure Container Apps` / `Azure Functions` Everywhere)** | Zero idle VM spend outside bursts; minimal node-pool tuning. | Cold-start jitter (`1–5s+`) and shared gateway routing violate `NFR-03-Read-Latency-200ms` (`<= 200ms` P95) and `NFR-06-Fraud-Latency-300ms` (`<= 300ms` ONNX JNI), while lacking fine-grained Istio `STRICT` mTLS pod identity controls (`NFR-05-Zero-Trust-Security`). |
| **4. Active-Active Multi-Region AKS + Multi-Write Databases Across 2 Regions** | Sub-minute regional failover (`RTO ~1–5 min`). | Doubles 24/7 AKS/Kafka/DB compute cost (`~2x` TCO) for an NFR asking only `RTO <= 4h / RPO <= 1h`; multi-region active-active database writes introduce cross-region `CP` ledger conflict/split-brain hazards (`claims-ledger`, `ADR-004`) and complicate `MKT-06` residency boundaries. |

### Table A.1 — Weighted Decision Matrix (MCDA — Compute, Tenancy & DR Topology)
`[ASSUMPTION: Weighted 1–5 evaluation rubric (1 = Poor, 3 = Adequate, 5 = Strong) tailored specifically to Azure compute latency/CAT bursts, RTO<=4h/RPO<=1h DR integrity, FinOps efficiency, shared-tenancy security, and CNCF portability.]`

| Evaluation Criterion | Weight | Hybrid Shared AKS + Serverless/Spot + Passive DR | Dedicated Single-Tenant AKS (All 24/7) | Full Serverless (`ACA`/`Functions`) | Active-Active Multi-Region |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **1. Latency & `500`-Concurrent CAT Isolation (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`, `NFR-03-Read-Latency-200ms`, `NFR-06-Fraud-Latency-300ms`)** | **25%** | **5** (`1.25`) | **5** (`1.25`) | 2 (`0.50`) | **5** (`1.25`) |
| **2. DR Compliance & Financial `CP` Integrity (`NFR-04-DR-RTO4h-RPO1h`, Zero Split-Brain)** | **20%** | **5** (`1.00`) | **5** (`1.00`) | 4 (`0.80`) | 2 (`0.40`) |
| **3. FinOps Efficiency (Shared Control Plane + RI + Spot/Serverless TCO)** | **20%** | **5** (`1.00`) | 3 (`0.60`) | 4 (`0.80`) | 1 (`0.20`) |
| **4. Zero-Trust Network & Shared-Tenancy Containment (`NFR-05-Zero-Trust-Security`, `SEC-G1`)** | **15%** | 4 (`0.60`) | **5** (`0.75`) | 4 (`0.60`) | 4 (`0.60`) |
| **5. Operational Simplicity (`4` Squads / `60` Engineers)** | **10%** | **5** (`0.50`) | 3 (`0.30`) | 4 (`0.40`) | 1 (`0.10`) |
| **6. Cloud-Native CNCF Portability (`Kubernetes` / `Terraform` / `Kafka`, `PRN-10`)** | **10%** | **5** (`0.50`) | **5** (`0.50`) | 2 (`0.20`) | 4 (`0.40`) |
| **Weighted Total (`max 5.00`)** | **100%** | **4.85** | **4.40** | **3.30** | **2.95** |

### Table B — Sub-Decision Alternatives (`D7.2`–`D7.5`)
| Sub-Decision | Chosen Pattern | Rejected Alternative & Why Rejected |
| :--- | :--- | :--- |
| **`D7.2` Kafka HA Config** | `3–6` AZ Brokers, `RF=3`, `min.isr=2`, `unclean.leader=false` | **`unclean.leader.election.enable=true` or Single-AZ Brokers:** Silently drops unacknowledged `INDEMNITY`/`ClaimOpened` events during broker failure (`NFR-07-Retention-10yr-Audit` violation). |
| **`D7.3` Service Mesh** | Istio `STRICT` mTLS (AKS Managed Add-on) | **App-Level TLS Config per Microservice:** Forces manual certificate rotation and `Java` keystore boilerplate across `10–11` services, risking drift under fortnightly releases. |
| **`D7.5` IaC Tooling** | Modular Terraform + OPA/Azure Policy GitOps | **Imperative Azure Portal / CLI Scripts:** Causes configuration drift between Primary and Paired DR regions, breaking reproducible `RTO <= 4h` recovery. |

---

## Consequences & Trade-Offs (1:1 Mapped to Decisions)

| Decision | Positive Outcomes & NFRs Satisfied | Accepted Negative Consequence / Cost / Penalty | Mitigation Control |
| :--- | :--- | :--- | :--- |
| **`D7.1` Hybrid Shared AKS + Serverless/Spot** | Eliminates AKS control-plane toil for `60` product engineers, protects `<= 200ms`/`<= 300ms` latency via pre-warmed pools, and cuts async/batch cost via Spot/Serverless (`INF-G2`). | Spot/preemptible worker nodes can face `30s` Azure eviction notices; shared AKS upgrade windows require coordination with Enterprise Platform SREs. | Restrict Spot/Serverless strictly to idempotent Kafka-driven async jobs (`partner-gateway` SFTP, WORM post-processing); set `PodDisruptionBudgets` across earmarked on-demand pools. |
| **`D7.2` Physical Kafka Sizing (`3–6` AZ Brokers)** | Guarantees `75 MB/s` cluster replication + `50 MB/s` egress headroom (`NFR-02-Throughput-500-Concurrent`) with `0` data loss (`unclean.leader.election=false`) and clear `INF-G5` accountability. | Reserving `2–4 TB` NVMe + `3`–`6` broker quotas creates fixed baseline FinOps spend even outside CAT storms. | Size steady-state `3`-AZ floor with Confluent/Enterprise elastic CKU scaling or partition expansion tiers; apply `14–30d` hot retention caps (`log.retention.bytes`). |
| **`D7.3` Hub-Spoke + Istio mTLS + OTel/Sentinel** | Eliminates all public DB/Kafka exposure (`NFR-05-Zero-Trust-Security`), automates mTLS rotation (`SEC-S1`), and unifies tracing/SIEM (`SEC-G4`). | Istio sidecar proxy adds ~`2–5ms` per east-west hop and Hub Azure Firewall + Private Link traffic adds per-GB egress charges. | Reserve `15ms` explicitly for service-mesh mTLS inside `NFR-03-Read-Latency-200ms` (`200ms` budget); keep intra-context DB calls within local Private Endpoints (bypassing Hub firewall hairpins). |
| **`D7.4` Active-Passive Paired-Region DR** | Beats `NFR-04-DR-RTO4h-RPO1h` (`RTO <= 1.5–2.5h < 4h`, `RPO <= 15m < 1h`) at half the cost of Active-Active while preserving single-master `CP` integrity for `pg-claims-ledger`. | Regional outage incurs manual/automated `~1.5–2.5h` failover window (`AP` vs. `0`-downtime) and requires quarterly chaos GameDay discipline to prevent runbook rot. | Automated GitOps failover runbooks + quarterly Chaos Engineering GameDays (`INF-G3`) tracked in DORA reliability reviews. |
| **`D7.5` Terraform GitOps + RI/Spot FinOps** | Prevents Primary vs. DR infrastructure drift (`INF-G4`) and cuts steady-state compute spend by `30%–40%` (`INF-G5`). | `1–3` year Reserved Instances reduce flexibility to shrink baseline instance sizes below committed floor if traffic drops unexpectedly. | Apply RIs strictly to steady-state floor (`~2,329` claims/day baseline + `5` PostgreSQL core tiers) while keeping CAT `500`-concurrent bursts on HPA/Spot elasticity. |

---

## Resulting Architecture Principles & Guidelines *(Graduated to `D1_ArchitectureOverview`)*

1. **`PRN-02` Compute Selection: Pre-Warmed AKS vs. Serverless/Spot *(Finalized via `ADR-007`)*:** Run latency/CAT-critical Java 21 services (`fnol-intake`, `claims-adjudication`, `claims-ledger`, `fraud-scoring <= 300ms`) on pre-warmed earmarked `3`-AZ AKS pools (`NFR-02-Throughput-500-Concurrent`); route idempotent async/SFTP/batch jobs to Serverless (`Functions`/`ACA`) or AKS Spot pools (`INF-G2`).
2. **`PRN-08` Shared Enterprise Platform Consumption with Earmarked CAT Capacity *(Finalized via `ADR-007`)*:** Consume shared Enterprise AKS & Kafka to lower base FinOps overhead, guarded by namespaces, Istio STRICT mTLS, `ResourceQuotas`, earmarked AKS node pools, `3–6` AZ Kafka brokers (`unclean.leader.election=false`, `<= 60%` CPU / `< 70%` disk ceilings), and client quotas.

---

## Architectural Fitness Functions (`APP-G4`, `INF-G1`..`INF-G5`)

| Fitness Function | Execution Stage | Pass/Fail Gate |
| :--- | :--- | :--- |
| **1. Policy-as-Code & Zero Public Endpoint Gate** | CI/CD (`Terraform plan` + OPA/Azure Policy `INF-G4`) | Blocks apply if any PostgreSQL, Redis, Key Vault, Kafka, or Blob resource exposes public IP access or omits TLS 1.3 / AES-256 CMK encryption. |
| **2. Paired-Region Chaos Failover Drill (`INF-G3`)** | Quarterly GameDay (Staging / Pre-Prod) | Simulated Primary Region blackout MUST execute GitOps DR cutover cleanly within `<= 4h` wall-clock `RTO` and `<= 1h` `RPO` (`NFR-04-DR-RTO4h-RPO1h`) with zero `claims-ledger` imbalance. |
| **3. CAT Storm `k6` + Noisy-Neighbor Capacity Gate** | Pre-Prod Release Gate | Under `500` concurrent FNOL submissions + competing non-Claims background namespace load, `claims-intake` maintains `>= 99.9%` success and Kafka `UnderReplicatedPartitions` remains `0`. |
| **4. Istio STRICT mTLS Enforcement Test** | Continuous / Pre-Prod (`NFR-05-Zero-Trust-Security`) | Plaintext pod-to-pod curl probe inside AKS namespaces MUST be `100%` rejected at the Envoy sidecar boundary. |

---

## Revisit When

1. **Multi-Cluster Enterprise Quota Saturation:** Enterprise Platform shared AKS upgrade freezes or noisy-neighbor events impact Claims fortnightly velocity (`> 2` blocked deployments/quarter) or breach CAT SLOs → graduate Claims onto a **Dedicated Single-Tenant AKS Cluster** via existing Terraform `aks-workload-pools` modules (`zero` app code changes).
2. **In-Country Multi-Region Active-Active Requirement:** Statutory regulation in `MKT-06` or new acquisitions requires `RTO < 15 min` or independent regional sovereignty → detach `MKT-06` (`PRN-13`) into an independent regional Azure Landing Zone cell.
3. **FinOps Serverless Maturity:** Azure Container Apps dedicated workload profiles eliminate `<= 200ms` cold-start variance and support Istio SPIFFE workload parity → evaluate consolidating non-ML services off self-managed HPA node pools.
