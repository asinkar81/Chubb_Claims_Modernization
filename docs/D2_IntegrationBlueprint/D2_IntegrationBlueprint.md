# D2 — Integration Blueprint (ProtectYou Insurance)

> `[WORKING DRAFT — Phase 1 Seed | Finalized in Phase 3B after ADR-001..ADR-007]`  
> Captures Phase 1 integration, ACL, CDC, API, and eventual-consistency design seeds prior to Phase 3B/3C authoring.

---

## 1. Event Backbone & Partitioning Seeds (`ADR-001`)
- `[WORKING DRAFT]`: Evaluate Confluent Cloud vs. Azure Event Hubs for Kafka vs. Service Bus/Event Grid vs. Strimzi; incorporate shared Enterprise Platform Kafka tenancy assumption (topic prefixes, `SASL_OAUTHBEARER` ACLs, guaranteed client throughput quotas for `NFR-02` CAT bursts).
- `[WORKING DRAFT]`: Partition high-volume claims topics by `claim_id` / `fnol_id`—**never** by `market_id` alone (6 markets = 6-partition cap bottleneck during single-market storm). Carry `market_id` in envelope metadata; enforce zero plaintext PII in keys, headers, or DLQs (`NFR-08`).
- `[WORKING DRAFT]`: Schema Registry (`BACKWARD_TRANSITIVE` compatibility) + DLQ quarantine + Transactional Outbox pattern (`idempotency_keys` 24–72h TTL in `claims_intake`).

---

## 2. Four Purpose-Built Anti-Corruption Layers (ACLs) & CDC Seeds (`ADR-003`, `ADR-006`)
1. **`PolicyMaster` ACL (`policymaster-acl-service`, Squad 1 — Long-Lived):**
   - Bridges COBOL mainframe `PolicyMaster` (including Billing grace/delinquency status) into Azure PostgreSQL **`PolicySnapshot` bitemporal ODS**.
   - **CDC Debate (`ADR-003`):** Interim nightly ETL bridge in Wave 1 → target **IBM CDC (IIDR) / Mainframe CDC** (explaining why OSS Debezium targets distributed SQL/Db2 LUW rather than native COBOL VSAM/IMS/Db2 z/OS) → **Kafka Streams / ACL consumer** translating EBCDIC copybooks to ACORD semantics (`Policy`, `Coverage`, `BillingStatus`).
   - Same-day inception gap (`POLICY_NOT_FOUND_IN_SNAPSHOT`) handled via one tightly budgeted, circuit-broken ExpressRoute fallback lookup (`NFR-01`, `NFR-02`, `NFR-03`).
2. **`ClaimsCore` Strangler-Fig ACL (`claimscore-strangler-acl`, Squad 1 — Transitional 18-Month Sunset):**
   - Bidirectional coexistence using **Debezium SQL Server 2016 CDC** + `origin_system`/`correlation_id` echo suppression + daily SOX control-total reconciliation (`INDEMNITY`, `ALAE`).
3. **Partner Network ACL (`partner-gateway-acl-service`, Squad 4 — Permanent):**
   - Normalizes `PER-05-Repairer-Surveyor` and `PER-06-Legal-Recovery-Partner` REST/Webhook + transitional SFTP CSV/XML drops into canonical ACORD events; supports optional transitional **OpenPGP** file-level encryption for legacy SFTP batch drops until REST/TLS 1.3 cutover.
4. **Legacy DMS ACL (`document-service`, Squad 1 — Transitional):**
   - Read-through adapter for historical API-less DMS artifacts while all new uploads (`JRN-02-CAT-Storm-Intake`) route directly to Azure Blob Storage (WORM).

---

## 3. Enterprise Ecosystem Touchpoints & Eventual Consistency Mechanics (`ADR-002`, `ADR-004`)
- `[WORKING DRAFT — AS-IS Enterprise Systems]`: Contact Center CCaaS (e.g., Genesys), CRM, Sales/Broker Portals, Billing, Commissions, and Corporate EDW remain AS-IS; only claims-facing touchpoints retrofit onto APIM REST APIs (`<= 200ms` P95 read `NFR-03`), Kafka status feeds, and Medallion Gold data products.
- `[WORKING DRAFT — Eventual Consistency Workflow]`: Causal ordering (`claim_id` partition key + monotonic `event_version`), Read-Your-Own-Writes UX (`202 Accepted` / `fnol_id` / ETag / sticky primary fallback post-FNOL), Saga Hybrid Choreography/Process-Manager compensations (`PAYMENT_VOIDED`), and `280ms` circuit breaker on `fraud-scoring-service` (`NFR-06`, with optional async 3rd-party fraud consortium enrichment).
- `[WORKING DRAFT — Contracts (Phase 3C)]`: `contracts/openapi-claims-v1.yaml`, `contracts/asyncapi-events-v1.yaml`, `00-specs/topic-registry.yaml`, API deprecation policy, and circuit-breaker/retry SLA tables.
