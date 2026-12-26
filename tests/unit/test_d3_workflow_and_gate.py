"""Unit and contract tests for the D3 multi-agent pipeline and approval gate."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from src.application.agents import (
    CurriculumDesignerAgent,
    ItemGeneratorAgent,
    StandardsMapperAgent,
    validate_assessment_items,
)
from src.application.agents.common import parse_json_object
from src.application.approval_gate import (
    ApprovalDecisionAction,
    ApprovalGateUseCase,
)
from src.application.auth import AuthService, InMemoryAuthStore, seed_demo_accounts
from src.application.orchestrator import (
    D3WorkflowOrchestrator,
    InMemoryWorkflowStore,
    OrchestratorConfig,
)
from src.application.rag_qa import GroundedQAService
from src.application.tool_registry import ToolRegistry
from src.domain.errors import (
    ApprovalRequiredError,
    ConflictError,
    ToolNotAllowedError,
    ValidationError,
)
from src.domain.models import (
    AgentRole,
    AgentRunStatus,
    ApprovalRequest,
    ApprovalStatus,
    AssessmentDraft,
    AssessmentItem,
    BloomLevel,
    Citation,
    CompetencyGapReport,
    CurriculumRequest,
    DifficultyLevel,
    ModuleOutline,
    RetrievedChunk,
    ToolName,
)
from src.infrastructure.api.main import create_app


def _make_chunk(chunk_id: UUID | None = None, content: str | None = None) -> RetrievedChunk:
    cid = chunk_id or uuid4()
    return RetrievedChunk(
        chunk_id=cid,
        document_id=uuid4(),
        source_path="data/corpus/md/SE-301-web-api-engineering-and-clean-architecture-v2.1.md",
        section_title="Clean Architecture & API Testing",
        page_number=2,
        ocr_confidence=1.0,
        content=content
        or (
            "Learners must apply Clean Architecture dependency rules and analyze "
            "REST API error contracts with automated contract tests."
        ),
        dense_score=0.92,
        keyword_score=0.75,
        rrf_score=0.031,
        course_code="SE-301",
        doc_version="2.1",
    )


class _StubEmbedder:
    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        return [[0.1, 0.2, 0.3] for _ in texts]

    async def embed_query(self, query: str) -> list[float]:
        del query
        return [0.1, 0.2, 0.3]


class _StubVectorStore:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self._chunks = chunks

    async def hybrid_search(
        self,
        query_embedding: Sequence[float],
        *,
        query_text: str | None = None,
        top_k: int = 5,
        document_ids: Sequence[UUID] | None = None,
        course_code: str | None = None,
        doc_version: str | None = None,
        min_ocr_confidence: float | None = None,
    ) -> list[RetrievedChunk]:
        del query_embedding, query_text, document_ids, course_code, doc_version, min_ocr_confidence
        return self._chunks[:top_k]


class _SequencedLLM:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        self.calls.append(
            {"prompt": prompt, "system_prompt": system_prompt, "metadata": metadata}
        )
        del temperature, max_tokens
        if not self._responses:
            raise RuntimeError("No stubbed LLM response remaining.")
        return self._responses.pop(0)


class _SlowLLM:
    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        del prompt, system_prompt, temperature, max_tokens, metadata
        await asyncio.sleep(0.25)
        return "{}"


def _valid_mapper_json(chunk_id: UUID) -> str:
    return json.dumps(
        {
            "summary": "Identified one high-priority API architecture gap.",
            "covered_competencies": ["COMP-1"],
            "gaps": [
                {
                    "competency_id": "COMP-2",
                    "title": "Clean Architecture Boundaries",
                    "description": "Missing hands-on practice enforcing inward dependencies.",
                    "target_bloom_level": "apply",
                    "priority": "high",
                    "rationale": "Critical for maintainable FastAPI services.",
                    "chunk_ids": [str(chunk_id)],
                }
            ],
            "chunk_ids": [str(chunk_id)],
        }
    )


def _valid_designer_json(chunk_id: UUID) -> str:
    return json.dumps(
        {
            "title": "SE-301 Clean Architecture Module",
            "total_duration_hours": 4.0,
            "prerequisites": ["Python 3.11"],
            "modules": [
                {
                    "module_number": 1,
                    "title": "Ports and Adapters",
                    "duration_hours": 4.0,
                    "learning_objectives": [
                        "Apply dependency inversion using Python Protocols.",
                    ],
                    "bloom_levels": ["apply"],
                    "competency_ids": ["COMP-2"],
                    "topics": ["Domain layer", "Protocol ports"],
                    "lab_activity": "Refactor a service behind a Protocol port.",
                    "chunk_ids": [str(chunk_id)],
                }
            ],
            "chunk_ids": [str(chunk_id)],
        }
    )


def _valid_items_json(chunk_id: UUID) -> str:
    return json.dumps(
        {
            "items": [
                {
                    "item_id": "ITEM-1",
                    "stem": (
                        "Given a FastAPI route calling SQLAlchemy directly, "
                        "how do you apply Clean Architecture rules?"
                    ),
                    "options": {
                        "A": "Import SQLAlchemy inside src/domain/models.py",
                        "B": "Define a Protocol port in domain and inject the adapter",
                        "C": "Move HTTP route handlers into the domain entities",
                        "D": "Disable static type checking on repository classes",
                    },
                    "correct_answer": "B",
                    "explanation": "Inward dependencies keep domain free of infrastructure SDKs.",
                    "bloom_level": "apply",
                    "difficulty": "intermediate",
                    "competency_id": "COMP-2",
                    "module_number": 1,
                    "chunk_ids": [str(chunk_id)],
                }
            ]
        }
    )


def _duplicate_option_items_json(chunk_id: UUID) -> str:
    return json.dumps(
        {
            "items": [
                {
                    "item_id": "ITEM-1",
                    "stem": "Given a service layer, how do you apply Clean Architecture?",
                    "options": {
                        "A": "Define a Protocol port in domain",
                        "B": "Define a Protocol port in domain",
                        "C": "Import FastAPI in domain",
                        "D": "All of the above",
                    },
                    "correct_answer": "A",
                    "explanation": "Duplicate and shortcut distractors should be rejected.",
                    "bloom_level": "apply",
                    "difficulty": "intermediate",
                    "competency_id": "COMP-2",
                    "module_number": 1,
                    "chunk_ids": [str(chunk_id)],
                }
            ]
        }
    )


def _build_orchestrator(
    *,
    llm: Any,
    chunk: RetrievedChunk,
    store: InMemoryWorkflowStore,
    config: OrchestratorConfig | None = None,
    qa_fallback: GroundedQAService | None = None,
) -> D3WorkflowOrchestrator:
    embedder = _StubEmbedder()
    vector_store = _StubVectorStore([chunk])
    registry = ToolRegistry(approval_lookup=store.get_approval)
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
        config=config,
    )


def test_typed_handoffs_across_all_three_agents_and_pause_at_gate() -> None:
    chunk = _make_chunk()
    store = InMemoryWorkflowStore()
    llm = _SequencedLLM(
        [
            _valid_mapper_json(chunk.chunk_id),
            _valid_designer_json(chunk.chunk_id),
            _valid_items_json(chunk.chunk_id),
        ]
    )
    orchestrator = _build_orchestrator(llm=llm, chunk=chunk, store=store)
    request = CurriculumRequest(
        target_role="Backend Engineer",
        course_code="SE-301",
        level=DifficultyLevel.INTERMEDIATE,
        num_items=1,
    )

    snapshot = asyncio.run(orchestrator.run(request))

    assert snapshot.run.status == AgentRunStatus.AWAITING_APPROVAL
    assert snapshot.degraded is False
    assert isinstance(snapshot.gap_report, CompetencyGapReport)
    assert isinstance(snapshot.module_outline, ModuleOutline)
    assert isinstance(snapshot.assessment_draft, AssessmentDraft)
    assert snapshot.validation_report is not None
    assert snapshot.validation_report.passed is True
    assert snapshot.approval_request is not None
    assert snapshot.approval_request.status == ApprovalStatus.PENDING
    assert len(snapshot.step_traces) == 4
    assert [t.agent_role for t in snapshot.step_traces] == [
        AgentRole.STANDARDS_MAPPER,
        AgentRole.CURRICULUM_DESIGNER,
        AgentRole.ITEM_GENERATOR,
        AgentRole.ORCHESTRATOR,
    ]
    assert str(chunk.chunk_id) in snapshot.step_traces[0].metadata["chunk_ids"]
    assert str(chunk.chunk_id) in snapshot.step_traces[2].metadata["chunk_ids"]


def test_automated_validation_catches_duplicate_and_trivial_options_and_retries_once() -> None:
    chunk = _make_chunk()
    bad_item = AssessmentItem(
        item_id="ITEM-BAD",
        stem="What is Clean Architecture?",
        options={
            "A": "Separate layers cleanly",
            "B": "Separate layers cleanly",
            "C": "All of the above",
            "D": "N/A",
        },
        correct_answer="A",
        explanation="Bad item fixture.",
        bloom_level=BloomLevel.APPLY,
        citations=[
            Citation(
                document_id=uuid4(),
                chunk_id=uuid4(),
                excerpt="Unverified chunk.",
            )
        ],
    )
    bad_draft = AssessmentDraft(
        course_code="SE-301",
        target_role="Backend Engineer",
        level=DifficultyLevel.INTERMEDIATE,
        items=[bad_item],
        answer_key={"ITEM-BAD": "B"},
    )

    report = validate_assessment_items(bad_draft, valid_chunk_ids={chunk.chunk_id})
    codes = {issue.code for issue in report.issues}
    assert report.passed is False
    assert "ANSWER_KEY_MISMATCH" in codes
    assert "DUPLICATE_OPTION" in codes
    assert "TRIVIAL_DISTRACTOR" in codes
    assert "BLOOM_MISALIGNMENT" in codes
    assert "MISSING_VALID_CITATION" in codes

    # Verify ItemGeneratorAgent re-prompts once on failure and recovers.
    llm = _SequencedLLM(
        [
            _duplicate_option_items_json(chunk.chunk_id),
            _valid_items_json(chunk.chunk_id),
        ]
    )
    generator = ItemGeneratorAgent(
        llm_provider=llm,
        embedding_provider=_StubEmbedder(),
        vector_store=_StubVectorStore([chunk]),
    )
    outline = ModuleOutline(
        course_code="SE-301",
        target_role="Backend Engineer",
        title="SE-301 Outline",
        level=DifficultyLevel.INTERMEDIATE,
        total_duration_hours=4.0,
        modules=[],
    )
    request = CurriculumRequest(
        target_role="Backend Engineer",
        course_code="SE-301",
        level=DifficultyLevel.INTERMEDIATE,
        num_items=1,
    )

    _draft, retry_report, trace = asyncio.run(generator.run(request, outline, run_id=uuid4()))
    assert retry_report.passed is True
    assert trace.metadata["attempts"] == 2
    assert len(llm.calls) == 2


def test_tool_allowlist_blocks_disallowed_tools_and_unapproved_export() -> None:
    run_id = uuid4()
    other_run_id = uuid4()
    pending = ApprovalRequest(
        agent_run_id=run_id,
        action=ToolName.EXPORT_CURRICULUM_PACKAGE.value,
        summary="Pending review",
        status=ApprovalStatus.PENDING,
    )
    rejected = ApprovalRequest(
        agent_run_id=run_id,
        action=ToolName.EXPORT_CURRICULUM_PACKAGE.value,
        summary="Rejected review",
        status=ApprovalStatus.REJECTED,
    )
    approved = ApprovalRequest(
        agent_run_id=run_id,
        action=ToolName.EXPORT_CURRICULUM_PACKAGE.value,
        summary="Approved review",
        status=ApprovalStatus.APPROVED,
    )
    edited = ApprovalRequest(
        agent_run_id=run_id,
        action=ToolName.EXPORT_CURRICULUM_PACKAGE.value,
        summary="Edited and approved review",
        status=ApprovalStatus.EDITED_AND_APPROVED,
    )
    lookup_map = {a.id: a for a in (pending, rejected, approved, edited)}
    registry = ToolRegistry(approval_lookup=lookup_map.get)

    # Disallowed tools fail fast.
    with pytest.raises(ToolNotAllowedError):
        registry.authorize(AgentRole.STANDARDS_MAPPER, ToolName.EXPORT_CURRICULUM_PACKAGE)
    with pytest.raises(ToolNotAllowedError):
        registry.authorize(AgentRole.STANDARDS_MAPPER, ToolName.CHECK_BLOOM_RUBRIC)

    # Side-effecting export blocked without approved ApprovalRequest.
    with pytest.raises(ApprovalRequiredError):
        registry.authorize(AgentRole.EXPORTER, ToolName.EXPORT_CURRICULUM_PACKAGE, run_id=run_id)
    with pytest.raises(ApprovalRequiredError):
        registry.authorize(
            AgentRole.EXPORTER,
            ToolName.EXPORT_CURRICULUM_PACKAGE,
            run_id=run_id,
            approval_request_id=pending.id,
        )
    with pytest.raises(ApprovalRequiredError):
        registry.authorize(
            AgentRole.EXPORTER,
            ToolName.EXPORT_CURRICULUM_PACKAGE,
            run_id=run_id,
            approval_request_id=rejected.id,
        )
    # Cross-run replay is blocked.
    with pytest.raises(ApprovalRequiredError):
        registry.authorize(
            AgentRole.EXPORTER,
            ToolName.EXPORT_CURRICULUM_PACKAGE,
            run_id=other_run_id,
            approval_request_id=approved.id,
        )

    # Approved and edited_and_approved unlock export for the matching run.
    registry.authorize(
        AgentRole.EXPORTER,
        ToolName.EXPORT_CURRICULUM_PACKAGE,
        run_id=run_id,
        approval_request_id=approved.id,
    )
    registry.authorize(
        AgentRole.EXPORTER,
        ToolName.EXPORT_CURRICULUM_PACKAGE,
        run_id=run_id,
        approval_request_id=edited.id,
    )


def test_approval_gate_transitions_and_api_endpoints() -> None:
    chunk = _make_chunk()
    store = InMemoryWorkflowStore()

    def _run_new_workflow() -> tuple[UUID, UUID]:
        llm = _SequencedLLM(
            [
                _valid_mapper_json(chunk.chunk_id),
                _valid_designer_json(chunk.chunk_id),
                _valid_items_json(chunk.chunk_id),
            ]
        )
        orchestrator = _build_orchestrator(llm=llm, chunk=chunk, store=store)
        snap = asyncio.run(
            orchestrator.run(
                CurriculumRequest(
                    target_role="Backend Engineer",
                    course_code="SE-301",
                    level=DifficultyLevel.INTERMEDIATE,
                    num_items=1,
                )
            )
        )
        assert snap.approval_request is not None
        return snap.run.id, snap.approval_request.id

    gate = ApprovalGateUseCase(store)

    # Approve transition.
    run1_id, app1_id = _run_new_workflow()
    res_approve = gate.decide(
        app1_id,
        decision=ApprovalDecisionAction.APPROVE,
        reviewer="lead.instructor@nvta.edu",
        comment="Looks solid.",
    )
    assert res_approve.approval.status == ApprovalStatus.APPROVED
    assert res_approve.run_status == AgentRunStatus.COMPLETED
    assert res_approve.export_unlocked is True
    assert gate.verify_export_unlocked(app1_id, run_id=run1_id).id == app1_id

    # Re-decision rejected with ConflictError.
    with pytest.raises(ConflictError):
        gate.decide(
            app1_id,
            decision=ApprovalDecisionAction.REJECT,
            reviewer="lead.instructor@nvta.edu",
            comment="Late change.",
        )

    # Reject requires reason.
    run2_id, app2_id = _run_new_workflow()
    with pytest.raises(ValidationError):
        gate.decide(
            app2_id,
            decision=ApprovalDecisionAction.REJECT,
            reviewer="lead.instructor@nvta.edu",
            comment="   ",
        )
    res_reject = gate.decide(
        app2_id,
        decision=ApprovalDecisionAction.REJECT,
        reviewer="lead.instructor@nvta.edu",
        comment="Distractors need domain alignment.",
    )
    assert res_reject.approval.status == ApprovalStatus.REJECTED
    assert res_reject.run_status == AgentRunStatus.CANCELLED
    assert res_reject.export_unlocked is False
    with pytest.raises(ApprovalRequiredError):
        gate.verify_export_unlocked(app2_id, run_id=run2_id)

    # Edit-and-approve transition + FastAPI endpoints.
    api_store = InMemoryWorkflowStore()
    api_llm = _SequencedLLM(
        [
            _valid_mapper_json(chunk.chunk_id),
            _valid_designer_json(chunk.chunk_id),
            _valid_items_json(chunk.chunk_id),
        ]
    )
    auth_store = InMemoryAuthStore()
    instructor, _viewer = seed_demo_accounts(
        auth_store,
        instructor_password="test-inst-password",
        viewer_password="test-viewer-password",
    )
    auth_service = AuthService(auth_store, secret_key="test-secret-key")
    headers = {"Authorization": f"Bearer {auth_service.issue_token_for(instructor)}"}

    app = create_app(
        workflow_store=api_store,
        orchestrator_factory=lambda: _build_orchestrator(
            llm=api_llm,
            chunk=chunk,
            store=api_store,
        ),
        approval_gate_factory=lambda: ApprovalGateUseCase(api_store),
        auth_service=auth_service,
    )
    client = TestClient(app)

    create_resp = client.post(
        "/api/v1/workflows/d3",
        json={
            "target_role": "Backend Engineer",
            "course_code": "SE-301",
            "level": "intermediate",
            "num_items": 1,
        },
        headers=headers,
    )
    assert create_resp.status_code == 200
    body = create_resp.json()
    assert body["status"] == "awaiting_approval"
    api_run_id = body["run_id"]
    api_approval_id = body["approval_id"]

    get_resp = client.get(f"/api/v1/runs/{api_run_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["status"] == "awaiting_approval"

    decide_resp = client.post(
        f"/api/v1/approvals/{api_approval_id}/decide",
        json={
            "decision": "edit_and_approve",
            "reviewer": "lead.instructor@nvta.edu",
            "comment": "Tightened stem phrasing.",
            "edited_payload": {"assessment_draft": {"items": []}},
        },
        headers=headers,
    )
    assert decide_resp.status_code == 200
    decided = decide_resp.json()
    assert decided["status"] == "edited_and_approved"
    assert decided["export_unlocked"] is True
    assert decided["diff_summary"] is not None


def test_max_iterations_and_timeout_degrade_gracefully_to_rag_summary() -> None:
    chunk = _make_chunk()
    fallback_llm = _SequencedLLM(
        [f"SE-301 covers Clean Architecture dependency rules [chunk:{chunk.chunk_id}]."]
    )
    qa_fallback = GroundedQAService(
        search_store=_StubVectorStore([chunk]),
        embedder=_StubEmbedder(),
        llm=fallback_llm,
        min_evidence_score=0.01,
    )
    request = CurriculumRequest(
        target_role="Backend Engineer",
        course_code="SE-301",
        level=DifficultyLevel.INTERMEDIATE,
        num_items=1,
    )

    # Case 1: max_iterations breaker triggers fallback.
    store_iter = InMemoryWorkflowStore()
    orch_iter = _build_orchestrator(
        llm=_SequencedLLM([_valid_mapper_json(chunk.chunk_id)]),
        chunk=chunk,
        store=store_iter,
        qa_fallback=qa_fallback,
        config=OrchestratorConfig(
            max_iterations=0,
            step_timeout_seconds=1.0,
            max_retries=0,
            retry_base_delay_seconds=0.0,
            enable_rag_fallback=True,
        ),
    )
    snap_iter = asyncio.run(orch_iter.run(request))
    assert snap_iter.degraded is True
    assert snap_iter.run.status == AgentRunStatus.COMPLETED
    assert snap_iter.run.response is not None
    assert "Clean Architecture" in snap_iter.run.response
    assert any(t.status == "degraded" for t in snap_iter.step_traces)

    # Case 2: per-step timeout triggers retries then graceful RAG fallback.
    fallback_llm_timeout = _SequencedLLM(
        [f"Fallback summary after timeout [chunk:{chunk.chunk_id}]."]
    )
    qa_fallback_timeout = GroundedQAService(
        search_store=_StubVectorStore([chunk]),
        embedder=_StubEmbedder(),
        llm=fallback_llm_timeout,
        min_evidence_score=0.01,
    )
    store_timeout = InMemoryWorkflowStore()
    orch_timeout = _build_orchestrator(
        llm=_SlowLLM(),
        chunk=chunk,
        store=store_timeout,
        qa_fallback=qa_fallback_timeout,
        config=OrchestratorConfig(
            max_iterations=5,
            step_timeout_seconds=0.02,
            max_retries=1,
            retry_base_delay_seconds=0.0,
            enable_rag_fallback=True,
        ),
    )
    snap_timeout = asyncio.run(orch_timeout.run(request))
    assert snap_timeout.degraded is True
    assert snap_timeout.run.status == AgentRunStatus.COMPLETED
    assert snap_timeout.run.response is not None
    assert "Fallback summary" in snap_timeout.run.response
    assert snap_timeout.step_traces[0].status == "failed"
    assert snap_timeout.step_traces[-1].action == "rag_fallback_summary"
    assert snap_timeout.run.error_message is not None
    assert "Timed out after" in snap_timeout.run.error_message


def test_parse_json_object_handles_prose_nested_fences_think_blocks_and_trailing_commas() -> None:
    # Prose before & after JSON + nested triple-backtick code block inside a JSON string.
    fenced_with_nested = (
        "Here is your JSON output:\n"
        "```json\n"
        "{\n"
        '  "items": [\n'
        "    {\n"
        '      "item_id": "ITEM-1",\n'
        '      "stem": "Review this code:\\n```python\\ndef f():\\n    return 1\\n```",\n'
        "    },\n"
        "  ],\n"
        "}\n"
        "```\n"
        "Let me know if you want changes."
    )
    parsed = parse_json_object(fenced_with_nested)
    assert isinstance(parsed["items"], list)
    assert parsed["items"][0]["item_id"] == "ITEM-1"
    assert "```python" in parsed["items"][0]["stem"]

    # Reasoning <think> block containing braces before actual JSON object.
    with_think = '<think>Consider {draft} structure first.</think>\n{"summary": "ok", "gaps": []}'
    assert parse_json_object(with_think) == {"summary": "ok", "gaps": []}

    # Unescaped literal newline inside a JSON string.
    unescaped_newline = '{"summary": "line 1\nline 2", "gaps": []}'
    assert parse_json_object(unescaped_newline)["summary"] == "line 1\nline 2"

    # Top-level non-object still raises ValidationError.
    with pytest.raises(ValidationError, match="top-level object"):
        parse_json_object("[1, 2, 3]")


def test_item_generator_recovers_from_invalid_json_with_repair_pass() -> None:
    chunk = _make_chunk()
    llm = _SequencedLLM(
        [
            "Sure! Here are the items: not valid json at all",
            _valid_items_json(chunk.chunk_id),
        ]
    )
    generator = ItemGeneratorAgent(
        llm_provider=llm,
        embedding_provider=_StubEmbedder(),
        vector_store=_StubVectorStore([chunk]),
    )
    outline = ModuleOutline(
        course_code="SE-301",
        target_role="Backend Engineer",
        title="SE-301 Outline",
        level=DifficultyLevel.INTERMEDIATE,
        total_duration_hours=4.0,
        modules=[],
    )
    request = CurriculumRequest(
        target_role="Backend Engineer",
        course_code="SE-301",
        level=DifficultyLevel.INTERMEDIATE,
        num_items=1,
    )

    draft, report, trace = asyncio.run(generator.run(request, outline, run_id=uuid4()))
    assert report.passed is True
    assert len(draft.items) == 1
    assert trace.status == "completed"
    assert len(llm.calls) == 2
    assert llm.calls[0]["metadata"]["response_format"] == "json_object"
    assert llm.calls[1]["metadata"]["json_repair"] is True
