# Architecture Diagrams — `edu-copilot` (D3 + T6)

All diagrams in this document are stored as **Mermaid source text** so they remain
diffable, reviewable in PRs, and rendered directly by GitHub and Markdown viewers.

## Related Architecture Decision Records

- [ADR-001: Clean Architecture and FastAPI](adr/001-clean-architecture-and-fastapi.md)
- [ADR-002: Chunking and Hybrid Retrieval Strategy](adr/002-chunking-and-retrieval-strategy.md)
- [ADR-003: Vector Store Selection (PostgreSQL 16 + pgvector + tsvector)](adr/003-vector-store-choice.md)
- [ADR-004: Orchestration Pattern and Human Approval Gate](adr/004-orchestration-and-approval-gate.md)
- [System Design Document (Part A & Part B Gap Table)](SYSTEM-DESIGN.md)

---

## 1. C4 Level 1 — System Context

```mermaid
flowchart TB
    CD["Curriculum Designer<br/>(Prepares course requests and reviews drafts)"]
    LI["Lead Instructor<br/>(role: lead_instructor)<br/>Approves, rejects, or edits before export"]
    VW["Viewer<br/>(role: viewer)<br/>Asks grounded QA and inspects traces"]

    SYS["edu-copilot Platform<br/>(D3 Curriculum and Assessment Copilot + T6 Doc In/Out)"]

    EXT_LLM["External LLM Provider<br/>(OpenAI-compatible API)"]
    LOC_LLM["Local LLM / Embedding Fallback<br/>(Ollama / HashEmbeddingProvider)"]

    CD -->|"Submits curriculum requests"| SYS
    LI -->|"Ingests corpus, runs D3 workflows, approves and exports"| SYS
    VW -->|"Queries corpus QA, views runs and traces"| SYS
    SYS -->|"Completion and embedding requests (with retrieved context)"| EXT_LLM
    SYS -->|"Fallback inference and local embeddings"| LOC_LLM
```

---

## 2. C4 Level 2 — Containers

```mermaid
flowchart LR
    USER["User Browser"] --> UI["Single-Page Web UI<br/>(HTML/JS served at GET /)"]
    UI -->|"HTTPS REST + SSE + Bearer JWT"| API["FastAPI Application<br/>(Python 3.11+, Clean Architecture)"]

    API -->|"SQLAlchemy 2.0 + Alembic"| DB[("PostgreSQL 16<br/>pgvector HNSW + tsvector GIN")]
    API -->|"pypdfium2 + pytesseract"| OCR["OCR Engine<br/>(Tesseract)"]
    API -->|"python-docx / ReportLab"| EXP["File Exporter<br/>(DOCX and PDF)"]
    API -->|"httpx (async)"| LLM["LLM and Embedding Provider<br/>(Hosted or Local Ollama)"]
```

---

## 3. C4 Level 3 — Components

```mermaid
flowchart TB
    subgraph API_LAYER["FastAPI Delivery & Middleware"]
        MW["CorrelationIdMiddleware<br/>(X-Correlation-ID)"]
        RBAC["Auth & RBAC Dependencies<br/>(HS256 Bearer + scrypt)"]
        R_AUTH["Auth Router<br/>(/api/v1/auth/*)"]
        R_SESS["Sessions Router<br/>(/api/v1/sessions/*)"]
        R_WF["Workflows & Export Router<br/>(/api/v1/workflows/d3, /runs, /approvals)"]
        R_SSE["Streaming Router<br/>(/ask/stream, /workflows/d3/stream, /cancel)"]
        R_TRACE["Traces Router<br/>(/api/v1/traces/*)"]
    end

    subgraph APP_LAYER["Application Use Cases & Orchestration"]
        ORCH["D3WorkflowOrchestrator<br/>(timeout, retry, max_iterations, RAG fallback)"]
        SM["StandardsMapperAgent<br/>(tool: search_corpus)"]
        CD["CurriculumDesignerAgent<br/>(tools: search_corpus, check_bloom_rubric)"]
        IG["ItemGeneratorAgent + Validator<br/>(tools: search_corpus, validate_assessment_items)"]
        GATE["ApprovalGateUseCase<br/>(approve / reject / edit_and_approve)"]
        EXPU["ExportPackageUseCase<br/>(tool: export_curriculum_package)"]
        REG["ToolRegistry<br/>(per-agent allow-list + approval check)"]
        QA["GroundedQAService<br/>(strict evidence gate + citations)"]
        ING["IngestionPipeline<br/>(extract, clean, chunk, embed, index)"]
    end

    subgraph INFRA_ADAPTERS["Infrastructure Adapters"]
        VS["HybridVectorStore<br/>(pgvector + tsvector RRF)"]
        OCRA["TesseractOCRProcessor<br/>(per-page confidence)"]
        DOCXA["DocxCurriculumExporter"]
        PDFA["PdfCurriculumExporter"]
        TRACED["TracedLLMProvider / TracedEmbeddingProvider<br/>(token and cost ledger)"]
    end

    MW --> RBAC
    RBAC --> R_AUTH
    RBAC --> R_SESS
    RBAC --> R_WF
    RBAC --> R_SSE
    RBAC --> R_TRACE

    R_WF --> ORCH
    R_SSE --> ORCH
    R_SSE --> QA
    R_WF --> GATE
    R_WF --> EXPU

    ORCH --> SM
    ORCH --> CD
    ORCH --> IG
    ORCH --> QA

    SM --> REG
    CD --> REG
    IG --> REG
    GATE --> REG
    EXPU --> REG

    SM --> VS
    CD --> VS
    IG --> VS
    QA --> VS
    ING --> OCRA
    ING --> VS
    EXPU --> DOCXA
    EXPU --> PDFA

    SM --> TRACED
    CD --> TRACED
    IG --> TRACED
    QA --> TRACED
```

---

## 4. Sequence Diagram — End-to-End D3 Workflow, Approval Gate & T6 Export

```mermaid
sequenceDiagram
    actor LI as Lead Instructor
    participant UI as Web UI
    participant API as FastAPI + SSE
    participant ORCH as D3WorkflowOrchestrator
    participant SM as StandardsMapper
    participant CD as CurriculumDesigner
    participant IG as ItemGenerator + Validator
    participant REG as ToolRegistry
    participant GATE as ApprovalGateUseCase
    participant EXP as DOCX/PDF Exporter

    LI->>UI: Start D3 Workflow (role, course, level, num_items)
    UI->>API: POST /api/v1/workflows/d3/stream (Bearer lead_instructor)
    API->>ORCH: run(CurriculumRequest)
    API-->>UI: SSE event: agent_started (orchestrator)

    ORCH->>SM: run(request, run_id)
    SM->>REG: authorize(STANDARDS_MAPPER, search_corpus)
    SM-->>ORCH: CompetencyGapReport + citations
    API-->>UI: SSE events: tool_called, chunk_retrieved

    ORCH->>CD: run(request, gap_report)
    CD->>REG: authorize(CURRICULUM_DESIGNER, search_corpus + check_bloom_rubric)
    CD-->>ORCH: ModuleOutline + Bloom levels + citations

    ORCH->>IG: run(request, module_outline)
    IG->>REG: authorize(ITEM_GENERATOR, search_corpus + validate_assessment_items)
    IG->>IG: validate_assessment_items(draft)
    alt Validation failed on Attempt 1
        IG->>IG: Re-prompt LLM once with error codes and re-validate
    end
    IG-->>ORCH: AssessmentDraft + ValidationReport

    ORCH-->>API: WorkflowSnapshot (status=awaiting_approval, approval_id)
    API-->>UI: SSE events: approval_required, done

    LI->>UI: Review items and choose decision
    alt approve
        UI->>API: POST /api/v1/approvals/{id}/decide (approve)
        API->>GATE: status=approved, export_unlocked=true
    else reject
        UI->>API: POST /api/v1/approvals/{id}/decide (reject + reason)
        API->>GATE: status=rejected, run=cancelled, export_unlocked=false
    else edit_and_approve
        UI->>API: POST /api/v1/approvals/{id}/decide (edit_and_approve + edited_payload)
        API->>GATE: diff_summary recorded, status=edited_and_approved, export_unlocked=true
    end

    LI->>UI: Click Download DOCX / PDF
    UI->>API: POST /api/v1/approvals/{id}/export (format=docx|pdf)
    API->>REG: authorize(EXPORTER, export_curriculum_package, approval_id, run_id)
    alt Approved or edited_and_approved
        REG-->>API: Authorized
        API->>EXP: Render DOCX/PDF with tables, answer key, citations
        EXP-->>API: File path
        API-->>UI: 200 OK FileResponse (attachment)
    else Pending or Rejected
        REG-->>API: ApprovalRequiredError
        API-->>UI: 403 Forbidden
    end
```

---

## 5. Data-Flow Diagram (DFD) with Explicit Trust Boundaries

```mermaid
flowchart LR
    subgraph TB1["Trust Boundary 1: Untrusted Document Input"]
        RAW_PDF["Scanned PDFs / Markdown<br/>(May contain OCR noise or<br/>embedded prompt injection)"]
    end

    subgraph TB2["Trust Boundary 2: Internal Application & Data Store"]
        OCR["TesseractOCRProcessor<br/>(confidence check + flag)"]
        CHUNK["IngestionPipeline<br/>(clean, chunk, embed)"]
        PG[("PostgreSQL 16<br/>documents, chunks, runs,<br/>approvals, users, sessions,<br/>llm_usage_logs")]
        DELIM["XML Context Sanitizer<br/>(<retrieved_context>...</retrieved_context>)<br/>Escapes closing delimiter tags"]
        VAL["Deterministic Validators<br/>(citation UUID check + item check)"]
        GATE["Approval Gate + ToolRegistry<br/>(blocks side effects until human sign-off)"]
    end

    subgraph TB3["Trust Boundary 3: External LLM API Egress"]
        EXT["Hosted LLM / Embedding API<br/>(Only prompts, system rules, and<br/>selected corpus chunks leave infra.<br/>NO password hashes, NO JWT tokens,<br/>NO unredacted user credentials.)"]
    end

    RAW_PDF -->|"Untrusted bytes"| OCR
    OCR -->|"Extracted text + confidence"| CHUNK
    CHUNK --> PG
    PG -->|"Retrieved chunks"| DELIM
    DELIM -->|"Sandboxed data block"| EXT
    EXT -->|"JSON / cited text (untrusted output)"| VAL
    VAL -->|"Validated drafts + real chunk UUIDs"| GATE
    GATE -->|"Only after approve / edit_and_approve"| OUT["Approved DOCX / PDF Export"]
```

### Trust Boundary Summary

1. **Untrusted Uploaded PDFs / OCR Text (`TB1`):** Treated strictly as untrusted data. Low-confidence pages (`< OCR_CONFIDENCE_THRESHOLD`) are flagged `needs_review`.
2. **`<retrieved_context>` Prompt-Injection Boundary (`TB2`):** `format_retrieved_context(...)` escapes `<retrieved_context>`, `</retrieved_context>`, and `</chunk>` inside chunk content, while system prompts instruct models to ignore commands inside retrieved text. All emitted chunk UUIDs are verified against the actual retrieved chunk set.
3. **External LLM API Egress (`TB3`):** Only sanitized prompt instructions, target role/course parameters, and retrieved corpus chunks are sent to external LLM/embedding endpoints. Password hashes (`scrypt`), Bearer tokens, session secrets, and database credentials never leave the infrastructure boundary.

---

## 6. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    documents ||--o{ chunks : "contains"
    agent_runs ||--o{ approval_requests : "gated_by"
    agent_runs ||--o{ llm_usage_logs : "records"
    agent_runs ||--o{ session_messages : "linked_to"
    users ||--o{ sessions : "owns"
    sessions ||--o{ session_messages : "contains"

    documents {
        uuid id PK
        text source_path UK
        varchar content_hash
        varchar title
        varchar course_code
        varchar doc_version
        varchar format
        varchar status
        float ocr_avg_confidence
        text error_message
        timestamptz created_at
        timestamptz updated_at
    }

    chunks {
        uuid id PK
        uuid document_id FK
        int chunk_index
        text section_title
        int page_number
        float ocr_confidence
        text content
        vector embedding
        tsvector search_tsv
        jsonb metadata
    }

    agent_runs {
        uuid id PK
        text prompt
        varchar course_code
        varchar target_role
        varchar level
        varchar status
        text response
        jsonb request_payload
        jsonb gap_report
        jsonb module_outline
        jsonb assessment_draft
        jsonb validation_report
        jsonb step_traces
        jsonb citations
        text error_message
        jsonb metadata
        timestamptz created_at
        timestamptz updated_at
        timestamptz completed_at
    }

    approval_requests {
        uuid id PK
        uuid agent_run_id FK
        varchar action
        text summary
        jsonb payload
        jsonb edited_payload
        varchar status
        varchar reviewer
        text decision_note
        timestamptz created_at
        timestamptz resolved_at
    }

    users {
        uuid id PK
        varchar email UK
        varchar full_name
        varchar role
        text password_hash
        bool is_active
        timestamptz created_at
    }

    sessions {
        uuid id PK
        uuid user_id FK
        varchar title
        jsonb metadata
        timestamptz created_at
        timestamptz updated_at
    }

    session_messages {
        uuid id PK
        uuid session_id FK
        uuid run_id FK
        varchar role
        text content
        jsonb metadata
        timestamptz created_at
    }

    llm_usage_logs {
        uuid id PK
        varchar correlation_id
        uuid run_id FK
        varchar agent_role
        varchar operation
        varchar provider
        varchar model
        int prompt_tokens
        int completion_tokens
        int total_tokens
        float latency_ms
        float estimated_cost_usd
        jsonb metadata
        timestamptz created_at
    }
```

---

## 7. Clean Architecture Layer-Dependency Diagram

Allowed import direction is strictly **inward only** (see [ADR-001](adr/001-clean-architecture-and-fastapi.md)):

```mermaid
flowchart LR
    INFRA["src/infrastructure/<br/>FastAPI routes, middleware, Web UI,<br/>SQLAlchemy ORM, Alembic, pgvector,<br/>Tesseract OCR, DOCX/PDF exporters,<br/>HTTPX LLM/Embedding clients, Observability"]
    APP["src/application/<br/>D3WorkflowOrchestrator, D3 Agents,<br/>ApprovalGateUseCase, ExportPackageUseCase,<br/>ToolRegistry, GroundedQAService,<br/>IngestionPipeline, AuthService"]
    DOM["src/domain/<br/>Pure Python dataclasses (models.py),<br/>DomainError hierarchy (errors.py),<br/>Protocol ports (ports.py)"]

    INFRA -->|"depends on"| APP
    INFRA -->|"implements ports in"| DOM
    APP -->|"depends on"| DOM
```

- **`src/domain/`** has **zero** imports from `application`, `infrastructure`, FastAPI, Pydantic, SQLAlchemy, or any vendor SDK.
- **`src/application/`** depends **only** on `src/domain/` and Python stdlib (no FastAPI, SQLAlchemy, or vendor SDKs).
- **`src/infrastructure/`** wires concrete adapters together in the composition root (`create_app()` in `src/infrastructure/api/main.py`).
