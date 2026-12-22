# Agentic Workflow

This document explains how human engineers and AI coding agents (Antigravity / Gemini)
collaborated to build `edu-copilot` safely, predictably, and auditably across PR #1–#8.

## 1. Instruction Files & Clean Architecture Guardrails

Every AI coding session is constrained by persistent repository rules:

- **[`GEMINI.md`](../GEMINI.md) & [`.cursorrules`](../.cursorrules):** Define the assigned variant (`D3` + `T6`), inward-only Clean Architecture dependency rules, coding standards (`Python >= 3.11`, `mypy --strict`, `ruff` line length 100), Conventional Commits, and the hard **no auto-push** rule.
- **Layer Boundaries ([ADR-001](adr/001-clean-architecture-and-fastapi.md)):**
  ```text
  src/infrastructure/  -->  src/application/  -->  src/domain/
  ```
  - `src/domain/`: pure Python dataclasses, exceptions, and `Protocol` ports only.
  - `src/application/`: agents, orchestrator, approval gate, export use case, auth, and ingestion — zero FastAPI, SQLAlchemy, or vendor SDK imports.
  - `src/infrastructure/`: concrete adapters (PostgreSQL/`pgvector`, Tesseract OCR, DOCX/PDF exporters, HTTPX LLM/embedding clients, FastAPI routes, observability, Web UI) wired in `create_app()`.

## 2. Standard Development Loop

1. **Scope & Branch:** One issue/PR per focused milestone (`PR #1` skeleton & CI -> `PR #2` corpus & BRD -> `PR #3` ingestion & OCR -> `PR #4` hybrid RAG -> `PR #5` eval harness -> `PR #6` D3 agents & approval gate -> `PR #7` T6 exports, RBAC, sessions, observability, SSE & UI -> `PR #8` design, architecture, security & teaching pack).
2. **Contract First:** Define domain dataclasses and `Protocol` ports before writing application logic or infrastructure adapters.
3. **Minimal, Strictly Typed Edits:** Keep each commit scoped to a single concern with zero speculative abstractions or unused dependencies.
4. **Local Verification Gates:** Run before every commit:
   - `ruff check .` (rules `E, F, I, UP, B`, line length 100)
   - `mypy src` (`strict = true`)
   - `pytest` (unit + integration tests; skips cleanly when external binaries/DB are absent)
   - YAML/TOML sanity checks when editing CI or `pyproject.toml`
5. **Commit Locally, Human Pushes:** Create clean Conventional Commits locally; leave `git push`, PR review, and merges to the maintainer.
6. **CI Quality Gates (`.github/workflows/ci.yml`):**
   - `lint-and-test`: `ruff check .`, `mypy src`, `pytest`
   - `dependency-audit`: `pip-audit --skip-editable` (with documented temporary exception for unpatched `CVE-2026-137940`)
   - `secret-scan`: `gitleaks/gitleaks-action@v2` across full git history
7. **Log AI Usage:** Record notable AI-assisted tasks, mistakes caught, and verification results in [AI-USAGE-LOG.md](AI-USAGE-LOG.md).

## 3. Reusable Prompt Patterns Used in This Project

- **Contract & Port Prompt:**
  > *"Define strictly typed pure-Python dataclasses/Protocols in `src/domain/` with zero framework or SDK imports. Match existing naming and export from `src/domain/__init__.py`."*
- **Bounded Agent Prompt:**
  > *"Implement `<AgentName>` in `src/application/agents/` using only allowed tools `[...]` enforced by `ToolRegistry`. Wrap retrieved text in `<retrieved_context>` tags, verify cited chunk UUIDs against the retrieved set, and keep `src/application/` free of FastAPI/SQLAlchemy/SDK imports."*
- **Verification-Gated Commit Prompt:**
  > *"Run `ruff check .`, `mypy src`, and `pytest`, fix any reported issues, then commit with Conventional Commit message `<type>(<scope>): <summary>`. Do not run `git push`."*
- **Honest Gap Review Prompt:**
  > *"Separate target production architecture from what is actually implemented today. Explicitly mark gaps as `Implemented` / `Partial` / `Deferred` with interim mitigations and effort/cost to close."*

## 4. Where AI Assistance Fell Short (Honest Retrospective)

1. **Stringified FastAPI `Annotated[User, Depends(...)]` Closures (PR #7):** With `from __future__ import annotations`, FastAPI failed to resolve closure-based `Depends(...)` dependencies inside `Annotated`, returning HTTP `422` on authenticated routes. Fixed by removing `from __future__ import annotations` from the route/dependency modules and re-running `pytest`.
2. **Third-Party Type Stubs & Narrowing (`mypy --strict`):** `reportlab` lacked bundled stubs and `dict.get(...)` unions triggered `union-attr` errors in `exporters/common.py`. Fixed with a small `_as_dict` narrowing helper and scoped `# type: ignore[import-untyped]` comments.
3. **Unpatched Transitive CVE Discovery (`pip-audit`):** AI-selected `pillow` resolved to `13.0.0` in CI, hitting `CVE-2026-137940` (`ImageMath` `DIV_I`/`MOD_I` DoS, unused here, no fix version indexed). Required manual investigation and a documented `--ignore-vuln` CI flag.
4. **Style & Encoding Drift:** Early commits hit `E501` line-length wrapping, `I001` import sorting, and a UTF-16 `README.md` from PowerShell. All caught by `ruff` and CI `hatchling` builds.
5. **Instruction File & Git Boundary Drift:** Early scaffolding generated `CLAUDE.md` instead of `GEMINI.md`; reinforced via persistent rules in `GEMINI.md` and explicit no-push policy.
6. **Expedient Default In-Memory Stores:** To keep `create_app()` and tests runnable without a live Postgres instance, runtime stores default to in-memory adapters even though SQLAlchemy ORM models and Alembic migrations (`0002`–`0004`) are in place. Documented openly in [SYSTEM-DESIGN.md](SYSTEM-DESIGN.md) Part B.

## 5. Safety & Hygiene Rules

- Never pass real API keys or `.env` contents to prompts or commit them to git.
- Keep `pgdata/`, `*.pdf`, and `*.docx` exports out of version control (except scoped fixture negation `!data/corpus/scanned_pdfs/*.pdf`).
- Require human approval before destructive git actions, external deployments, or pushing branches.
