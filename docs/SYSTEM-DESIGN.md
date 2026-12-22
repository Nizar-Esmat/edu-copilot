# System Design Document — `edu-copilot` (D3 + T6)

- **System:** Domain Copilot — Agentic RAG Platform (`edu-copilot`)
- **Domain Pack:** `D3` — Education Curriculum & Assessment Design
- **Mandatory Twist:** `T6` — Document In (OCR with per-page confidence) / Document Out (cited DOCX & PDF exports)
- **Related ADRs:** [ADR-001](adr/001-clean-architecture-and-fastapi.md), [ADR-002](adr/002-chunking-and-retrieval-strategy.md), [ADR-003](adr/003-vector-store-choice.md), [ADR-004](adr/004-orchestration-and-approval-gate.md)
- **Date:** 2026-12-22

This document is divided into two clearly separated parts:

- **Part A — Target Architecture (Unconstrained Production):** How `edu-copilot` is designed to run at multi-institution scale without hackathon/evaluation time constraints.
- **Part B — Implemented MVP & Gap Table:** What is actually built in this repository today, a structured gap table, and candid analysis of trade-offs, rejected alternatives, and expedient choices.

---

## Part A — Target Architecture (Unconstrained Production)

### A.1 High-Level Production Topology

```mermaid
flowchart LR
    U[Instructors / Viewers] --> CDN[CDN & WAF]
    CDN --> GW[API Gateway / Kong / Envoy<br/>TLS, JWT, Distributed Rate Limit]
    GW --> API[FastAPI Stateless Tier<br/>HPA 3-20 Pods]

    API --> REDIS[(Redis Cluster<br/>Semantic & Query Cache<br/>Rate Limit Counters)]
    API --> PG[(Managed PostgreSQL<br/>Primary + Read Replica<br/>Auth, Runs, Approvals, Ledger)]
    API --> VDB[(Managed Vector DB<br/>Qdrant / OpenSearch Cluster)]
    API --> OBJ[(Object Storage / S3<br/>Source PDFs & Exported DOCX/PDF)]
    API --> MQ[[Message Broker<br/>RabbitMQ / SQS]]

    MQ --> OCRW[OCR Worker Pool<br/>Autoscaled CPU/GPU]
    MQ --> EXPW[Export Worker Pool<br/>DOCX / PDF Rendering]
    OCRW --> OBJ
    OCRW --> VDB
    OCRW --> PG
    EXPW --> OBJ
    EXPW --> PG

    API --> VAULT[Secrets Manager<br/>AWS SM / HashiCorp Vault]
    API --> LLM[LLM Gateway<br/>Hosted Primary + Private Fallback]
    API --> OTEL[OpenTelemetry Collector]
    OCRW --> OTEL
    EXPW --> OTEL
    OTEL --> PROM[Prometheus / Grafana]
    OTEL --> LOKI[Loki Log Aggregation]
    OTEL --> TEMPO[Tempo Distributed Traces]
```

### A.2 Production Component Specifications

1. **API Gateway & Distributed Rate Limiting**
   - Edge TLS termination, WAF rules (OWASP CRS), request size caps (protecting PDF upload endpoints), and CORS policy enforced at the gateway.
   - Distributed **sliding-window rate limiting** backed by Redis per `user_id`, `role`, and `IP` (e.g., `60 req/min` for `viewer` QA, `10 req/min` for `lead_instructor` workflow runs, `5 req/min` for corpus ingestion).
   - Gateway validates short-lived RS256 JWTs issued by an external IdP (OIDC / Azure AD / Keycloak) and forwards signed identity headers downstream.

2. **Managed Secrets Vault**
   - All LLM API keys, database credentials, object storage keys, and signing keys live in a managed vault (AWS Secrets Manager / HashiCorp Vault / GCP Secret Manager).
   - Short-lived dynamic DB credentials and automatic 90-day key rotation via External Secrets Operator into Kubernetes pods — zero `.env` files in production.

3. **Async Message Broker & Worker Pools (T6 Heavy Compute)**
   - **OCR Ingestion Pool (`ocr-workers`):** Consumes jobs from SQS/RabbitMQ for scanned PDFs (`pypdfium2` + Tesseract / GPU OCR). Supports exponential retry, dead-letter queue (DLQ), per-page progress events back to Redis pub/sub, and idempotent content-hash deduplication.
   - **Export Rendering Pool (`export-workers`):** Renders DOCX (`python-docx`) and styled PDF (`reportlab` / headless Chromium) packages asynchronously **only after** verifying a persisted `approved` or `edited_and_approved` row in `approval_requests`. Uploads final artifacts to encrypted S3 with short-lived pre-signed download URLs.

4. **Horizontal Autoscaling & Stateless API Tier**
   - Stateless FastAPI pods behind Kubernetes Deployment with Horizontal Pod Autoscaler (HPA) scaling on CPU (70%) and active SSE connection count.
   - Connection pooling via PgBouncer (transaction pooling) in front of managed PostgreSQL.
   - Queue-depth-based autoscaling (KEDA) for OCR and export workers.

5. **Redis Semantic & Query Caching**
   - **Exact query cache:** Normalized `(query_hash, course_code, doc_version, min_ocr_confidence)` TTL 15 min, invalidated on document re-ingestion.
   - **Semantic cache:** Embedding similarity lookup (`cosine >= 0.96`) for repeat student/instructor questions to cut LLM token spend and p95 latency.
   - **Approval/session read-through cache:** Reduces read pressure on PostgreSQL for high-concurrency session views.

6. **Managed Vector Database & Hybrid Search**
   - Dedicated vector/search cluster (Qdrant Cloud or OpenSearch Serverless) separated from transactional OLTP state once corpus exceeds ~1M chunks (see [ADR-003](adr/003-vector-store-choice.md)).
   - Supports tenant/institution isolation namespaces, quantized HNSW indexes, and BM25 lexical fusion without competing with PostgreSQL OLTP memory.

7. **Full Observability Stack (OpenTelemetry + Grafana / Loki / Tempo)**
   - Unified OpenTelemetry SDK auto-instrumenting FastAPI, HTTPX, SQLAlchemy, Redis, and worker queues.
   - **Metrics (Prometheus + Grafana):** RED metrics (`rate`, `errors`, `duration`), SSE disconnect cancellations, OCR low-confidence rate, approval gate turnaround time, and per-model token/USD burn rate.
   - **Logs (Loki):** Structured JSON logs carrying `correlation_id`, `run_id`, `user_id`, and `agent_role` with PII redaction filters.
   - **Traces (Tempo):** End-to-end distributed spans linking gateway -> API -> orchestrator -> each agent -> every LLM/embedding call -> async workers.
   - **Alerting:** PagerDuty/Slack alerts on SLO burn (availability < 99.9%, p95 `/ask` > 4s, DLQ depth > 0, daily LLM cost spike > 2x baseline).

8. **Multi-Stage CI/CD Environments**
   - Environments: `dev` -> `staging` (ephemeral PR previews + live eval gate) -> `prod` (canary rollout 10% -> 50% -> 100%).
   - Mandatory PR gates: `ruff`, `mypy`, `pytest` (unit + integration), `pip-audit`, `gitleaks`, container image scan (Trivy), and RAG evaluation threshold gate (`eval/run_eval.py`).
   - Database migrations executed as a pre-deploy Kubernetes Job with backward-compatible expand/contract rules.

9. **Disaster Recovery (DR), Backups & RPO / RTO Targets**
   - **PostgreSQL:** Multi-AZ synchronous standby, continuous WAL archiving with point-in-time recovery (PITR). **RPO:** <= 5 minutes. **RTO:** <= 30 minutes.
   - **Object Storage (S3):** Versioning enabled + cross-region replication for source PDFs and approved exports. **RPO:** <= 15 minutes. **RTO:** <= 1 hour.
   - **Vector DB:** Daily snapshots + deterministic rebuild pipeline from S3 source corpus.
   - Quarterly automated restore drills verified in an isolated DR VPC.

### A.3 Estimated Monthly Cost Model (Unconstrained Production)

Assumes **~500 active instructors/students**, **~50K queries/month**, **~2,000 D3 workflow runs/month**, and **~5,000 scanned PDF pages/month**:

| Component | Sizing / Assumptions | Est. Monthly Cost (USD) |
| --- | --- | ---: |
| Managed Kubernetes Control Plane + API Nodes | 3x `c6i.large` (autoscaling to 10 peak) | $320 |
| Managed PostgreSQL (Multi-AZ + Read Replica) | `db.r6g.large` + 200 GB GP3 + PITR | $420 |
| Managed Vector DB (Qdrant / OpenSearch) | 2-node HA cluster (~1M chunks) | $280 |
| Redis Cluster (Cache + Rate Limiting) | 2-node `cache.t4g.medium` | $110 |
| Async Workers (OCR + DOCX/PDF Export) | Spot/ondemand 2x `c6i.xlarge` (KEDA) | $180 |
| Object Storage (S3 + CRR) | 500 GB documents/exports + requests | $35 |
| API Gateway, WAF & CloudFront | 10M requests + WAF rule packs | $75 |
| Secrets Manager & KMS | Vault + rotation + API calls | $25 |
| Observability (Grafana Cloud / Loki / Tempo) | Metrics, logs (50 GB), traces | $190 |
| LLM & Embedding APIs | `gpt-4o-mini` / `gemini-2.5-flash` (~40M tokens) | $120 |
| **Total Estimated Monthly Cost** | | **~$1,755 / mo** |

---

## Part B — Implemented MVP & Gap Table

### B.1 MVP Architecture (What Runs Today)

The implemented repository runs cleanly with a single `docker compose up` (plus offline unit/contract tests requiring zero paid API keys):

- **Clean Architecture:** Strict inward dependencies (`src/infrastructure/` -> `src/application/` -> `src/domain/`). Zero FastAPI, SQLAlchemy, or vendor SDK imports inside `src/domain/` or `src/application/`.
- **Single Relational + Vector Store:** PostgreSQL 16 (`pgvector` HNSW cosine + native `tsvector` GIN) managed by 4 Alembic migrations:
  - `0001_documents_and_chunks` (corpus metadata + hybrid vector/keyword chunks)
  - `0002_agent_runs_and_approvals` (D3 run state, artifacts, step traces, approval audit trail)
  - `0003_auth_and_sessions` (`users`, `sessions`, `session_messages`)
  - `0004_llm_usage_logs` (per-call tokens, latency, estimated USD cost)
- **T6 Document In / Out:** `TesseractOCRProcessor` (`pypdfium2` + word-weighted per-page confidence + `needs_review` flagging) and `DocxCurriculumExporter` (`python-docx`) / `PdfCurriculumExporter` (`reportlab`) strictly gated by `ToolRegistry` and `ApprovalGateUseCase`.
- **D3 Multi-Agent Pipeline:** `StandardsMapperAgent` -> `CurriculumDesignerAgent` -> `ItemGeneratorAgent` (+ deterministic `validate_assessment_items` pass with single repair retry) -> Pause at Lead Instructor Approval Gate (`approve` / `reject` / `edit_and_approve`).
- **API, Auth, Streaming & UI:** FastAPI with Bearer HS256 auth (`scrypt` passwords), server-enforced RBAC (`viewer` vs `lead_instructor`), `X-Correlation-ID` propagation middleware, SSE streaming (`POST /api/v1/ask/stream`, `POST /api/v1/workflows/d3/stream`) with disconnect detection and `POST /api/v1/runs/{run_id}/cancel`, and a zero-build single-page HTML/JS UI at `GET /`.

### B.2 Production Gap Table

| Target Component | Implemented? | Why Deferred | Interim Mitigation | Effort & Monthly Cost to Close |
| --- | --- | --- | --- | --- |
| **API Gateway & Distributed Rate Limiting** | No | Adds Envoy/Kong + Redis infra overhead beyond single-node MVP evaluation. | Request validation via Pydantic, `max_items`/`top_k` bounds, auth checks on every non-probe route. | 3–5 days; +$185/mo (Gateway + Redis) |
| **External IdP / OIDC (RS256)** | Partial (HS256 + `scrypt` built-in) | External Keycloak/Auth0 complicates offline `docker compose up` grading. | Stdlib `scrypt` password hashing, HMAC-SHA256 Bearer tokens, env-configured secrets, server-enforced RBAC (`401`/`403`). | 1–2 weeks; $0–$150/mo |
| **Managed Secrets Vault** | No | Local `.env` / GitHub Actions secrets suffice for single-developer MVP. | `.env` gitignored, `.env.example` placeholders only, CI `gitleaks` secret scanning, no hardcoded demo passwords. | 2–3 days; +$25/mo |
| **Async Broker & OCR/Export Workers** | No (runs in-process async) | RabbitMQ/SQS + worker deployments add ops complexity for ~32-doc corpus. | Idempotent ingestion by content hash, `asyncio.wait_for` timeouts, server-side `asyncio.Task` cancellation on disconnect/cancel. | 1–2 weeks; +$180/mo |
| **Horizontal Autoscaling (K8s HPA/KEDA)** | No (Docker Compose single node) | Single container easily serves evaluator load and unit/integration testing. | Stateless API design with dependency injection; clean migration path to K8s pods. | 1–2 weeks; +$320/mo |
| **Redis Semantic & Query Caching** | No | Current corpus (~32 docs / ~200+ pages) queries fast directly against PostgreSQL. | Hybrid RRF index tuning (HNSW + GIN) keeps retrieval sub-10ms locally. | 3–5 days; +$110/mo |
| **Dedicated Managed Vector DB** | Partial (`pgvector` in Postgres 16) | Dual-write sync risk and extra stateful container outweigh benefits under 1M chunks ([ADR-003](adr/003-vector-store-choice.md)). | Single ACID store (`pgvector` + `tsvector`) behind `VectorStore` / `HybridSearchPort` port. | 1 week; +$280/mo |
| **Full OTel + Grafana / Loki / Tempo Stack** | Partial (`X-Correlation-ID` + `llm_usage_logs`) | Heavy observability stack unnecessary for local evaluation. | `CorrelationIdMiddleware`, `TracedLLMProvider`/`TracedEmbeddingProvider`, persisted `llm_usage_logs` table, `GET /api/v1/traces/{correlation_id}` & UI inspector. | 1 week; +$190/mo |
| **Multi-Stage CI/CD & Canary Rollouts** | Partial (GitHub Actions CI) | No cloud production cluster provisioned for this assessment repository. | Automated CI running `ruff`, `mypy`, `pytest`, `pip-audit`, and `gitleaks` on every PR. | 1 week; +$50–$100/mo |
| **Automated DR / Multi-AZ Backups** | No | Local Postgres volume (`pgdata/`) is ephemeral/dev-only. | Reproducible corpus ingestion CLI (`python -m src.infrastructure.cli.ingest`) + Alembic migrations `0001`–`0004`. | 3–5 days; +$150/mo (replica + WAL) |
| **Full SQLAlchemy Wiring for Runtime Stores** | Partial (ORM + Alembic ready; API defaults to in-memory) | In-memory stores keep tests fast and zero-config when Postgres isn't running. | ORM models + Alembic migrations `0002`–`0004` match domain schemas 1:1; factory kwargs on `create_app()` accept DB-backed adapters cleanly. | 2–3 days; $0/mo |

### B.3 Candid Engineering Analysis & Expedient Choices

1. **Typed Sequential Pipeline vs. Open-Ended Supervisor Loop ([ADR-004](adr/004-orchestration-and-approval-gate.md)):**
   - *Choice:* Deterministic 3-agent pipeline with a bounded single retry in `ItemGeneratorAgent`.
   - *Rejected alternative:* Autonomous ReAct/supervisor loop.
   - *Why:* Unpredictable turn counts blow up latency, cost, and debugging complexity. Strict dataclass handoffs (`CurriculumRequest` -> `CompetencyGapReport` -> `ModuleOutline` -> `AssessmentDraft`) give compile-time guarantees via `mypy --strict`.
2. **PostgreSQL 16 (`pgvector` + `tsvector`) vs. Dedicated Vector Cluster ([ADR-003](adr/003-vector-store-choice.md)):**
   - *Choice:* Single ACID store with HNSW cosine + GIN lexical RRF.
   - *Rejected alternative:* Qdrant / Chroma / Pinecone.
   - *Why:* Zero dual-write drift during idempotent re-ingestion, one container in `docker-compose.yml`, and plenty of headroom (~1M chunks) before needing a dedicated cluster.
3. **ReportLab vs. WeasyPrint for T6 PDF Exports:**
   - *Choice:* Pure-Python `reportlab`.
   - *Rejected alternative:* `weasyprint`.
   - *Why:* `weasyprint` requires native GTK/Pango/Cairo shared libraries that frequently break on Windows developer machines and slim Linux CI images. `reportlab` installs cleanly everywhere and produces deterministic, styled multi-table PDFs.
4. **Stdlib `scrypt` + HMAC-SHA256 Tokens vs. `passlib`/`python-jose`/`PyJWT`:**
   - *Choice:* Zero-dependency stdlib crypto (`hashlib.scrypt`, `hmac.compare_digest`, HS256 JWT format).
   - *Why:* Avoids unmaintained transitive dependencies (e.g., `passlib` / `python-jose` CVEs flagged by `pip-audit`) while keeping auth completely auditable.
5. **In-Memory Default Stores in `create_app()`:**
   - *Expedient choice made under time pressure:* While all PostgreSQL ORM models and Alembic migrations (`0001`–`0004`) are implemented, `create_app()` currently wires `InMemoryWorkflowStore`, `InMemoryAuthStore`, `InMemorySessionStore`, and `InMemoryLLMUsageStore` by default so the API and web UI run immediately even without a live Postgres instance. Closing this gap requires ~2–3 days to add thin SQLAlchemy repository adapters matching the existing `Protocol` ports.
6. **Zero-Build Vanilla HTML/JS UI vs. React/Next.js:**
   - *Choice:* Single `index.html` served directly by FastAPI at `GET /`.
   - *Why:* Eliminates Node/npm toolchains, bundler config, and CORS deployment complexity while still demonstrating every required flow (login/role switch, ingest, SSE Q&A with citations, SSE D3 workflow + cancel, approval gate + DOCX/PDF download, trace/cost inspector).
7. **Synchronous Token Approximation in `TracedLLMProvider`:**
   - *Expedient choice:* When the underlying `LLMProvider` port returns only `str` (without raw vendor usage metadata), `TracedLLMProvider` approximates tokens (~4 chars/token) to keep `src/domain/ports.py` clean and backward-compatible. In production, the port should return a `CompletionResult(text, prompt_tokens, completion_tokens)` object populated directly from provider API responses.
8. **CI `pip-audit` Exception for `CVE-2026-137940`:**
   - `pillow 13.0.0` had no indexed fix version in `pip-audit` at commit time. The CVE is confined to `ImageMath` `DIV_I`/`MOD_I` on mode `I` TIFFs, which `edu-copilot` never uses. Documented in `.github/workflows/ci.yml` to remove `--ignore-vuln` once `pillow>=13.1.0` is published and indexed.
