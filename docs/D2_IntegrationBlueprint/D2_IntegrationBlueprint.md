# D2 — Integration Blueprint (ProtectYou Insurance)

> `[WORKING DRAFT — Phase 1 Seed | Finalized in Phase 3B after ADR-001..ADR-007]`  
> Captures Phase 1 integration, ACL, CDC, API, and eventual-consistency design seeds prior to Phase 3B/3C authoring.

---

## 1. Event Backbone & Partitioning Seeds *(Synced from `ADR-001` Draft)*
- `[WORKING DRAFT]`: **Shared Enterprise Platform Apache Kafka Cluster** over Azure Private Link (`claims.*` namespaces, `SASL_OAUTHBEARER` Entra Workload Identity ACLs, earmarked `25 MB/s` ingress / `50 MB/s` egress client quotas for `NFR-02-Throughput-500-Concurrent`, with Dedicated Confluent Cloud Private Link as zero-code-change fallback).
- `[WORKING DRAFT]`: Partition high-volume topics by `claim_id` / `fnol_id` (**24 partitions** on `claims.intake.fnol.v1`, **12 partitions** on downstream topics; `replication.factor=3`, `min.insync.replicas=2`, `acks=all`)—**never** by `market_id` alone. Carry `market_id`, `correlation_id`, `traceparent`, `raw_payload_hash` (`SHA-256`), and tokenized `actor_id` in envelope metadata; zero plaintext PII in keys, headers, or DLQs (`NFR-08-PII-Field-Encryption`).
- `[WORKING DRAFT]`: Confluent Schema Registry (`BACKWARD_TRANSITIVE` compatibility, 28-day dual-publish deprecation) + **Effectively-Once Processing** (`At-Least-Once Transactional Outbox` + `enable.idempotence=true` + consumer `processed_event_ids` / `idempotency_keys` 24–72h TTL) + fail-closed ACL quarantine (zero silent truncation; raw encrypted inbound payload archived to WORM with `raw_payload_hash` for `JRN-05-Litigation-Recovery` non-repudiation) + DLQ (`3` retries `100ms/500ms/2000ms` → `claims.<context>.dlq.v1`).

---

## 2. Four Purpose-Built Anti-Corruption Layers (ACLs) & CDC Seeds (`ADR-003`, `ADR-006`)
1. **`PolicyMaster` ACL (`policymaster-acl-service`, Squad 1 — Long-Lived, `ADR-003`):**
   - Bridges COBOL mainframe `PolicyMaster` (including Billing grace/delinquency status) into Azure PostgreSQL **`PolicySnapshot` bitemporal ODS** (`valid_time` + `system_time` via `tstzrange`).
   - **Two-Stage CDC & Translation (`ADR-003`):** Wave 1 hourly/nightly delta bridge → target **IBM CDC (`InfoSphere Data Replication / IIDR` for z/OS)** (explaining why OSS Debezium fits `ClaimsCore` SQL Server 2016 rather than native COBOL VSAM/IMS or Db2 for z/OS) → **`Kafka Streams` inside `policymaster-acl-service`** decoding EBCDIC/`COMP-3` copybooks into ACORD semantics (`Policy`, `Coverage`, `BillingStatus`) with `raw_payload_hash` fail-closed DLQ quarantine.
   - Same-day inception gap (`POLICY_NOT_FOUND_IN_SNAPSHOT`) handled via one ExpressRoute lookup protected by a `Resilience4j` Circuit Breaker (`500ms` timeout, `30s` open) and `<= 25 req/s` MIPS-cap rate limiter, degrading gracefully to `202 Accepted` + `COVERAGE_VERIFICATION_PENDING` (`NFR-01-Availability-99.9`, `NFR-02-Throughput-500-Concurrent`, `NFR-03-Read-Latency-200ms`).
2. **`ClaimsCore` Strangler-Fig ACL (`claimscore-strangler-acl`, Squad 1 — Transitional 18-Month Sunset):**
   - Bidirectional coexistence using **Debezium SQL Server 2016 CDC** + `origin_system`/`correlation_id` echo suppression + daily SOX control-total reconciliation (`INDEMNITY`, `ALAE`).
3. **Partner Network ACL (`partner-gateway-acl-service`, Squad 4 — Permanent):**
   - Normalizes `PER-05-Repairer-Surveyor` and `PER-06-Legal-Recovery-Partner` REST/Webhook + transitional SFTP CSV/XML drops into canonical ACORD events; supports optional transitional **OpenPGP** file-level encryption for legacy SFTP batch drops until REST/TLS 1.3 cutover.
4. **Legacy DMS ACL (`document-service`, Squad 1 — Transitional):**
   - Read-through adapter for historical API-less DMS artifacts while all new uploads (`JRN-02-CAT-Storm-Intake`) route directly to Azure Blob Storage (WORM).

---

## 3. Enterprise Ecosystem Touchpoints & Eventual Consistency Mechanics *(Synced from `ADR-002` Draft)*
- `[WORKING DRAFT — AS-IS Enterprise Systems]`: Contact Center CCaaS (e.g., Genesys), CRM, Sales/Broker Portals, Billing, Commissions, Enterprise Consent & Privacy Hub, and Corporate EDW/Snowflake remain AS-IS; only claims-facing touchpoints retrofit onto APIM REST APIs (`<= 200ms` P95 read `NFR-03-Read-Latency-200ms`), Kafka status feeds, and Data Mesh Domain Data Products.
- `[WORKING DRAFT — Scoped Hybrid Saga & Eventual Consistency Workflow]`: Select **Saga Orchestration** (stateless AKS Process-Manager pods inside `claims-adjudication-command-service` backed by durable PostgreSQL `saga_state`, `deadline_at` sweeper via `SELECT ... FOR UPDATE SKIP LOCKED`, post-DB-commit Kafka offset commits, `processed_event_ids`) for the core adjudication/financial lifecycle, paired with **Saga Choreography** over Kafka strictly for non-blocking downstream subscribers (CRM, `fraud-feature-stream-processor`, `partner-ecosystem`, Data Mesh); causal ordering (`claim_id` partition key + monotonic `event_version`), Read-Your-Own-Writes UX (`202 Accepted` / `fnol_id` / `ETag` / short-window primary read fallback post-FNOL), Saga compensations (`PAYMENT_VOIDED`, `ClaimReopened`), and `280ms` circuit breaker on `fraud-scoring-service` (`NFR-06-Fraud-Latency-300ms`).
- `[WORKING DRAFT — Contracts (Phase 3C)]`: `contracts/openapi-claims-v1.yaml`, `contracts/asyncapi-events-v1.yaml`, `00-specs/topic-registry.yaml`, API deprecation policy, and circuit-breaker/retry SLA tables.
