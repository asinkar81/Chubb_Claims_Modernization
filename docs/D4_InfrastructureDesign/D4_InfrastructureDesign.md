# D4 — Infrastructure & Cloud Design (ProtectYou Insurance)

- **Document Status:** Finalized Phase 3B Submission Deliverable *(Aligned to `D1`, `ADR-001`, `ADR-004`, `ADR-007`, `iac-reference/`, `finops_model.xlsx`)*
- **Initiative:** ProtectYou Insurance — Claims Modernisation Initiative (`CECI` Take-Home Assessment)
- **Primary Rubric Coverage:** `INF-B1`–`INF-G5`, `SEC-S1`, `SEC-G1`

---

## 1. Azure Selection, Management Group Policy & Hub-Spoke Network (`INF-B1`, `INF-B2`, `INF-S1`, `INF-G1`)

ProtectYou mandates **Microsoft Azure** as the target cloud (`ADR-007` `4.85/5.00`). Infrastructure governance inherits downward through an **Azure Management Group Hierarchy** (`Tenant Root` → `ProtectYou Platform / Claims Landing Zone` → `Production` / `Non-Production`), enforcing **Azure Policy guardrails (`INF-G1`)**:
- Deny public IP addresses and `public_network_access_enabled = true` on all `5` PostgreSQL Flexible Servers, Redis Enterprise, Key Vault Managed HSM, Kafka Private Link, ADLS Gen2, and Blob Storage.
- Require `TLS 1.3` (or `min TLS 1.2` for transitional partner webhooks), `AES-256 CMK`, `ZoneRedundant` HA across `3` Availability Zones, and `>= 3,650`-day WORM retention locks (`iac-reference/policy/azure-policy-guardrails.rego`).

![Hub-Spoke Network & Active-Passive Paired-Region DR](../../diagrams/rendered/hub-spoke-network-dr.png)

#### Table 1.1 — Hub-Spoke & Paired-Region DR Diagram-to-Text Parity Summary (`INF-S1`, `INF-S3`)
| Zone / Component | Azure Services & Sizing | Network / Encryption Control | Role & Mapped NFR(s) |
| :--- | :--- | :--- | :--- |
| **Prod Hub VNet (North-South Perimeter & Transit)** | Azure Front Door WAF, VNet-injected APIM, Azure Firewall + Bastion, **Static NAT Gateway**, ExpressRoute Gateway (`Private Peering`) | Anycast `TLS 1.3`, APIM private origin, partner IP allowlists, Firewall FQDN filter, deterministic outbound NAT IPs | North-south ingress (`<= 200ms` APIs & `SSH-2` SFTP allowlisting), outbound SFTP/webhook static-IP egress (`UDR 0.0.0.0/0`), ExpressRoute bridge (`NFR-01-Availability-99.9`, `NFR-03-Read-Latency-200ms`) |
| **Prod Workload Spoke (East-West Compute)** | Shared Enterprise AKS (`claimscore` `3`-AZ earmarked pool `D8s_v5` 3–24 nodes) + `Azure Functions`/`ACA`/`Spot` (`D4s_v5`) | Dedicated namespaces, Calico `NetworkPolicies`, `Istio STRICT` mTLS, `ResourceQuotas` | Pre-warmed latency/CAT Single-Stack Java 21 pods + serverless `partner-gateway-acl-service` (`OpenPGP` decrypt) / Spot batch (`NFR-02-Throughput-500-Concurrent`, `NFR-06-Fraud-Latency-300ms`) |
| **Prod Data & SFTP Spoke (Private Endpoints)** | `5x` PostgreSQL Flexible Servers, Shared Kafka (`3–6` AZ brokers), Redis Enterprise, Managed HSM, **Blob Native SFTP (`v2`)**, Blob WORM, ADLS Gen2 | Private Endpoints only (`0` public IPs on PaaS), Defender malware scan -> Event Grid, `SASL_OAUTHBEARER`, CMK + `RLS` | Zero-Trust isolated operational data stores, transitional `18`-month SFTP landing bridge, and event backbone (`NFR-05-Zero-Trust-Security`, `NFR-07-Retention-10yr-Audit`, `NFR-08-PII-Field-Encryption`) |
| **Non-Production Subscription (`Dev`/`QA`/`Pre-Prod`)** | Isolated Non-Prod Hub (`WAF`/`APIM`/test SFTP) + Non-Prod AKS, Kafka & PostgreSQL (`K6` storm perf cluster) | Azure Policy denies VNet peering/routing to `Prod` (`INF-G1`), separate Entra ID apps/HSMs, synthetic masked data only (`0%` Prod PII) | Safe CI/CD promotion, Chaos GameDays, and `500`-concurrent `K6` load validation without cross-environment blast radius or PII leakage (`NFR-02-Throughput-500-Concurrent`, `NFR-08-PII-Field-Encryption`) |
| **Prod Paired Region (Warm DR)** | GitOps AKS standby pools, PostgreSQL geo-async Read Replicas, Kafka Cluster Linking / MM2, `RA-GZRS` Storage, HSM sync | Private Link + automated DNS Front Door health-probe failover | Single geopolitical region active-passive DR meeting `RTO <= 4h`, `RPO <= 1h` (`NFR-04-DR-RTO4h-RPO1h`, `AMB-02`) |

### 1.1 Production vs. Non-Production Segregation & Traffic Controls (`INF-S1`, `INF-G1`)

- **Subscription & Management-Group Blast-Radius Isolation (`Prod` vs. `Non-Prod`):** `Production` (`3`-AZ primary region + paired DR) and `Non-Production` (`Dev`, `QA`, `K6` storm performance) live in separate Azure Subscriptions under the `ProtectYou Platform / Claims Landing Zone` Management Group. Azure Policy (`INF-G1`) blocks `Microsoft.Network/virtualNetworks/virtualNetworkPeerings` between `Production` and `Non-Production` VNets, forbids cross-subscription Key Vault HSM access, and restricts Non-Prod CI/CD runners to synthetic/tokenized datasets (`0%` raw claimant PII outside `Production`).
- **North-South vs. East-West Routing Discipline (`Table 1.2`):** ProtectYou routes every external boundary hop (`North-South`) through `Prod Hub` inspection appliances (`WAF` + `APIM` or `Azure Firewall` + `Static NAT Gateway`), while internal microservice and Private Endpoint calls (`East-West`) stay on direct VNet links protected by `Istio STRICT` mTLS and Calico `NetworkPolicies`—avoiding `5–10 ms` per-hop Azure Firewall hairpin penalties on `<= 200ms` reads (`NFR-03-Read-Latency-200ms`) and `<= 300ms` fraud calls (`NFR-06-Fraud-Latency-300ms`).

#### Table 1.2 — North-South (Ingress & Egress) vs. East-West Traffic Matrix (`INF-S1`, `NFR-05-Zero-Trust-Security`)
| Traffic Axis | Flow Path & Scope | Enforcement Controls | Latency / Operational Trade-Off |
| :--- | :--- | :--- | :--- |
| **North-South Ingress (APIs)** | `PER-01-Claimant` / `PER-05-Repairer-Surveyor` / `PER-06-Legal-Recovery-Partner` HTTPS → Azure Front Door `WAF` → VNet-injected `APIM` → `AKS` | `TLS 1.3`, `WAF` OWASP CRS, OAuth2/JWT + Entra scope checks, `120 req/min` partner quota | Adds `~15–20 ms` gateway hop (`APIM` + `WAF`) and APIM capacity cost in exchange for unified cross-market perimeter control |
| **North-South Ingress (SFTP)** | Legacy `PER-05-Repairer-Surveyor` / `PER-06-Legal-Recovery-Partner` batch partners → Azure Firewall DNAT (source IP allowlist) → Private Endpoint `Blob Native SFTP v2` | `SSH-2` public-key + local-user chroot, **Defender for Storage** malware scan prior to Event Grid dispatch | Partner IP onboarding adds `<= 1` day firewall ticket lead time; retires automatically as markets exit SFTP by Month `18` |
| **North-South Egress (Webhooks & Outbound SFTP)** | `AKS` / `partner-gateway-acl-service` → Spoke `UDR 0.0.0.0/0` → Azure Firewall (L7 FQDN allowlist) → **Static NAT Gateway** → Partner endpoints | Deterministic static outbound IPs for partner firewall allowlisting; zero unapproved arbitrary internet egress | Centralizing egress adds one Firewall/NAT hop on external dispatches (`<= 15 ms`), prevented from affecting internal `NFR-03-Read-Latency-200ms` / `NFR-06-Fraud-Latency-300ms` paths |
| **East-West Service & Data Backbone** | `APIM` → `AKS` (`Istio STRICT` mTLS) ↔ `5x` PostgreSQL, Kafka Private Link, Redis, HSM, Blob WORM + `ExpressRoute` bridge | SPIFFE workload identity, Calico L4 deny-all default policies, `SASL_OAUTHBEARER`, PostgreSQL `RLS` (`market_id`) | Bypassing Firewall on internal Private Endpoints preserves `< 5 ms` DB/Redis latency; shifts east-west microsegmentation ownership onto platform `Istio`/Calico GitOps |

### 1.2 Transitional SFTP Integrator Selection (`D2`/`D4` — `JRN-02-CAT-Storm-Intake`, `JRN-03-Adjuster-Adjudication`, `JRN-05-Litigation-Recovery`)

Roughly `70%` of legacy repairer, surveyor (`PER-05-Repairer-Surveyor`), and legal (`PER-06-Legal-Recovery-Partner`) partners rely on SFTP drops during Wave 1–6 coexistence (`ADR-006`) before retiring onto APIM REST/webhooks by Month `18`. Three Azure integration patterns were evaluated (`Table 1.3`):

#### Table 1.3 — Transitional SFTP Integrator Comparison (`Azure Blob Native SFTP v2` Selected)
| SFTP Integrator Option | Runtime Mechanism & Security Control | Transitional 18-Month Fit & Cost | Operational Trade-Off Accepted |
| :--- | :--- | :--- | :--- |
| **Selected: Azure Blob Storage Native SFTP (`v2`) + Event Grid → Functions/ACA (`partner-gateway-acl-service`)** | Managed `SSH-2` endpoint on an isolated ADLS/Blob Storage SFTP account behind Private Endpoint + Firewall IP allowlist; **Defender for Storage** scans uploaded drops before Event Grid triggers `partner-gateway-acl-service` (Azure Functions/ACA) to unwrap **OpenPGP** via Key Vault HSM and publish ACORD events to `claims.partner.events.v1` | Zero Linux/VM `sshd` patching; toggleable per storage account (`~$0.30/hr` / `~$219/mo` per active bridge account) and cleanly disabled once partners cut over to REST | Storage-account SFTP lacks a multi-step MFT visual designer and caps local users per account (sharded cleanly per market tier if needed); requires strict `~15 min` SFTP toggle automation and relies on `partner-gateway-acl-service` for OpenPGP + schema validation |
| **Rejected: Self-Hosted `SFTPGo` / 3rd-Party Commercial MFT (`GoAnywhere`/`Axway`) on AKS/VMs** | Dedicated stateful MFT pods or Windows/Linux VMs managing `sshd`, virtual folders, and built-in PGP workflows | High fixed commercial MFT licensing + ongoing OS/pod CVE patching for a capability scheduled for retirement by Month `18` | Unjustified capex/run-team operational drag for `60` engineers unless `> 100` complex AS2/EDI protocol transforms remain post-Month `18` |
| **Rejected: Azure Logic Apps (`SFTP-SSH` Managed Connector)** | Outbound polling client connecting to external partner SFTP servers on timer triggers | Client-only connector—cannot host a managed inbound SFTP server for incoming repairer drops and adds per-action polling costs during CAT surges | Rejected as primary SFTP host; retained only as an optional fallback client connector if a specific partner refuses ProtectYou-initiated push from `partner-gateway-acl-service` via Static NAT Gateway |

---

## 2. Shared Enterprise AKS Hybrid Compute & Physical Kafka Broker Sizing (`INF-B3`, `INF-S2`, `INF-G2`, `INF-G5`)

- **Hybrid Compute Strategy (`ADR-007`, `PRN-02`, `PRN-08`):**
  1. **Earmarked Claims AKS Pools (`claimscore`):** Consumes the Enterprise Platform's shared AKS control plane while protecting Claims SLAs via `3`-AZ pre-warmed `Standard_D8s_v5` nodes (`min=3`, `max=24` HPA/KEDA), `PriorityClass`, and `PodDisruptionBudgets` for `fnol-intake-service`, `policymaster-acl-service`, `claims-adjudication-*`, `claims-ledger-*`, and `fraud-scoring-service` (`Java 21 + ONNX JNI <= 300ms`).
  2. **Spot & Serverless Offloading (`INF-G2`):** Routes idempotent async/SFTP/batch jobs (`partner-gateway-acl` SFTP drops, `document-service` post-processing, `sox_reconciliation_batches`, cold WORM rehydration) onto `claimsspot` (`Standard_D4s_v5` Spot nodes, `max=8`) or scale-to-zero Azure Functions/ACA—saving `~60%–80%` on batch compute without risking cold starts on interactive paths.
- **Physical Kafka Node Sizing & Operational Resilience (`INF-G5`, `ADR-001` Handoff):**
  - **Topology:** **`3`–`6` brokers distributed across `3` AZs (`broker.rack`)** on Shared Enterprise Kafka (with identical footprint reserved for Dedicated Confluent Cloud fallback), configured with **`replication.factor = 3`**, **`min.insync.replicas = 2`**, and **`unclean.leader.election.enable = false`**.
  - **Capacity Math (`NFR-02-Throughput-500-Concurrent`):** `500–1,000` FNOL/s × `~4` internal events × `~4 KB` = `~16 MB/s` burst → **`25 MB/s` ingress client quota** × `3x` replication = **`75 MB/s` sustained cluster write/replication bandwidth** + **`50 MB/s` consumer egress quota**. Pooled NVMe capacity is sized at **`2–4 TB`** (`~20 GB/yr` steady-state + multi-day CAT storm replay across `14–30d` hot retention, enforced by `log.retention.bytes`).
  - **Noisy-Neighbor Ceilings:** Enforce per-tenant `producer_byte_rate`/`consumer_byte_rate` quotas, cap steady broker utilization at **`<= 60%` CPU** and **`< 70%` disk**, and alert on `UnderReplicatedPartitions > 0` or `OfflinePartitionsCount > 0`.

---

## 3. Active-Passive DR, Chaos Engineering GameDays & Observability (`INF-B4`, `INF-S3`, `INF-G3`)

- **Why Active-Passive Warm Standby Beats Active-Active Multi-Region (`ADR-007` `4.85` vs. `2.95`):** `NFR-04-DR-RTO4h-RPO1h` (`AMB-02`) mandates `RTO <= 4h`, `RPO <= 1h` within a single geopolitical region. Active-Active across `2` regions doubles 24/7 AKS/Kafka/DB TCO and risks `CP` double-entry conflict/split-brain on `pg-claims-ledger`. Warm Standby delivers **local 3-AZ failover in `< 5 min` (`RPO ~0`)** and **regional Paired-Region failover in `1.5–2.5 hours` (`RPO <= 15 min` DB / `<= 5 min` Kafka MM2)** cleanly inside `<= 4h`/`<= 1h`.
- **Quarterly Chaos Engineering & DORA GameDay Plan (`INF-G3`):**

#### Table 3.1 — Chaos Engineering & DR Verification Matrix (`INF-G3`)
| GameDay Scenario | Fault Injection Mechanism | Expected System Behavior & SLA Target | DORA / SRE Metric Tracked |
| :--- | :--- | :--- | :--- |
| **1. Full Primary AZ Blackout** | Azure Chaos Studio shuts down AZ-1 VMs/nodes | Zero dropped `POST /v1/fnol` (`PDB` + `3`-AZ PostgreSQL HA + `RF=3` Kafka); `< 5 min` stabilization | `Change Failure Rate`, `Availability SLI >= 99.9%` |
| **2. Paired-Region Failover Drill** | DNS blackout + simulate Primary Region loss | GitOps Terraform/ArgoCD scales standby AKS pools, promotes `5` PostgreSQL replicas (`RPO <= 15m`), switches MM2 consumer offsets & Front Door in `<= 2.5h` (`<= 4h` NFR) | Verified `MTTR`, measured `RTO`/`RPO` |
| **3. Fraud & `PolicyMaster` Blackout** | Toxiproxy injects `400ms` on fraud / drops ExpressRoute | `280ms` fraud CB → `FRAUD_SCORE_PENDING_ASYNC`; `500ms` `PolicyMaster` CB → `COVERAGE_VERIFICATION_PENDING`; zero `HTTP 5xx` surge | `NFR-01-Availability-99.9` resilience & queue drain time |

- **Observability Stack:** Single-Stack Java 21 OpenTelemetry SDKs (`W3C traceparent` + tokenized `correlation_id`, `0%` PII) stream telemetry into **Azure Monitor / Log Analytics**, **Azure Managed Prometheus & Grafana** (burn-rate dashboards), **Microsoft Sentinel** (`SEC-G4` KQL), and fortnightly DORA deployment tracking.

---

## 4. Modular GitOps Terraform & FinOps Model (`INF-B5`, `INF-S4`, `INF-S5`, `INF-G4`, `INF-G5`)

Infrastructure lives in `iac-reference/` (`main.tf`, `variables.tf`, `modules/hub-spoke-network`, `modules/aks-workload-pools`, `modules/postgresql-context`, `modules/kafka-quotas`, `modules/security-hsm-worms`) validated before `apply` by **OPA / Conftest Policy-as-Code** (`iac-reference/policy/azure-policy-guardrails.rego`) and ArgoCD/GitHub Actions drift detection (`INF-G4`).

#### Table 4.1 — Azure FinOps SKU Summary & Year-3 Optimization Path (`docs/D4_InfrastructureDesign/finops_model.xlsx`)
`[ASSUMPTION: Monthly and annual cost figures below reflect Azure West Europe baseline retail reference pricing assumptions vs. 1-Yr/3-Yr Reserved Instances and Spot/Serverless levers modeled in finops_model.xlsx.]`

| Cost Line Item (SKU / Tier) | Quantity / Sizing | Pay-As-You-Go (Est. $/mo) | Year 1–3 Optimization Lever | Optimized Est. $/mo (`Year 3`) |
| :--- | :--- | :---: | :--- | :---: |
| **1. AKS Earmarked Pool (`Standard_D8s_v5`) + Spot (`D4s_v5`)** | `3`–`24` regular (floor `3`) + `0`–`8` Spot | `$2,150` | `3`-Yr RI on `3`-node steady floor (`~38%` off) + `70%` Spot/Serverless batch | **`$1,390`** |
| **2. `5x` PostgreSQL Flexible Server (`GP_Standard_D4s_v3`/`D4ds_v5` 3-AZ HA + Replicas)** | `5` primary HA + `2` read replicas + DR async | `$4,600` | `3`-Yr RI compute (`~40%` off) + Hot->Cool/WORM `2y` partition archival (`ADR-004`) | **`$2,920`** |
| **3. Shared Enterprise Kafka Allocation (`3–6` AZ Brokers, `25/50 MB/s`)** | Internal platform chargeback (`2–4 TB` NVMe + MM2 DR) | `$2,800` | Shared Enterprise cluster amortization (`~35%` vs. standalone Dedicated cluster) | **`$1,950`** |
| **4. Azure Cache for Redis Enterprise (`E10` 3-AZ)** | `1` Primary + Geo-DR (`Online Fraud + Policy + DEK`) | `$1,250` | `1`-Yr RI + strict `60s`/`TTL` key eviction sizing | **`$950`** |
| **5. Hub Networking, APIM (`Standard v2`/`Premium`), HSM & Sentinel** | WAF + Firewall + ExpressRoute + `1–6` HSM KEKs | `$3,400` | Shared Enterprise Hub Firewall/ExpressRoute + Sentinel ingestion filtering | **`$2,650`** |
| **6. Blob `RA-GZRS` Cool/Archive `WORM` + `ADLS Gen2 Delta Lake`** | Growing to `~15–25 TB` over 3 yrs (`10-yr` retention) | `$650` | Automated `Hot -> Cool (2y) -> Archive WORM (5y)` lifecycle policy (`DAT-G5`) | **`$460`** |
| **Total Estimated Platform Run Rate (`excl. Wave 1-18 ClaimsCore dual-run`)** | **Steady-State Monthly / Annualized** | **`$14,850 / mo`** (`$178.2k/yr`) | **RI + Spot/Serverless + Shared Tenancy + Tiered WORM (`~30.5%` Net Savings)** | **`$10,320 / mo`** (`$123.8k/yr`) |
