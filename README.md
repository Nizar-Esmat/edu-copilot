# edu-copilot — Agentic RAG Platform (`D3` + `T6`)

> **Demo Videos (Unlisted Links):**
> - Technical Walkthrough Video: `https://youtu.be/REPLACE-WITH-TECHNICAL-DEMO-LINK`
> - Executive / 5-Minute Product Demo Video: `https://youtu.be/REPLACE-WITH-EXECUTIVE-DEMO-LINK`

**`edu-copilot`** is a Clean Architecture **Domain Copilot** built for **D3 — Education Curriculum & Assessment Design** with **T6 — Document In / Out**:

- **Workflow (`D3`):** `Target role -> competency gaps -> module outline -> assessment items + answer key`
- **Multi-Agent Pipeline:** `StandardsMapperAgent` -> `CurriculumDesignerAgent` -> `ItemGeneratorAgent` (+ automated validation pass & single repair retry) -> **Lead Instructor Human Approval Gate** (`approve` / `reject` / `edit_and_approve`)
- **Document In (`T6`):** Scanned PDF OCR (`pypdfium2` + `pytesseract`) with per-page word-weighted confidence scoring and `needs_review` flagging
- **Document Out (`T6`):** Professionally formatted, approval-gated **DOCX** (`python-docx`) and **PDF** (`reportlab`) exports with tables, separated confidential answer key, and traceable chunk citations
- **Security & Observability:** Server-enforced RBAC (`viewer` vs `lead_instructor`), persistent sessions, `X-Correlation-ID` propagation, per-call token/cost ledger, SSE streaming with server-side cancellation, and a zero-build web UI at `GET /`

---

## Documentation Map

- [System Design Document (Part A Target & Part B Gap Table)](docs/SYSTEM-DESIGN.md)
- [Architecture Diagrams (C4, Sequence, Trust-Boundary DFD, ER, Layers)](docs/ARCHITECTURE.md)
- [Security Controls (OWASP Web Top 10 & LLM Top 10)](docs/SECURITY.md)
- [Business Requirements & Traceability Matrix](docs/BRD.md)
- [Evaluation Harness & Baseline Results](docs/EVALUATION.md)
- [ADRs](docs/adr/): [001 Clean Architecture](docs/adr/001-clean-architecture-and-fastapi.md) | [002 Chunking & Retrieval](docs/adr/002-chunking-and-retrieval-strategy.md) | [003 Vector Store](docs/adr/003-vector-store-choice.md) | [004 Orchestration & Approval Gate](docs/adr/004-orchestration-and-approval-gate.md)

---

## Prerequisites

- **Docker** (Docker Desktop on Windows/macOS, or Docker Engine + Compose plugin on Linux)
- *(Optional for local non-Docker dev)* Python `>= 3.11` and Tesseract OCR binary (`tesseract-ocr`)

---

## Quick Start (Docker — 15 Minutes)

```bash
# 1. Copy environment template and set demo passwords / optional API key
cp .env.example .env

# 2. Start PostgreSQL 16 (pgvector) + FastAPI API
docker compose up --build

# 3. Verify health & readiness
curl http://localhost:8000/health
curl http://localhost:8000/ready

# 4. Run database migrations (in a second terminal)
docker compose exec api alembic upgrade head

# 5. Open the single-page Web UI or interactive OpenAPI docs
# Operator UI (React + Nginx): http://localhost:3000/
# Legacy Web UI (FastAPI):     http://localhost:8000/
# Swagger:                     http://localhost:8000/docs
```

### Operator UI (`http://localhost:3000`)

The Docker Compose stack builds and serves a React + TypeScript operator UI (`frontend/`) behind an Nginx reverse proxy on port `3000` (with SSE buffering disabled and `300s` proxy read timeouts for multi-agent runs):

```bash
docker compose up --build -d
# Open http://localhost:3000
```

Available workflows in the Operator UI:
- **JWT Login & RBAC (`lead_instructor` vs `viewer`):** Session-scoped Bearer token stored in `sessionStorage` and hydrated via `GET /api/v1/auth/me`. Role badges reflect server-enforced access restrictions.
- **Corpus Ingestion:** Trigger `POST /api/v1/ingest` (`path`, `force`) with summary counters (`indexed`, `skipped`, `needs_review`, `failed`) and per-document OCR confidence scores.
- **Grounded RAG Q&A:** Toggle between **Standard** (`POST /api/v1/ask`) and **Live Stream** (`POST /api/v1/ask/stream` with `AbortController` cancellation), featuring expandable chunk citations and explicit out-of-scope refusal callouts.
- **D3 Curriculum & Assessment + T6 Exports:** Run `POST /api/v1/workflows/d3`, inspect structured artifacts (`gap_report`, `module_outline`, `assessment_draft`, `validation_report`, `step_traces`), submit Lead Instructor decisions (`approve`, `reject`, `edit_and_approve`), and download **DOCX** / **PDF** packages once `export_unlocked === true`.

### Demo Accounts (RBAC — FR-8)

Demo accounts are seeded with **no hardcoded real secrets**. Set their passwords in `.env` before running:

| Email | Role | Password Env Variable | Allowed Actions |
| --- | --- | --- | --- |
| `instructor@nilevalley.edu` | `lead_instructor` | `DEMO_INSTRUCTOR_PASSWORD` | Full access: ingest, D3 workflows, approvals, DOCX/PDF export, cancel, QA, runs, sessions, traces |
| `viewer@nilevalley.edu` | `viewer` | `DEMO_VIEWER_PASSWORD` | Read/query only: `/api/v1/ask`, `/api/v1/ask/stream`, `GET /api/v1/runs/{run_id}`, `GET /api/v1/sessions*`, `GET /api/v1/traces/*` (gets `403 Forbidden` on write/export routes) |

---

## LLM & Embedding Options (Free API Keys or 100% Local)

You do **not** need a paid key to run tests, evals, or local development:

1. **Free hosted API keys (OpenAI-compatible):**
   - Get a free-tier key from **Google AI Studio (Gemini)** or **Groq / OpenRouter** and configure `LLM_PROVIDER=openai`, `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` in `.env`.
2. **100% Local with Ollama:**
   - Install Ollama locally, pull `llama3.2:3b` and `nomic-embed-text`, and set:
     ```env
     LLM_PROVIDER=ollama
     OLLAMA_BASE_URL=http://localhost:11434
     OLLAMA_LLM_MODEL=llama3.2:3b
     EMBEDDING_PROVIDER=ollama
     OLLAMA_EMBEDDING_MODEL=nomic-embed-text
     ```
3. **Offline CI / Zero-Key Mode:**
   - Leave `EMBEDDING_PROVIDER=hash` for deterministic offline embeddings (`HashEmbeddingProvider`) used automatically by `pytest` and `python -m eval.run_eval --mode offline`.

---

## Complete `.env.example` Reference

| Variable | Default / Example | Purpose |
| --- | --- | --- |
| `APP_ENV` | `development` | Runtime environment label |
| `APP_HOST` / `APP_PORT` | `0.0.0.0` / `8000` | FastAPI bind host and port |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `SECRET_KEY` | placeholder | General app secret placeholder |
| `AUTH_SECRET_KEY` | placeholder | HS256 signing key for Bearer access tokens |
| `AUTH_TOKEN_TTL_MINUTES` | `60` | Bearer token expiry in minutes |
| `DEMO_INSTRUCTOR_PASSWORD` | placeholder | Password used when seeding `instructor@nilevalley.edu` |
| `DEMO_VIEWER_PASSWORD` | placeholder | Password used when seeding `viewer@nilevalley.edu` |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `edu_copilot` / `admin` / `edu_copilot` | PostgreSQL container credentials |
| `POSTGRES_HOST` / `POSTGRES_PORT` | `localhost` / `5432` | PostgreSQL host and port |
| `DATABASE_URL` | `postgresql+psycopg://...` | SQLAlchemy + Alembic database DSN |
| `EMBEDDING_DIMENSION` | `384` | `pgvector` column dimensionality |
| `LLM_PROVIDER` / `LLM_FALLBACK_PROVIDER` | `openai` / `ollama` | Primary and fallback LLM provider chain |
| `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` | OpenAI-compatible | Primary LLM endpoint, key, and model |
| `LLM_TIMEOUT_SECONDS` | `30` | Per-call LLM timeout |
| `OPENAI_API_KEY` / `GEMINI_API_KEY` | placeholders | Optional vendor API keys |
| `EMBEDDING_PROVIDER` / `EMBEDDING_FALLBACK_PROVIDER` | `hash` / `ollama` | Embedding provider (`hash` = deterministic offline) |
| `EMBEDDING_BASE_URL` / `EMBEDDING_API_KEY` / `EMBEDDING_MODEL` | OpenAI-compatible | Hosted embedding settings |
| `OLLAMA_BASE_URL` / `OLLAMA_LLM_MODEL` / `OLLAMA_EMBEDDING_MODEL` | `http://localhost:11434` / `llama3.2:3b` / `nomic-embed-text` | Local Ollama configuration |
| `OCR_CONFIDENCE_THRESHOLD` | `0.75` | Minimum OCR confidence before flagging `needs_review` |
| `RAG_MIN_EVIDENCE_SCORE` | `0.015` | Minimum retrieval score before explicit refusal |
| `EXPORT_DIR` | `./exports` | Output directory for generated exports |

---

## 5-Minute Demo Path

Walk through every core capability (`D3` + `T6` + `FR-1..FR-9`) directly in the Web UI at `http://localhost:8000/`:

1. **Login & RBAC (`FR-8`):** Sign in as `viewer@nilevalley.edu` (using your `DEMO_VIEWER_PASSWORD`). Attempt **Run Ingest** -> observe **HTTP 403 Forbidden** enforced server-side. Switch to `instructor@nilevalley.edu`.
2. **Corpus Ingestion & T6 OCR (`FR-1`, `T6`):** In section **2. Document Upload / Ingest**, keep `data/corpus` and click **Run Ingest**. Observe indexed/skipped counts and `needs_review` flagging for low-confidence scanned PDFs.
3. **Grounded Q&A with Citations (`FR-2`, `FR-6`):** In section **3**, ask *"What are the Clean Architecture dependency rules?"* with course `SE-301` and click **Ask (SSE Stream)**. Watch live streamed tokens and click a citation card to inspect its `chunk_id`, source path, and page snippet.
4. **Live D3 Multi-Agent Workflow (`FR-4`, `FR-5`, `FR-6`):** In section **4**, click **Start D3 Stream** (`Backend Engineer`, `SE-301`, `intermediate`). Watch live SSE events (`agent_started`, `tool_called`, `chunk_retrieved`, `approval_required`, `done`). Notice the workflow **pauses at `awaiting_approval`** and populates the Approval ID automatically. *(Optional: test the **Cancel Run** button on a second run.)*
5. **Lead Instructor Approval Gate & T6 Export (`D3`, `T6`):**
   - Before approving, click **Download DOCX** -> observe **HTTP 403** (unapproved export blocked structurally by `ToolRegistry`).
   - Click **Approve** (or **Edit & Approve** with edited JSON, or **Reject** with a required reason).
   - Click **Download DOCX** and **Download PDF** -> inspect the formatted title header, competency gap table, module outline table, student assessment, page-separated confidential Instructor Answer Key, and References & Chunk Citations table.
6. **Trace & Cost Inspector (`FR-9`):** In section **6**, click **Inspect Run** or **Inspect Correlation Trace** to view the propagated `X-Correlation-ID`, step traces, total prompt/completion tokens, latency (ms), and estimated USD cost.

---

## Running Tests & Evaluation Harness

```bash
# Lint, strict type check, and unit/integration tests
ruff check .
mypy src
pytest

# Offline RAG evaluation harness (no API key required)
python -m eval.run_eval --mode offline

# Live RAG evaluation harness (requires running Postgres + ingested corpus + LLM key)
python -m eval.run_eval --mode live
```

See [docs/EVALUATION.md](docs/EVALUATION.md) for baseline metrics and adversarial failure analysis.

---

## Troubleshooting

- **`/ready` returns `503`:** PostgreSQL is still starting or `DATABASE_URL` is wrong. Run `docker compose logs db` and verify `alembic upgrade head` has succeeded.
- **`401 Unauthorized` on API calls:** Click **Sign In** in the UI or include `Authorization: Bearer <token>` from `POST /api/v1/auth/login`.
- **`403 Forbidden` on ingest/workflow/export:** You are either signed in as `viewer` (switch to `lead_instructor`) or calling `/export` on a `pending`/`rejected` approval request.
- **OCR tests skipped locally:** Install the `tesseract-ocr` binary on your host OS (it is already pre-installed in the Docker image).
- **PowerShell activation error on Windows:** Run `(Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned) ; (& .\.venv\Scripts\Activate.ps1)`.
