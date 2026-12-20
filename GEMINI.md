# GEMINI.md — Project Guidelines for Antigravity

## Architecture & Dependency Rules

This repository follows **Clean Architecture** (see [docs/adr/001-clean-architecture-and-fastapi.md](docs/adr/001-clean-architecture-and-fastapi.md)).

Allowed dependency direction (inward only):

```
src/infrastructure/  ──▶  src/application/  ──▶  src/domain/
```

### Strict Layer Boundaries

- **`src/domain/`**
  - Contains pure Python dataclasses (`models.py`), exceptions (`errors.py`), and `Protocol` ports (`ports.py`).
  - **MUST NOT** import from `src/application/`, `src/infrastructure/`, `fastapi`, `pydantic`, `psycopg`, SQLAlchemy, or any LLM/OCR/export vendor SDK.
- **`src/application/`**
  - Contains use cases and orchestration services.
  - **MAY** import from `src/domain/`.
  - **MUST NOT** import from `src/infrastructure/` or HTTP/DB/vendor frameworks.
  - Always depend on port protocols (`LLMProvider`, `EmbeddingProvider`, `VectorStore`, `OCRProcessor`, `DocumentExporter`), never concrete adapters.
- **`src/infrastructure/`**
  - Implements domain ports and hosts delivery mechanisms (`src/infrastructure/api/`).
  - **MAY** import from `src/application/` and `src/domain/`.
  - Wire concrete dependencies in composition roots (e.g., `create_app()` in `src/infrastructure/api/main.py`).

## Coding & Verification Standards

- Python `>=3.11`, strict type annotations (`mypy src`).
- Linting/formatting checked with `ruff check .` (line length 100, rules `E,F,I,UP,B`).
- Tests live under `tests/` and run with `pytest`.
- Security checks run in CI via `pip-audit` and `gitleaks`.
- Never commit `.env`, real API keys/secrets, `pgdata/`, or generated exports (`*.pdf`, `*.docx`). Update `.env.example` when adding configuration keys.

## Git & Commit Conventions

- Use Conventional Commits (`feat:`, `fix:`, `chore:`, `ci:`, `docs:`, `refactor:`, `test:`).
- Keep commits small, scoped, and focused on a single concern.
- Do not push directly to `main`; work on feature branches and open PRs.
- **Never run `git push`** — always leave pushing to the maintainer.
- Record significant AI-assisted design or implementation decisions in `docs/AI-USAGE-LOG.md`.

## Project Domain & Assigned Variant

- **System:** Domain Copilot — Agentic RAG Platform (ITI Technical Instructor Assessment)
- **Domain Pack (`D3` — Education Curriculum & Assessment Design):**
  - Workflow: `Target role -> competency gaps -> module outline -> assessment items + answer key`
  - Required Agents (+ Orchestrator): `Standards Mapper`, `Curriculum Designer`, `Item Generator` (with automated item validation pass)
  - Human Approval Gate: Lead Instructor must explicitly approve (`approve` / `reject` / `edit-and-approve`) before any export/write action runs.
- **Mandatory Twist (`T6` — Document In / Out):**
  - Document In: OCR of scanned PDFs with per-page confidence scores and low-confidence flagging.
  - Document Out: Professionally formatted DOCX and PDF exports with tables, answer keys, and traceable chunk citations.