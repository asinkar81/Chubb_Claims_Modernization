# D4 — Infrastructure & Cloud Design (ProtectYou Insurance)

> `[WORKING DRAFT — Phase 1 Seed | Finalized in Phase 3B after ADR-001..ADR-007]`  
> Captures Phase 1 Azure compute, shared-platform tenancy, observability, DR, and FinOps seeds prior to Phase 3B/3C authoring.

---

## 1. Enterprise Platform Shared-Tenancy & Hybrid Compute Seeds (`ADR-007`)
- `[WORKING DRAFT — Shared Platform Tenancy]`: Leverage Enterprise Platform Engineering team's **shared multi-tenant AKS control plane** and **shared Enterprise Kafka cluster** to cut base platform/SRE overhead (`FinOps`), while mitigating `NFR-02-Throughput-500-Concurrent` CAT-storm noisy-neighbor contention through:
  - **Earmarked Claims AKS node pools** (pre-warmed multi-AZ nodes with `PriorityClass`, `ResourceQuota`, `PodDisruptionBudget`, and HPA) dedicated to latency/burst-sensitive services (`fnol-intake-service`, `claims-adjudication-*`, `claims-ledger-*`, `fraud-scoring-service <= 300ms`).
  - **Hybrid Serverless / Spot Offloading (`PRN-02`):** Route non-latency-sensitive async/SFTP/batch jobs (`partner-gateway-acl` SFTP bridge, async doc post-processing, SOX daily recon) to **Azure Functions / Azure Container Apps (ACA)** or **AKS Spot/Preemptible node pools** (`INF-G2`).
  - **Kafka Broker Sizing, Operational Resilience & Quotas (`INF-G5`):** Size shared Enterprise Kafka allocation *and* Dedicated Confluent Cloud fallback (`ADR-001`) at **minimum `3`–`6` brokers across 3 AZs (`broker.rack`)** handling `25 MB/s` ingress × `3x` replication (`75 MB/s` cluster write/replication) + `50 MB/s` consumer egress + `14–30d` NVMe headroom (`~20 GB/yr` steady-state + CAT storm replay buffer). Enforce `unclean.leader.election.enable = false`, per-tenant `producer_byte_rate`/`consumer_byte_rate` quotas, `log.retention.bytes` disk caps, `<= 60%` CPU / `< 70%` disk ceilings, Prometheus alerts on `UnderReplicatedPartitions > 0` / `OfflinePartitionsCount > 0`, and **Cluster Linking / MirrorMaker2** regional DR (`NFR-04-DR-RTO4h-RPO1h`).

---

## 2. Hub-Spoke Network, Hybrid Connectivity & Observability Plane
- `[WORKING DRAFT — Network]`: Azure Management Group hierarchy + Azure Policy inheritance (`INF-G1`), Hub-Spoke VNet (Hub: Azure Firewall, Bastion, ExpressRoute Gateway to `PolicyMaster`/`ClaimsCore`/`Legacy DMS`; Spokes: AKS, PaaS Private Endpoints).
- `[WORKING DRAFT — Observability & DORA]`: OpenTelemetry SDKs + OTel Collector (`W3C traceparent` + `correlation_id`) → **Azure Monitor / Log Analytics**, **Azure Managed Prometheus & Grafana** (SLI/SLO burn-rate dashboards for `NFR-01-Availability-99.9`–`NFR-06-Fraud-Latency-300ms`), **Microsoft Sentinel** (`SEC-G4`), plus **k6 / Azure Load Testing** CI/CD fitness gates and DORA deployment metrics for 4 squads.

---

## 3. Disaster Recovery (`NFR-04-DR-RTO4h-RPO1h`), GitOps IaC & FinOps *(To Finalize in Phase 3B/3C)*
- `[WORKING DRAFT — DR]`: Primary 3-Availability-Zone deployment (`RPO ~0`, `RTO < 5m` for zonal failure) + Active-Passive warm-standby failover to Azure Paired Region (`RTO <= 4h`, `RPO <= 1h` per `NFR-04-DR-RTO4h-RPO1h` / `AMB-02`), tested via Chaos Engineering / DORA-aligned GameDays (`INF-G3`).
- `[WORKING DRAFT — IaC & FinOps (Phase 3B/3C)]`: Terraform module tree (`iac-reference/modules/`) + GitOps drift detection & OPA/Azure Policy (`iac-reference/policy/`) + `finops_model.xlsx` with >= 3 verified Azure SKU line items, Reserved Instances, Spot savings, and Year 3 optimization path (`[VERIFY IN AZURE CALCULATOR]`).
