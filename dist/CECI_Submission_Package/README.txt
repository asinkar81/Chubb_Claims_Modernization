================================================================================
PROTECTYOU INSURANCE — CLAIMS MODERNISATION ARCHITECTURE SUBMISSION
Chubb Engineering Center of Innovation (CECI) | Senior Solution Architect THA
================================================================================

1. REVIEWER ORIENTATION & SUBMISSION PACKAGE STRUCTURE
--------------------------------------------------------------------------------
This submission applies an AI-DLC Docs-as-Code methodology grounded in explicit
Single-Source-of-Truth (SSOT) specifications (`00-specs/`), verifiable Weighted
Multi-Criteria Decision Analysis (MCDA), Anti-Slop gates, and transparent
human-challenge tracking (`D7_AIJournal`).

Package Contents:
- D1_ArchitectureOverview/D1_ArchitectureOverview.pdf
    -> Proposed Solution Narrative, Scope & FR/NFR Cross-Reference, 15 Architecture
       Principles, Current-State C4 L1 + Target C4 L1/L2 + ACORD Cardinality, All 6
       Persona Journey Diagrams (JRN-01..JRN-06), Infra/Resilience/DR Summary,
       4-Squad Operating Model, Strangler Phased Value Delivery, TCO/Licensing & RAID Log. (APP, BIZ)
- D2_IntegrationBlueprint/D2_IntegrationBlueprint.pdf
    -> APIM Governance, OpenAPI 3.1 & AsyncAPI 3.0 Contracts, Kafka Topic Registry,
       Scoped Hybrid Saga Sequence, 4 ACL Bridges (PolicyMaster/ClaimsCore/Partner/DMS). (INT)
- D3_SecurityArchitecture/D3_SecurityArchitecture.pdf
    -> Zero-Trust Hub-Spoke & Istio STRICT mTLS, Persona RBAC/PIM (PER-01..PER-07),
       1-6 HSM KEKs + pg-privacy-dek-registry Crypto-Shredding, STRIDE DFD,
       3 Concrete Sentinel KQL Rules, SOX ITGC 4 Pillars, 6-Market Matrix. (SEC)
- D4_InfrastructureDesign/D4_InfrastructureDesign.pdf + finops_model.xlsx
    -> Management Group/OPA Policies, Shared Enterprise AKS + Spot/Serverless,
       3-6 AZ Kafka Broker Sizing (25/50 MB/s), Active-Passive Paired DR & Chaos
       GameDays, Modular Terraform Reference, 3-Year Azure FinOps Model. (INF)
- D5_DataArchitecture/D5_DataArchitecture.pdf + nfr_data_traceability.xlsx
    -> 4 Storage Technologies & 5 Dedicated PostgreSQL Flexible Servers (CP/EC),
       LIST/RANGE/HASH + RLS Sharding, Bitemporal PolicySnapshot (tstzrange+btree_gist),
       Dual-Path Fraud (Java 21 + ONNX JNI + Async Blind-Index Ring), Purview Data Mesh. (DAT)
- D6_ADRs/ADR-001..ADR-007 PDFs (7 Michael Nygard+ MCDA Decision Records)
    -> ALL 7 ADRs (ADR-001..ADR-007): Human-Accepted & Signed Off
- D7_AIJournal/D7_AIWorkingJournal.pdf (& Markdown source)
    -> 34 Structured AI-DLC Interaction & Human-Challenge/Override Logs (D7-01..D7-34).

2. NFR QUICK-INDEX (00-specs/nfr-matrix.yaml)
--------------------------------------------------------------------------------
- NFR-01-Availability-99.9      : 99.9% FNOL API -> D1, D2, D4, ADR-001/003/005/007
- NFR-02-Throughput-500-Concurrent: 500 CAT FNOLs -> D1, D2, D4, D5, ADR-001/003/004/007
- NFR-03-Read-Latency-200ms     : <=200ms P95 Read -> D1, D2, D5, ADR-002/003/004
- NFR-04-DR-RTO4h-RPO1h         : RTO<=4h / RPO<=1h -> D4, D5, ADR-004/007
- NFR-05-Zero-Trust-Security    : Zero Implicit Trust -> D2, D3, D4, ADR-001/002/007
- NFR-06-Fraud-Latency-300ms    : <=300ms Fraud ML -> D1, D2, D5, ADR-002/005
- NFR-07-Retention-10yr-Audit   : 10-Yr WORM & Hash Audit -> D1, D3, D5, ADR-001/004
- NFR-08-PII-Field-Encryption   : TLS 1.3 + HSM DEK Crypto-Shredding -> D2, D3, D5, ADR-001/004
================================================================================
