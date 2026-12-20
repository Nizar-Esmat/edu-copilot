"""Smoke tests for API probes and domain models."""

from fastapi.testclient import TestClient

from src.domain.models import AgentRun, ApprovalRequest, Chunk, Citation, Document
from src.infrastructure.api.main import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_returns_200_when_db_ok() -> None:
    app = create_app(db_readiness_check=lambda: (True, "ok"))
    client = TestClient(app)
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {"database": "ok"}}


def test_ready_returns_503_when_db_unreachable() -> None:
    app = create_app(db_readiness_check=lambda: (False, "unreachable"))
    client = TestClient(app)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "checks": {"database": "unreachable"}}


def test_domain_models_instantiate() -> None:
    doc = Document(
        title="Algebra 101",
        source_uri="s3://bucket/a.pdf",
        content_type="application/pdf",
    )
    chunk = Chunk(document_id=doc.id, content="Linear equations", index=0)
    citation = Citation(document_id=doc.id, chunk_id=chunk.id, excerpt="Linear equations")
    run = AgentRun(prompt="Explain linear equations", citations=[citation])
    approval = ApprovalRequest(agent_run_id=run.id, action="export_pdf", summary="Export notes")

    assert citation.document_id == doc.id
    assert approval.agent_run_id == run.id
