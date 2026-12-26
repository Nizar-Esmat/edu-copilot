"""FastAPI application entrypoint with liveness and readiness probes."""

import os
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from src.application.agents import (
    CurriculumDesignerAgent,
    ItemGeneratorAgent,
    StandardsMapperAgent,
)
from src.application.approval_gate import ApprovalGateUseCase
from src.application.auth import (
    AuthService,
    InMemoryAuthStore,
    InMemorySessionStore,
    SessionStore,
    resolve_auth_secret,
    resolve_token_ttl_minutes,
    seed_demo_accounts,
)
from src.application.export_package import ExportPackageUseCase
from src.application.ingestion import IngestionPipeline
from src.application.orchestrator import (
    D3WorkflowOrchestrator,
    InMemoryWorkflowStore,
    OrchestratorConfig,
    WorkflowStore,
)
from src.application.rag_qa import GroundedQAService
from src.application.tool_registry import ToolRegistry
from src.domain.models import ExportFormat, User
from src.infrastructure.api.dependencies import build_auth_dependencies
from src.infrastructure.api.routes.auth import build_auth_router
from src.infrastructure.api.routes.sessions import build_sessions_router
from src.infrastructure.api.routes.streaming import (
    RunCancellationRegistry,
    build_streaming_router,
)
from src.infrastructure.api.routes.traces import build_traces_router
from src.infrastructure.api.routes.workflows import build_workflows_router
from src.infrastructure.cli.ingest import build_default_ingestion_pipeline
from src.infrastructure.exporters import (
    DocxCurriculumExporter,
    PdfCurriculumExporter,
)
from src.infrastructure.llm import create_embedding_provider, create_llm_provider
from src.infrastructure.observability import (
    CorrelationIdMiddleware,
    InMemoryLLMUsageStore,
    LLMUsageStore,
    TracedEmbeddingProvider,
    TracedLLMProvider,
)
from src.infrastructure.persistence import HybridVectorStore, create_session_factory

ReadinessCheck = Callable[[], tuple[bool, str]]
IngestionPipelineFactory = Callable[[], IngestionPipeline]
GroundedQAServiceFactory = Callable[[], GroundedQAService]
WorkflowOrchestratorFactory = Callable[[], D3WorkflowOrchestrator]
ApprovalGateFactory = Callable[[], ApprovalGateUseCase]
ExportUseCaseFactory = Callable[[], ExportPackageUseCase]


def build_default_qa_service() -> GroundedQAService:
    """Wire the default grounded QA service using environment configuration."""
    return GroundedQAService(
        search_store=HybridVectorStore(create_session_factory()),
        embedder=create_embedding_provider(),
        llm=create_llm_provider(),
    )


def _resolve_step_timeout_seconds() -> float:
    """Resolve per-agent orchestrator timeout from env.

    If ``ORCHESTRATOR_STEP_TIMEOUT_SECONDS`` is explicitly configured, use it.
    Otherwise scale from ``LLM_TIMEOUT_SECONDS`` (min 90s) so multi-call agents
    like Item Generator (generation + validation repair) do not time out mid-step.
    """
    explicit = os.getenv("ORCHESTRATOR_STEP_TIMEOUT_SECONDS", "").strip()
    if explicit:
        try:
            return max(1.0, float(explicit))
        except ValueError:
            pass

    raw_llm = os.getenv("LLM_TIMEOUT_SECONDS", "30").strip()
    try:
        llm_timeout = max(1.0, float(raw_llm))
    except ValueError:
        llm_timeout = 30.0
    return max(90.0, llm_timeout * 2.5)


def build_default_workflow_orchestrator(
    store: WorkflowStore,
    usage_store: LLMUsageStore | None = None,
) -> D3WorkflowOrchestrator:
    """Wire the default D3 workflow orchestrator using environment configuration."""
    raw_llm = create_llm_provider()
    raw_embedder = create_embedding_provider()
    llm = (
        TracedLLMProvider(
            raw_llm,
            usage_store,
            provider_name=os.getenv("LLM_PROVIDER", "openai"),
            model_name=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        )
        if usage_store is not None
        else raw_llm
    )
    embedder = (
        TracedEmbeddingProvider(
            raw_embedder,
            usage_store,
            provider_name=os.getenv("EMBEDDING_PROVIDER", "hash"),
            model_name=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small"),
        )
        if usage_store is not None
        else raw_embedder
    )
    vector_store = HybridVectorStore(create_session_factory())
    registry = ToolRegistry(approval_lookup=store.get_approval)
    qa_fallback = GroundedQAService(
        search_store=vector_store,
        embedder=embedder,
        llm=llm,
    )
    return D3WorkflowOrchestrator(
        standards_mapper=StandardsMapperAgent(
            llm_provider=llm,
            embedding_provider=embedder,
            vector_store=vector_store,
            tool_registry=registry,
        ),
        curriculum_designer=CurriculumDesignerAgent(
            llm_provider=llm,
            embedding_provider=embedder,
            vector_store=vector_store,
            tool_registry=registry,
        ),
        item_generator=ItemGeneratorAgent(
            llm_provider=llm,
            embedding_provider=embedder,
            vector_store=vector_store,
            tool_registry=registry,
        ),
        store=store,
        qa_fallback=qa_fallback,
        config=OrchestratorConfig(step_timeout_seconds=_resolve_step_timeout_seconds()),
    )


class IngestRequest(BaseModel):
    """Request payload for triggering corpus ingestion."""

    path: str = Field(default="data/corpus", min_length=1)
    force: bool = False


class IngestDocumentResponse(BaseModel):
    """Per-document outcome returned by ``POST /api/v1/ingest``."""

    source_path: str
    status: str
    document_id: str | None = None
    chunk_count: int = 0
    ocr_avg_confidence: float | None = None
    content_hash: str | None = None
    error_message: str | None = None


class IngestResponse(BaseModel):
    """Summary and per-document statuses returned by ``POST /api/v1/ingest``."""

    indexed: int
    skipped: int
    needs_review: int
    failed: int
    results: list[IngestDocumentResponse]


class AskRequest(BaseModel):
    """Request payload for grounded corpus question answering."""

    question: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)
    course_code: str | None = None
    doc_version: str | None = None
    min_ocr_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    session_id: UUID | None = None


class CitationResponse(BaseModel):
    """Validated source citation returned by ``POST /api/v1/ask``."""

    chunk_id: str
    source_path: str
    section_title: str | None = None
    page_number: int | None = None
    quote_snippet: str
    ocr_confidence: float | None = None


class AskResponse(BaseModel):
    """Grounded answer or explicit refusal returned by ``POST /api/v1/ask``."""

    answer: str
    refused: bool
    citations: list[CitationResponse]
    retrieved_chunk_count: int
    top_score: float | None = None
    session_id: str | None = None


def _normalize_postgres_dsn(dsn: str) -> str:
    """Convert SQLAlchemy-style psycopg DSNs to libpq/psycopg DSNs."""
    for prefix in ("postgresql+psycopg://", "postgres+psycopg://"):
        if dsn.startswith(prefix):
            return "postgresql://" + dsn[len(prefix) :]
    return dsn


def check_database_ready() -> tuple[bool, str]:
    """Verify PostgreSQL connectivity using DATABASE_URL."""
    raw_dsn = os.getenv("DATABASE_URL")
    if not raw_dsn:
        return False, "not_configured"

    try:
        import psycopg
    except ImportError:
        return False, "driver_missing"

    dsn = _normalize_postgres_dsn(raw_dsn)
    try:
        with psycopg.connect(dsn, connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
    except Exception:
        return False, "unreachable"

    return True, "ok"


def build_default_export_use_case(store: WorkflowStore) -> ExportPackageUseCase:
    """Wire the default T6 DOCX/PDF export use case."""
    return ExportPackageUseCase(
        store=store,
        exporters={
            ExportFormat.DOCX: DocxCurriculumExporter(),
            ExportFormat.PDF: PdfCurriculumExporter(),
        },
        tool_registry=ToolRegistry(approval_lookup=store.get_approval),
    )


def create_app(
    *,
    db_readiness_check: ReadinessCheck = check_database_ready,
    ingestion_pipeline_factory: IngestionPipelineFactory = build_default_ingestion_pipeline,
    qa_service_factory: GroundedQAServiceFactory = build_default_qa_service,
    workflow_store: WorkflowStore | None = None,
    orchestrator_factory: WorkflowOrchestratorFactory | None = None,
    approval_gate_factory: ApprovalGateFactory | None = None,
    export_use_case_factory: ExportUseCaseFactory | None = None,
    auth_service: AuthService | None = None,
    session_store: SessionStore | None = None,
    usage_store: LLMUsageStore | None = None,
) -> FastAPI:
    """Construct and configure the FastAPI application."""
    application = FastAPI(
        title="edu-copilot API",
        version="0.1.0",
        description="AI-powered educational copilot service.",
    )
    application.add_middleware(CorrelationIdMiddleware)

    if auth_service is None:
        auth_store = InMemoryAuthStore()
        seed_demo_accounts(auth_store)
        resolved_auth_service = AuthService(
            auth_store,
            secret_key=resolve_auth_secret(),
            ttl_minutes=resolve_token_ttl_minutes(),
        )
    else:
        resolved_auth_service = auth_service

    resolved_session_store: SessionStore = session_store or InMemorySessionStore()
    resolved_usage_store: LLMUsageStore = usage_store or InMemoryLLMUsageStore()
    get_current_user, require_authenticated, require_lead_instructor = build_auth_dependencies(
        resolved_auth_service
    )

    resolved_store: WorkflowStore = workflow_store or InMemoryWorkflowStore()
    resolved_orchestrator_factory: WorkflowOrchestratorFactory = (
        orchestrator_factory
        or (lambda: build_default_workflow_orchestrator(resolved_store, resolved_usage_store))
    )
    resolved_gate_factory: ApprovalGateFactory = approval_gate_factory or (
        lambda: ApprovalGateUseCase(resolved_store)
    )
    resolved_export_factory: ExportUseCaseFactory = export_use_case_factory or (
        lambda: build_default_export_use_case(resolved_store)
    )

    application.include_router(
        build_auth_router(
            auth_service=resolved_auth_service,
            get_current_user=get_current_user,
        )
    )
    application.include_router(
        build_sessions_router(
            session_store=resolved_session_store,
            require_authenticated=require_authenticated,
        )
    )
    application.include_router(
        build_traces_router(
            usage_store=resolved_usage_store,
            require_authenticated=require_authenticated,
        )
    )
    resolved_cancellation_registry = RunCancellationRegistry()
    application.include_router(
        build_workflows_router(
            store=resolved_store,
            orchestrator_factory=resolved_orchestrator_factory,
            approval_gate_factory=resolved_gate_factory,
            require_authenticated=require_authenticated,
            require_lead_instructor=require_lead_instructor,
            session_store=resolved_session_store,
            usage_store=resolved_usage_store,
            export_use_case_factory=resolved_export_factory,
        )
    )
    application.include_router(
        build_streaming_router(
            qa_service_factory=qa_service_factory,
            orchestrator_factory=resolved_orchestrator_factory,
            store=resolved_store,
            session_store=resolved_session_store,
            cancellation_registry=resolved_cancellation_registry,
            require_authenticated=require_authenticated,
            require_lead_instructor=require_lead_instructor,
        )
    )

    ui_path = Path(__file__).parent / "static" / "index.html"

    @application.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def web_ui() -> HTMLResponse:
        """Serve the single-page functional HTML/JS UI."""
        return HTMLResponse(content=ui_path.read_text(encoding="utf-8"))

    @application.get("/health", tags=["probes"])
    async def health() -> dict[str, str]:
        """Liveness probe: confirms the API process is running."""
        return {"status": "ok"}

    @application.get("/ready", tags=["probes"])
    async def ready() -> JSONResponse:
        """Readiness probe: confirms required dependencies are reachable."""
        db_ok, db_detail = db_readiness_check()
        payload: dict[str, Any] = {
            "status": "ready" if db_ok else "not_ready",
            "checks": {"database": db_detail},
        }
        status_code = 200 if db_ok else 503
        return JSONResponse(status_code=status_code, content=payload)

    @application.post("/api/v1/ingest", response_model=IngestResponse, tags=["ingestion"])
    async def ingest_corpus(
        request: IngestRequest,
        _user: Annotated[User, Depends(require_lead_instructor)],
    ) -> IngestResponse:
        """Trigger idempotent staged ingestion for a corpus directory or file."""
        target = Path(request.path)
        if not target.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Ingestion path does not exist: {request.path}",
            )

        pipeline = ingestion_pipeline_factory()
        report = await pipeline.ingest_path(target, force=request.force)
        return IngestResponse(
            indexed=report.indexed_count,
            skipped=report.skipped_count,
            needs_review=report.needs_review_count,
            failed=report.failed_count,
            results=[
                IngestDocumentResponse(
                    source_path=item.source_path,
                    status=item.status,
                    document_id=str(item.document_id) if item.document_id is not None else None,
                    chunk_count=item.chunk_count,
                    ocr_avg_confidence=item.ocr_avg_confidence,
                    content_hash=item.content_hash,
                    error_message=item.error_message,
                )
                for item in report.results
            ],
        )

    @application.post("/api/v1/ask", response_model=AskResponse, tags=["rag"])
    async def ask_question(
        request: AskRequest,
        user: Annotated[User, Depends(require_authenticated)],
    ) -> AskResponse:
        """Answer a question strictly from retrieved corpus evidence or refuse explicitly."""
        qa_service = qa_service_factory()
        result = await qa_service.ask(
            request.question,
            top_k=request.top_k,
            course_code=request.course_code,
            doc_version=request.doc_version,
            min_ocr_confidence=request.min_ocr_confidence,
        )

        session = (
            resolved_session_store.get_session(request.session_id)
            if request.session_id is not None
            else None
        )
        if session is None:
            session = resolved_session_store.create_session(
                user.id,
                title=request.question[:80],
            )
        resolved_session_store.append_message(
            session.id,
            role="user",
            content=request.question,
            metadata={"type": "rag_question"},
        )
        resolved_session_store.append_message(
            session.id,
            role="assistant",
            content=result.answer,
            metadata={
                "type": "rag_answer",
                "refused": result.refused,
                "retrieved_chunk_count": result.retrieved_chunk_count,
                "top_score": result.top_score,
            },
        )

        return AskResponse(
            answer=result.answer,
            refused=result.refused,
            citations=[
                CitationResponse(
                    chunk_id=str(citation.chunk_id),
                    source_path=citation.source_path,
                    section_title=citation.section_title,
                    page_number=citation.page_number,
                    quote_snippet=citation.quote_snippet,
                    ocr_confidence=citation.ocr_confidence,
                )
                for citation in result.citations
            ],
            retrieved_chunk_count=result.retrieved_chunk_count,
            top_score=result.top_score,
            session_id=str(session.id),
        )

    return application


app = create_app()
