# Agentic Workflow

This document describes how human engineers and AI coding agents collaborate on
`edu-copilot` safely and predictably.

## 1. Core Principles

- **Small, reviewable increments:** Each task maps to a single branch and a series
  of focused Conventional Commits.
- **Boundary-first design:** Every change must respect the Clean Architecture
  dependency rules defined in [ADR-001](adr/001-clean-architecture-and-fastapi.md),
  [GEMINI.md](../GEMINI.md), and [.cursorrules](../.cursorrules).
- **Human-in-the-loop control:** Agents make local edits and commits; humans
  review diffs, push branches, and approve merges.

## 2. Standard Loop

1. **Scope & Branch:** Create a dedicated feature branch (e.g. `1-repo-skeleton-ci`)
   linked to a task issue using `.github/ISSUE_TEMPLATE/task.md`.
2. **Plan Against Ports:** Identify which layer owns each change (`domain`,
   `application`, `infrastructure`, `tests`, or `docs`). Add or update domain
   ports before writing concrete adapters.
3. **Implement:** Generate minimal, strictly typed code with no unused
   dependencies or speculative abstractions.
4. **Verify Locally:** Run available checks before committing:
   - `ruff check .`
   - `mypy src`
   - `pytest`
   - Syntax/config sanity checks for YAML, TOML, and Docker files.
5. **Commit (No Auto-Push):** Create atomic commits following Conventional
   Commits. Leave `git push` to the maintainer unless explicitly requested.
6. **CI & Review:** Open a PR using `.github/pull_request_template.md`. Confirm
   `lint-and-test`, `dependency-audit`, and `secret-scan` pass in GitHub Actions.
7. **Log AI Usage:** Record notable AI-assisted sessions and decisions in
   [AI-USAGE-LOG.md](AI-USAGE-LOG.md).

## 3. Safety & Hygiene Rules

- Never pass real API keys or `.env` contents to prompts or commit them to git.
- Keep `pgdata/`, `*.pdf`, and `*.docx` exports out of version control.
- Require human approval before destructive git actions, dependency upgrades
  with breaking changes, or external deployments.
