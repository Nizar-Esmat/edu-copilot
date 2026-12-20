# AI Usage Log

Tracks notable AI-assisted engineering tasks in `edu-copilot` for transparency,
reviewability, and reproducibility.

| Date | PR / Branch | Tool / Agent | Delegated to AI | Manual Verification, Corrections & AI Mistakes Caught |
| --- | --- | --- | --- | --- |
| 2026-12-20 | PR #1 / `main` (`df74c4a`) | Antigravity | Repo hygiene: `.gitignore`, MIT `LICENSE`, `.env.example`, `CODEOWNERS`, PR & task issue templates. | Verified ignore rules via `git check-ignore`; confirmed `.env.example` contains placeholders only; caught and fixed a stray typo in `LICENSE` (`OT/HER` -> `OTHER`) before final status check. |
| 2026-12-20 | PR #1 / `1-repo-skeleton-ci` (`d3c82a0`) | Antigravity | Scaffolded Clean Architecture layers (`src/domain`, `src/application`, `src/infrastructure`, `tests`, `docs/adr`) and domain `models.py`, `errors.py`, `ports.py`. | Clean Architecture boundary check verified (`src/domain/` uses stdlib only; `import src.domain` exposes all 20 symbols). Initially committed on `main` and cherry-picked onto `1-repo-skeleton-ci`. |
| 2026-12-20 | PR #1 / `1-repo-skeleton-ci` (`a54c0d9`) | Antigravity | Added FastAPI `/health` and `/ready` probes, `pyproject.toml`, `Dockerfile`, and `docker-compose.yml` (`pgvector/pgvector:pg16` + `api`). | Verified Python syntax (`py_compile`) and `pyproject.toml` parsing (`tomllib`). |
| 2026-12-20 | PR #1 / `1-repo-skeleton-ci` (`4028b20`) | Antigravity | Added `.github/workflows/ci.yml` (`ruff`, `mypy`, `pytest`, `pip-audit`, `gitleaks`). | Validated YAML syntax with `yaml.safe_load`. **CI issues caught:** (1) `README.md` was UTF-16 LE BOM (from PowerShell), crashing `hatchling` during `pip install`; (2) `write_file` initially preserved UTF-16 on overwrite, fixed by writing raw UTF-8 bytes; (3) no tests existed initially (`pytest` exit code 5), so `tests/test_health.py` was added; (4) `ruff` flagged `UP017`, `UP035`, `UP042`, and `I001` import sorting, which were fixed; (5) `pip-audit` updated to `--skip-editable` for local package metadata. |
| 2026-12-20 | PR #1 / `1-repo-skeleton-ci` (`8b4328e`) | Antigravity | Added ADR-001, `GEMINI.md`, `.cursorrules`, `docs/AGENTIC-WORKFLOW.md`, and initial `docs/AI-USAGE-LOG.md`. | **Mistake caught:** AI initially generated `CLAUDE.md` despite project using Antigravity/Gemini; replaced with `GEMINI.md` and updated references. Maintainer also reinforced manual-only `git commit` and `git push` policy. |
| 2026-12-20 | PR #2 / `2-corpus-brd` | Antigravity | Created `scripts/generate_corpus.py` and generated 32 synthetic documents for Nile Valley Technical Academy (28 Markdown docs + 4 Pillow-rendered image-only PDFs). | **Verified:** 28 MD docs (`77,005` words, `196` est. pages @ 450 wpp) + 4 scanned PDFs (`22` actual pages) = **32 docs / 218 pages** (`>= 150` target). Verified via `pymupdf` that all 4 PDFs have `0` embedded text characters. Audited for zero real PII (synthetic role accounts only). **Mistakes caught:** (1) `.gitignore` rule `*.pdf` would have blocked fixture PDFs — added `!data/corpus/scanned_pdfs/*.pdf`; (2) wrapped 12 lines >100 chars in `scripts/generate_corpus.py` for `ruff` `E501`. |
| 2026-12-20 | PR #2 / `2-corpus-brd` | Antigravity | Drafted `docs/BRD.md` (variant derivation `D3` + `T6`, personas, `BR-01`–`BR-16`, out-of-scope, business rules, risks, and traceability matrix). | Verified no raw National ID digits are stored, all 16 business requirements have concrete acceptance criteria, and statuses match actual repository progress (`Planned` / `Partial`). |
| 2026-12-20 | PR #2 / `2-corpus-brd` | Antigravity | Drafted `docs/adr/002-chunking-and-retrieval-strategy.md` (structure-aware ~450-token chunking, 60-token overlap, `pgvector` + `tsvector`/`ts_rank_cd` RRF `k=60`, refusal threshold). | Reviewed consistency against ADR-001 (`pgvector/pgvector:pg16`), BRD (`BR-03`–`BR-05`), and domain models/ports (`Chunk`, `Citation`, `VectorStore`). |

## Summary of AI Mistakes & Guardrails Added

1. **Wrong instruction filename (`CLAUDE.md` vs `GEMINI.md`):** Replaced with `GEMINI.md` and enforced Antigravity-specific guidelines.
2. **UTF-16 `README.md` breaking CI `pip install`:** Rewrote as raw UTF-8 bytes and added a tracked-file BOM check mindset.
3. **Missing initial tests & `ruff` style drift:** Added `tests/test_health.py` and fixed `UP017`, `UP035`, `UP042`, `I001`, and `E501` issues (`ruff` not installed in local base Python, so CI remains the authoritative gate).
4. **Fixture PDFs vs `.gitignore`:** Added scoped negation `!data/corpus/scanned_pdfs/*.pdf` while keeping exported PDFs ignored.
5. **Git autonomy boundary:** Explicit rule recorded — AI edits files only; maintainer runs `git commit` and `git push` manually.

## Entry Guidelines

Add a row whenever AI assistance produces or substantially modifies code,
architecture docs, CI workflows, or configuration. Record:
- The PR / branch affected
- What was delegated to AI
- What checks were actually run, what was corrected manually, and any AI mistakes caught
