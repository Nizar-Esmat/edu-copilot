# ADR-001: Clean Architecture and FastAPI

- **Status:** Accepted
- **Date:** 2026-12-20
- **Decision Makers:** Nizar Esmat

## Context

`edu-copilot` is an AI-powered educational copilot that integrates with multiple
external and infrastructure concerns: LLM providers, embedding providers, vector
stores (`pgvector`), OCR engines, and document exporters (PDF/DOCX/Markdown).

Without strict architectural boundaries early on, FastAPI handlers, database
models, and vendor SDK calls tend to leak into core business logic. That makes
unit testing slow, vendor swaps expensive, and AI-assisted changes harder to
review safely.

## Decision

1. **Adopt Clean Architecture (ports & adapters) under `src/`:**
   - `src/domain/` — Pure Python entities (`models.py`), domain exceptions
     (`errors.py`), and `@runtime_checkable` `Protocol` interfaces (`ports.py`).
     Zero dependencies on FastAPI, Pydantic, database drivers, or vendor SDKs.
   - `src/application/` — Use cases, workflows, and orchestration services.
     Depends only on `src/domain/` (models, errors, and port protocols).
   - `src/infrastructure/` — Concrete adapters implementing domain ports,
     persistence, and delivery mechanisms (including HTTP API under
     `src/infrastructure/api/`). Depends inward on `src/application/` and
     `src/domain/`.

2. **Use FastAPI as the HTTP delivery adapter (`src/infrastructure/api/main.py`):**
   - Exposes `create_app()` with dependency injection hooks so tests can supply
     fakes without live infrastructure.
   - Provides `/health` (liveness) and `/ready` (readiness) probes from day one.

3. **Use PostgreSQL with `pgvector` (`pgvector/pgvector:pg16`) via Docker Compose:**
   - Keeps relational metadata and vector embeddings in a single local-friendly
     database service with health checks.

## Consequences

### Positive
- Core domain entities and protocols remain framework-independent and fast to test.
- Swapping LLM, embedding, OCR, or export providers requires only a new adapter
  in `src/infrastructure/` implementing the matching protocol in `src/domain/ports.py`.
- Both human reviewers and AI coding agents have unambiguous boundary rules.

### Trade-offs
- Slightly more upfront structure and explicit mapping between layers compared
  to putting logic directly inside FastAPI route handlers.
- Port interfaces must be maintained deliberately as use cases evolve.

## Alternatives Considered

- **Layered FastAPI MVC (routes → services → ORM):** Rejected because ORM and
  SDK types easily bleed into services and domain logic.
- **Microservices from day one:** Rejected as premature complexity; a modular
  monolith with clean ports covers the current scope and can split later if needed.
