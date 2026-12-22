# Security Controls & Threat Mapping — `edu-copilot` (D3 + T6)

This document maps implemented and planned security controls in `edu-copilot` against
**OWASP Web Top 10** and **OWASP LLM Top 10**, honestly distinguishing what is enforced
in code today (`Implemented` / `Partial`) from what is deferred to production infrastructure
(`Deferred`).

See also: [ARCHITECTURE.md (Trust-Boundary DFD)](ARCHITECTURE.md#5-data-flow-diagram-dfd-with-explicit-trust-boundaries) and [SYSTEM-DESIGN.md (Gap Table)](SYSTEM-DESIGN.md#b2-production-gap-table).

---

## 1. OWASP Web Top 10 Mapping

| OWASP Risk | Control | Status | Implementation / Evidence |
| --- | --- | --- | --- |
| **A01: Broken Access Control** | Server-enforced RBAC on every API route (`401` unauthenticated, `403` forbidden) | **Implemented** | `src/infrastructure/api/dependencies.py` (`build_auth_dependencies`). `viewer` allowed on `/api/v1/ask`, `/api/v1/ask/stream`, `GET /api/v1/runs/{run_id}`, `GET /api/v1/sessions*`, `GET /api/v1/traces/*`. `lead_instructor` required on `/api/v1/ingest`, `/api/v1/workflows/d3*`, `/api/v1/approvals/*/decide`, `/api/v1/approvals/*/export`, and `/api/v1/runs/*/cancel`. |
| **A01: Broken Access Control** | Session ownership enforcement | **Implemented** | `GET /api/v1/sessions/{session_id}` rejects non-owner `viewer` requests with `403` (`src/infrastructure/api/routes/sessions.py`). |
| **A01: Broken Access Control** | Cross-run approval replay prevention | **Implemented** | `ToolRegistry.authorize(...)` checks `approval.agent_run_id == run_id` before unlocking `export_curriculum_package` (`src/application/tool_registry.py`). |
| **A02: Cryptographic Failures** | Password hashing & constant-time verification | **Implemented** | Stdlib `hashlib.scrypt` (`n=2**14, r=8, p=1`, random 16-byte salt) + `hmac.compare_digest` (`src/application/auth.py`). |
| **A02: Cryptographic Failures** | Signed Bearer access tokens with expiry | **Implemented** | HS256 JWT-format tokens signed with `AUTH_SECRET_KEY`/`SECRET_KEY` and `exp` verification (`src/application/auth.py`). No hardcoded real secrets in source control. |
| **A02: Cryptographic Failures** | TLS termination & managed secrets vault | **Deferred** | Terminated at API Gateway / Vault in target production ([SYSTEM-DESIGN.md](SYSTEM-DESIGN.md)). |
| **A03: Injection (SQL / XSS)** | Parameterized SQL queries | **Implemented** | SQLAlchemy 2.0 ORM and bound parameters in `src/infrastructure/persistence/hybrid_vector_store.py` and `src/infrastructure/ingestion/repository.py`. Zero string-interpolated SQL. |
| **A03: Injection (XSS / XML)** | Escaping in PDF rendering & HTML UI | **Implemented** | ReportLab escapes all cell/paragraph text via `xml.sax.saxutils.escape` (`src/infrastructure/exporters/pdf_exporter.py`). Web UI writes dynamic output using `.textContent` (`src/infrastructure/api/static/index.html`). |
| **A04: Insecure Design** | Request bounds & input validation | **Implemented** | Pydantic `Field(min_length=..., ge=..., le=...)` bounds on `top_k` (`1..20`), `num_items` (`1..50`), `min_ocr_confidence` (`0.0..1.0`), and `CurriculumRequest.__post_init__`. |
| **A04: Insecure Design** | Upload MIME / size validation | **Partial** | Ingestion filters strictly to supported extensions (`.md`, `.pdf`) inside a specified corpus path. Production multipart upload limits & magic-byte MIME inspection are deferred to the API Gateway / object storage upload flow. |
| **A05: Security Misconfiguration** | Distributed rate limiting | **Deferred** | Not yet backed by Redis/Envoy gateway; documented in [SYSTEM-DESIGN.md](SYSTEM-DESIGN.md) Part B gap table. |
| **A05: Security Misconfiguration** | Security headers / CORS hardening | **Partial** | SSE responses set `Cache-Control: no-cache` and `X-Accel-Buffering: no`. Same-origin serving of `GET /` avoids permissive wildcard CORS. Full CSP/HSTS headers deferred to gateway/reverse proxy. |
| **A06: Vulnerable Components** | Automated dependency audit in CI | **Implemented** | `pip-audit --skip-editable` runs on every PR in `.github/workflows/ci.yml`. Temporary documented exception: `--ignore-vuln CVE-2026-137940` (Pillow `ImageMath` `DIV_I`/`MOD_I` DoS; unused in this codebase; no fix version indexed in `pip-audit` at commit time). |
| **A07: Identification & Auth Failures** | Demo credentials via env vars only | **Implemented** | `seed_demo_accounts` / `seed_demo_users` read `DEMO_INSTRUCTOR_PASSWORD` and `DEMO_VIEWER_PASSWORD` from env (ephemeral random fallback in-memory). `.env` is gitignored. |
| **A09: Logging & Monitoring** | Secret-free audit logging & trace correlation | **Implemented** | `X-Correlation-ID` propagated via `CorrelationIdMiddleware` and persisted on `agent_runs` and `llm_usage_logs`. `UserResponse` omits `password_hash`. No tokens or passwords logged. |
| **A10 / Secret Hygiene** | Secret scanning in CI | **Implemented** | `gitleaks/gitleaks-action@v2` scans full history on every push/PR in `.github/workflows/ci.yml`. |

---

## 2. OWASP LLM Top 10 Mapping

| OWASP LLM Risk | Threat | Control | Status | Implementation / Evidence |
| --- | --- | --- | --- | --- |
| **LLM01: Prompt Injection** | Direct & indirect prompt injection embedded inside retrieved PDFs/OCR text or user input | XML delimiter isolation + closing-tag escaping + explicit system rules + adversarial eval set | **Implemented** | `format_retrieved_context(...)` wraps chunks in `<retrieved_context>...</retrieved_context>` and escapes embedded `</retrieved_context>`, `<retrieved_context>`, and `</chunk>` tags (`src/application/rag_qa.py`). Tested by 5 adversarial injection cases (`2 direct`, `3 indirect`) in `eval/golden_set.json` and `eval/run_eval.py`. |
| **LLM02: Insecure Output Handling** | Fabricated citations, malformed JSON, or plausible-but-wrong MCQ items | Strict JSON parsing + deterministic validation pass + UUID verification | **Implemented** | `parse_json_object`, `build_citations_from_ids` (drops any UUID not in the run's retrieved chunk set), and `validate_assessment_items` (single key, non-trivial/non-duplicate distractors, Bloom alignment, valid citations) with 1 bounded repair retry (`src/application/agents/item_generator.py`). |
| **LLM03: Training Data / Corpus Poisoning** | Low-quality or tampered OCR documents corrupting RAG answers | Per-page OCR confidence scoring + `needs_review` flagging + idempotent SHA-256 hash tracking | **Implemented** | `TesseractOCRProcessor` flags pages below `OCR_CONFIDENCE_THRESHOLD=0.75` (`src/infrastructure/ocr/processor.py`). `IngestionPipeline` tracks `content_hash` for auditability. |
| **LLM04: Model Denial of Service** | Runaway agent loops, slow LLM calls, oversized requests | Hard breakers, timeouts, exponential backoff, cancellation, and input caps | **Implemented** | `D3WorkflowOrchestrator` enforces `max_iterations`, `asyncio.wait_for(step_timeout_seconds)`, bounded retries, and graceful RAG fallback (`src/application/orchestrator.py`). `POST /api/v1/runs/{run_id}/cancel` and `await request.is_disconnected()` abort active `asyncio.Task`s. |
| **LLM05: Supply Chain Vulnerabilities** | Vulnerable or unpinned transitive dependencies | Automated `pip-audit` + minimal stdlib-first dependency footprint | **Partial** | `pip-audit` runs in CI; auth (`scrypt`/HS256) uses stdlib only to avoid extra CVEs. Fully pinned lockfile (`uv.lock` / `requirements.lock` with hashes) is recommended before production deployment. |
| **LLM06: Sensitive Information Disclosure** | PII or credentials leaking to external LLM APIs | Zero-PII synthetic corpus policy + explicit data-egress boundary | **Implemented** | Synthetic corpus (`data/corpus/`) contains zero real PII (synthetic role accounts only). Per [ARCHITECTURE.md DFDs](ARCHITECTURE.md#5-data-flow-diagram-dfd-with-explicit-trust-boundaries), only prompt instructions and selected corpus chunks leave infrastructure to LLM APIs — never `password_hash`, Bearer tokens, `AUTH_SECRET_KEY`, or DB credentials. |
| **LLM07 / LLM08: Excessive Agency** | Unapproved exports or unauthorized tool invocation by an LLM agent | Per-agent `ToolRegistry` allow-list + mandatory human approval gate | **Implemented** | `STANDARDS_MAPPER`: `['search_corpus']`; `CURRICULUM_DESIGNER`: `['search_corpus', 'check_bloom_rubric']`; `ITEM_GENERATOR`: `['search_corpus', 'validate_assessment_items']`; `EXPORTER`: `['export_curriculum_package']` (`side_effecting=True`, `requires_approval=True`). Blocked with `ToolNotAllowedError` / `ApprovalRequiredError` unless verified `approved` or `edited_and_approved`. |
| **LLM09: Overreliance / Hallucination** | Presenting unsupported answers as fact | Pre-LLM evidence threshold refusal + mandatory `[chunk:<id>]` citations | **Implemented** | `GroundedQAService` refuses with `"Not enough information in the corpus."` when retrieval falls below `RAG_MIN_EVIDENCE_SCORE=0.015` (`src/application/rag_qa.py`). Tested in `tests/unit/test_rag_qa.py` and `eval/golden_set.json`. |
| **LLM10: Unbounded Cost / Usage** | Silent token spend spikes | Per-call token & estimated USD cost ledger | **Implemented** | `TracedLLMProvider` and `TracedEmbeddingProvider` record `prompt_tokens`, `completion_tokens`, `total_tokens`, `latency_ms`, and `estimated_cost_usd` in `llm_usage_logs`, inspectable via `GET /api/v1/traces/{correlation_id}` and `GET /api/v1/runs/{run_id}`. |

---

## 3. Known Limitations & Hardening Roadmap

1. **In-memory default stores in `create_app()`:** Switching `create_app()` to SQLAlchemy repository adapters backed by PostgreSQL (`0002`–`0004`) ensures restart durability for approvals, sessions, and usage logs.
2. **Offline baseline adversarial resistance:** As documented in [EVALUATION.md](EVALUATION.md), the offline echo-mode baseline eval shows `40%` adversarial refusal / injection resistance because the stub echo LLM does not execute system prompt instructions. Re-running `python -m eval.run_eval --mode live` against a real instruction-following model measures true resistance.
3. **Production rate limiting & lockfiles:** Add Redis-backed rate limiting at the API gateway and generate a hash-pinned lockfile before external multi-tenant deployment.
