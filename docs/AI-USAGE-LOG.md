# AI Usage Log

Tracks notable AI-assisted engineering tasks in `edu-copilot` for transparency,
reviewability, and reproducibility.

| Date | Branch / Commit | Tool / Agent | Task Summary | Verification & Human Review |
| --- | --- | --- | --- | --- |
| 2026-12-20 | `main` (`df74c4a`) | Antigravity | Repo hygiene: `.gitignore`, MIT `LICENSE`, `.env.example`, `CODEOWNERS`, PR & task issue templates. | Verified ignore rules via `git check-ignore`; reviewed `.env.example` contains placeholders only. |
| 2026-12-20 | `1-repo-skeleton-ci` (`d3c82a0`) | Antigravity | Scaffolded Clean Architecture layers (`domain`, `application`, `infrastructure`, `tests`, `docs/adr`) and domain `models.py`, `errors.py`, `ports.py`. | Verified `import src.domain` exposes all 20 symbols cleanly. |
| 2026-12-20 | `1-repo-skeleton-ci` (`a54c0d9`) | Antigravity | Added FastAPI `/health` and `/ready` probes, `pyproject.toml`, `Dockerfile`, and `docker-compose.yml` (`pgvector/pgvector:pg16` + `api`). | Verified Python compilation (`py_compile`) and `pyproject.toml` parsing (`tomllib`). |
| 2026-12-20 | `1-repo-skeleton-ci` (`4028b20`) | Antigravity | Added GitHub Actions CI workflow (`.github/workflows/ci.yml`) for `ruff`, `mypy`, `pytest`, `pip-audit`, and `gitleaks`. | Validated YAML syntax with `yaml.safe_load`. |
| 2026-12-20 | `1-repo-skeleton-ci` (this commit) | Antigravity | Added ADR-001, `GEMINI.md`, `.cursorrules`, `docs/AGENTIC-WORKFLOW.md`, and this log. | Local commit only; pending maintainer review and manual push. |

## Entry Guidelines

Add a row whenever AI assistance produces or substantially modifies code,
architecture docs, CI workflows, or configuration. Record:
- The commit or branch affected
- What was generated or refactored
- What checks were actually run (and what still needs manual verification)
