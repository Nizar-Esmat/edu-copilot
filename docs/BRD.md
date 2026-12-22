# Business Requirements Document (BRD) — Domain Copilot (`edu-copilot`)

- **Document Version:** `v1.0`
- **Status:** Draft (PR #2 — `2-corpus-brd` / Issue #2)
- **Institution Benchmark:** Nile Valley Technical Academy (100% synthetic dataset)
- **Assigned Variant:** **D3** (Education Curriculum & Assessment Design) + **T6** (Document In / Out)
- **Architecture Reference:** [ADR-001: Clean Architecture and FastAPI](adr/001-clean-architecture-and-fastapi.md)

---

## 1. Context & Variant Derivation

### 1.1 Assigned Variant Derivation Rule

Variant assignment is derived deterministically from the maintainer's National ID:

| Dimension | Derivation Formula | Result | Assigned Variant |
| --- | --- | --- | --- |
| **Domain Pack** | `(last two digits) mod 7` | `3` | **D3 — Education Curriculum & Assessment Design** |
| **Mandatory Twist** | `(sum of all digits) mod 8` | `6` | **T6 — Document In / Out (OCR + DOCX/PDF Export)** |

*(For privacy, raw National ID digits are never stored in this repository.)*

- **D3 Workflow:** `Target role -> competency gaps -> module outline -> assessment items + answer key`
- **D3 Required Agents (+ Orchestrator):** `Standards Mapper`, `Curriculum Designer`, `Item Generator` (with automated item validation pass)
- **T6 Document In:** OCR of scanned/image-only PDFs with per-page confidence scores and low-confidence flagging.
- **T6 Document Out:** Professionally formatted DOCX and PDF exports containing structured tables, separated answer keys, and traceable chunk citations.

### 1.2 Business Problem

Technical instructors and curriculum designers at institutions like **Nile Valley Technical Academy** routinely assemble role-aligned syllabi, competency matrices, and assessment banks from dozens of versioned standards, course syllabi, rubrics, and legacy scanned PDF archives. Today this process suffers from:

1. **Fragmented, multi-format sources:** Standards exist across Markdown/text files and scanned image-only PDFs with no unified search or provenance.
2. **Slow, error-prone curriculum alignment:** Manually mapping a target role description against competency frameworks to find coverage gaps and author aligned modules takes days per cohort.
3. **Inconsistent assessment quality:** Draft MCQs and answer keys frequently drift from Bloom's taxonomy levels, include giveaway distractors, or lack verifiable citations to source standards.
4. **Governance & export friction:** Unreviewed AI outputs risk introducing plausible-but-wrong technical questions if exported directly without mandatory Lead Instructor approval.

**Domain Copilot (`edu-copilot`)** solves this by combining citation-grounded hybrid RAG, a 3-agent D3 orchestration pipeline with automated item validation, T6 OCR/DOCX/PDF tooling, and a mandatory human-in-the-loop approval gate.

---

## 2. Personas & Roles

| Role | Access Level | Primary Responsibilities | Allowed Actions |
| --- | --- | --- | --- |
| **Lead Instructor** | Approver / Editor | Academic quality owner and final release gate for exports | All Curriculum Designer actions + inspect flagged OCR pages, edit drafts, and submit `approve` / `reject` / `edit-and-approve` decisions to unlock exports. |
| **Curriculum Designer** | Author / Runner | Prepares course packs, runs RAG queries, and triggers agent workflows | Upload/ingest documents, run hybrid RAG queries, launch D3 agent runs, view validation reports, and submit drafts for approval. **Cannot** bypass approval or finalize exports. |
| **Viewer / Trainee** | Read-Only | Reviews approved curricula, outcomes, and published artifacts | View approved documents, read-only metadata, and published summaries. **Cannot** ingest documents, run write/agent pipelines, approve drafts, or trigger exports. |

---

## 3. Measurable Objectives

| Objective ID | Target Metric | Baseline / Target |
| --- | --- | --- |
| **OBJ-01** | Citation Groundedness | `>= 95%` of factual claims and answer keys cite valid retrieved `chunk_id` + version anchors. |
| **OBJ-02** | Retrieval Quality (Golden Set) | `Recall@5 >= 0.85` and `MRR >= 0.70` on the curated D3 evaluation benchmark. |
| **OBJ-03** | Low-Evidence Safety | `100%` of out-of-corpus / low-evidence prompts return explicit refusal instead of hallucinated facts. |
| **OBJ-04** | OCR Confidence Visibility (T6) | `100%` of scanned PDF pages receive a per-page confidence score; pages `< 0.80` are flagged. |
| **OBJ-05** | Approval Gate Integrity | `0` DOCX/PDF exports executed without a persisted Lead Instructor approval record. |
| **OBJ-06** | Observability Coverage | `100%` of API requests and agent runs emit a correlation ID, step latency, and token/cost telemetry. |

---

## 4. Business Requirements (`BR-01` – `BR-16`)

| ID | Category | Requirement Description | Concrete Acceptance Criteria |
| --- | --- | --- | --- |
| **BR-01** | Ingestion (`FR-1`) | Support multi-format document ingestion (Markdown, plain text, native PDF, and scanned PDF) with metadata capture (`code`, `version`, `track`, checksum). | Uploading/ingesting a valid file persists a `Document` record with SHA-256 checksum, UTC timestamp, and status lifecycle (`pending -> processing -> ready / failed`); duplicate checksums are handled idempotently. |
| **BR-02** | T6 OCR Ingest (`FR-1` / `T6`) | Extract text from image-only scanned PDFs via the `OCRProcessor` port, computing a per-page confidence score and flagging low-confidence pages. | All 4 synthetic fixture PDFs in `data/corpus/scanned_pdfs/` yield per-page text + numeric confidence (`0.0–1.0`); any page below the configured threshold (default `0.80`) is flagged `low_confidence=True` and surfaced to reviewers. |
| **BR-03** | Chunking (`FR-2`) | Perform structure-aware chunking that preserves Markdown heading hierarchy (`#`, `##`, `###`), course codes, versions, and page numbers. | Every `Chunk` links to `document_id`, `index`, `page_number` (when applicable), heading path metadata, and token estimate; chunks do not silently drop content or lose version provenance. |
| **BR-04** | Hybrid RAG & Citations (`FR-2`) | Provide hybrid retrieval (dense `pgvector` similarity + lexical keyword matching) with strict inline citations and chunk anchors. | Responses return grounded `Citation` objects (`document_id`, `chunk_id`, `page_number`, `excerpt`, `score`); every cited `chunk_id` exists in the vector store for that query. |
| **BR-05** | Refusal on Low Evidence (`FR-2`) | Refuse to fabricate answers when retrieved evidence falls below the minimum similarity/evidence threshold. | Queries with no supporting chunks or scores below threshold return an explicit refusal status/message explaining insufficient evidence, with zero invented citations. |
| **BR-06** | Golden-Set Evaluation (`FR-3`) | Provide an automated evaluation script/suite measuring retrieval and grounding metrics against a curated golden Q&A dataset. | Running the evaluation script reports `Recall@K`, `MRR`, citation validity rate, and refusal accuracy on out-of-scope questions, saving a reproducible JSON/Markdown summary. |
| **BR-07** | D3 Orchestrator & Standards Mapper (`FR-4`) | Implement the `Standards Mapper` agent to decompose a target role brief into required competencies and classify coverage (`Covered`, `Partial`, `Missing Gap`). | Given a target role (e.g., *Backend Software Engineer*), the agent outputs structured competency gap entries referencing academy codes (`SE-C1`, `CD-C2`, etc.) and cited chunks. |
| **BR-08** | D3 Curriculum Designer (`FR-4`) | Implement the `Curriculum Designer` agent to turn prioritized competency gaps into a sequenced module outline with prerequisites, duration, and Bloom's levels. | Output modules contain code, title, hours, prerequisites, observable Bloom's taxonomy verbs, and linked gap/competency IDs grounded in retrieved syllabi. |
| **BR-09** | D3 Item Generator (`FR-5`) | Implement the `Item Generator` agent to produce MCQs (stem, 4 options, single best answer key, rationale) and practical assessment prompts aligned to each module. | Each generated item specifies target module, competency code, Bloom's level, option list, unambiguous answer key, rationale, and source `chunk_id` citations. |
| **BR-10** | Automated Item Validation Pass (`FR-5`) | Execute a deterministic + model-assisted validation pass on every generated assessment item before presenting it for human review. | Validator checks option count, key presence, duplicate stems, missing/invalid citations, banned phrasing (`all of the above`, double negatives), and cognitive-level alignment; failing items are flagged with remediation reasons. |
| **BR-11** | Human Approval Gate (`FR-5` / `D3`) | Block all document export/write actions until a **Lead Instructor** records an explicit decision (`approve`, `reject`, or `edit-and-approve`). | Calling export on an unapproved `AgentRun` raises `ApprovalRequiredError` (`403`/`409`); submitting `reject` stores notes and halts export; `edit-and-approve` persists reviewer edits and unlocks export with an immutable audit record. |
| **BR-12** | T6 DOCX & PDF Export (`T6`) | Export approved curriculum packs to professionally formatted `.docx` and `.pdf` artifacts via the `DocumentExporter` port. | Generated DOCX and PDF files include cover metadata, competency gap tables, module outline tables, assessment items, a separated answer key section, and a traceable chunk citation appendix. Exported files remain git-ignored. |
| **BR-13** | SSE Streaming & Cancellation (`FR-6`) | Stream agent execution progress (stage transitions, token/status events, validation warnings) over Server-Sent Events (SSE) with cooperative cancellation. | Clients receive ordered SSE events from start to `awaiting_approval` / `completed` / `cancelled`; issuing a cancel request stops downstream LLM/agent steps cleanly and marks `AgentRun.status = cancelled`. |
| **BR-14** | Minimal UI & OpenAPI (`FR-7`) | Expose a documented OpenAPI specification (via FastAPI `/docs` and `/openapi.json`) and a minimal browser UI covering ingest, run, review/approval, and export trigger. | OpenAPI schema lists all routes with typed request/response models and error responses; the minimal UI supports role-appropriate views for running workflows, inspecting flagged OCR pages, and deciding approval gates. |
| **BR-15** | Server-Enforced RBAC (`FR-8`) | Enforce role-based access control (`Lead Instructor`, `Curriculum Designer`, `Viewer / Trainee`) strictly on the server for every mutating, approval, and export endpoint. | Unauthenticated requests return `401`; unauthorized role actions (e.g., Viewer triggering ingest, Designer approving an export) return `403` regardless of UI state. |
| **BR-16** | Observability & Cost Telemetry (`FR-9`) | Emit structured logs with correlation IDs and capture per-run latency, step count, token usage, and estimated LLM cost. | Every HTTP request echoes/propagates `X-Correlation-ID`; each `AgentRun` records duration, per-agent token counts (prompt/completion), and estimated cost in structured metadata without logging secrets or `.env` values. |

---

## 5. Scope, Business Rules, Assumptions & Risks

### 5.1 Out of Scope

- Full Learning Management System (LMS) features (student enrollment, live exam delivery, gradebooks, attendance).
- Real student, staff, or institutional personal data (PII) processing or external SIS/SSO integration.
- Automatic publishing of generated exams directly to learners without Lead Instructor approval.
- Multi-tenant billing, payment processing, or native mobile applications.
- Training or fine-tuning custom foundation models from scratch.

### 5.2 Non-Negotiable Business Rules

1. **No Export Without Human Approval:** No DOCX, PDF, or downstream write/export action may execute unless a Lead Instructor has explicitly recorded `approve` or `edit-and-approve`.
2. **Zero Real PII & Zero Secrets:** Only synthetic academy data may live in `data/corpus/` and tests; `.env`, API keys, `pgdata/`, and generated `*.docx` / `*.pdf` exports must never be committed.
3. **Citation-or-Refuse Policy:** Claims, mappings, and answer keys must link to verified retrieved chunks; insufficient evidence must trigger explicit refusal.
4. **Low-Confidence OCR Visibility:** Scanned pages scoring below the OCR confidence threshold (`0.80`) must never be silently treated as high-trust text; they must be flagged for human inspection.
5. **Clean Architecture Boundaries:** `src/domain/` remains pure Python (stdlib only), `src/application/` depends only on `src/domain/`, and concrete adapters live exclusively in `src/infrastructure/`.
6. **Server-Side Authorization:** RBAC checks execute on the API/application boundary, never solely in frontend UI controls.

### 5.3 Assumptions

- The synthetic corpus in `data/corpus/` (28 Markdown docs + 4 scanned image-only PDFs, 218 total pages) is representative of Nile Valley Technical Academy's standards and tracks.
- PostgreSQL with `pgvector` (`pgvector/pgvector:pg16`) is available via Docker Compose for local development and integration testing.
- External LLM and embedding providers are configurable via environment variables and replaceable with deterministic fakes during unit tests and CI.
- English is the primary language for the initial v1.0 corpus and OCR evaluation.

### 5.4 Key Risks & Mitigations

| Risk | Severity | Likelihood | Mitigation Strategy |
| --- | --- | --- | --- |
| **Plausible-but-wrong assessment items** (subtle factual errors or two defensible MCQ answers) | High | Medium | Require strict chunk citations on every answer key, run automated item validation (`BR-10`), and enforce mandatory Lead Instructor approval (`BR-11`) before export. |
| **Low-confidence OCR misreads** (corrupted course codes, option letters, or numeric thresholds on noisy scans) | High | High | Score OCR per page, flag pages `< 0.80` (`BR-02`), preserve page images/numbers for inspection, and surface warning banners during approval. |
| **Indirect prompt injection** (malicious instructions embedded inside uploaded documents or scanned PDFs) | High | Medium | Treat all retrieved/OCR text strictly as untrusted data delimited from system prompts; disallow autonomous export/tool execution without human gate (`BR-11`). |
| **Cross-version drift** (mixing `v1.0` and `v2.1` requirements in the same mapping) | Medium | Medium | Attach `code` and `version` metadata to every chunk (`BR-03`), prefer latest active version by default, and expose version tags in citations. |
| **Unbounded LLM latency or cost** during multi-agent loops | Medium | Medium | Enforce step/token budgets, support SSE cancellation (`BR-13`), and track per-run token/cost metrics (`BR-16`). |

---

## 6. Traceability Matrix

*Updated incrementally as feature PRs are merged into `main`.*

| BR ID | Requirement | Mapped FR / Twist | Status | Evidence (PR / File / Test) |
| --- | --- | --- | --- | --- |
| **BR-01** | Multi-format ingestion | FR-1 | Implemented | `src/application/ingestion.py`, `src/infrastructure/ingestion/`, `POST /api/v1/ingest`, `tests/test_ingestion.py` (PR #3) |
| **BR-02** | T6 OCR w/ per-page confidence & flagging | FR-1 / T6 | Implemented | `src/infrastructure/ocr/processor.py`, `data/corpus/scanned_pdfs/`, `tests/test_ocr.py`, `tests/integration/test_ocr_scanned_pdf.py` (PR #3) |
| **BR-03** | Structure-aware chunking | FR-2 | Implemented | `src/application/ingestion.py` (~450 tokens, 60-token overlap, table headers), `tests/unit/test_chunking_and_ingestion.py` (PR #3) |
| **BR-04** | Hybrid RAG & strict citations | FR-2 | Implemented | `src/infrastructure/persistence/hybrid_vector_store.py`, `src/application/rag_qa.py`, `tests/test_hybrid_vector_store.py`, `tests/integration/test_hybrid_search.py` (PR #4) |
| **BR-05** | Refusal on low evidence | FR-2 | Implemented | `GroundedQAService` (`RAG_MIN_EVIDENCE_SCORE=0.015`), `tests/unit/test_rag_qa.py` (PR #4) |
| **BR-06** | Golden-set evaluation | FR-3 | Implemented | `eval/golden_set.json` (28 cases), `eval/run_eval.py`, `docs/EVALUATION.md`, `tests/unit/test_eval_harness.py` (PR #5) |
| **BR-07** | D3 Standards Mapper agent | FR-4 | Implemented | `src/application/agents/standards_mapper.py`, `tests/unit/test_d3_workflow_and_gate.py` (PR #6) |
| **BR-08** | D3 Curriculum Designer agent | FR-4 | Implemented | `src/application/agents/curriculum_designer.py`, `tests/unit/test_d3_workflow_and_gate.py` (PR #6) |
| **BR-09** | D3 Item Generator agent | FR-5 | Implemented | `src/application/agents/item_generator.py`, `tests/unit/test_d3_workflow_and_gate.py` (PR #6) |
| **BR-10** | Automated item validation pass | FR-5 | Implemented | `validate_assessment_items` + single repair retry (`src/application/agents/item_generator.py`), `tests/unit/test_d3_workflow_and_gate.py` (PR #6) |
| **BR-11** | Lead Instructor approval gate | FR-5 / D3 | Implemented | `src/application/approval_gate.py`, `src/application/tool_registry.py`, migration `0002_agent_runs_and_approvals`, `POST /api/v1/approvals/{id}/decide` (PR #6) |
| **BR-12** | T6 DOCX & PDF cited exports | T6 | Implemented | `src/infrastructure/exporters/docx_exporter.py`, `pdf_exporter.py`, `src/application/export_package.py`, `POST /api/v1/approvals/{id}/export` (PR #7) |
| **BR-13** | SSE streaming & cancellation | FR-6 | Implemented | `src/infrastructure/api/routes/streaming.py` (`/ask/stream`, `/workflows/d3/stream`, `/runs/{id}/cancel`) (PR #7) |
| **BR-14** | Minimal UI & OpenAPI | FR-7 | Implemented | `src/infrastructure/api/static/index.html` (`GET /`), `/docs`, `GET /api/v1/sessions*` (PR #7) |
| **BR-15** | Server-enforced RBAC | FR-8 | Implemented | `src/application/auth.py`, `src/infrastructure/api/dependencies.py`, migration `0003_auth_and_sessions`, `src/infrastructure/persistence/seed_users.py` (PR #7) |
| **BR-16** | Correlation ID & token/cost telemetry | FR-9 | Implemented | `src/infrastructure/observability/`, migration `0004_llm_usage_logs`, `GET /api/v1/traces/{correlation_id}` (PR #7) |
