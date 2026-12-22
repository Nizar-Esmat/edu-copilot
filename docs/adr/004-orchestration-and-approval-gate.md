# ADR-004: Orchestration Pattern and Human Approval Gate

- **Status:** Accepted
- **Date:** 2026-12-22
- **Decision Makers:** Nizar Esmat
- **Related Documents:** [ADR-001](001-clean-architecture-and-fastapi.md), [ADR-002](002-chunking-and-retrieval-strategy.md), [ADR-003](003-vector-store-choice.md), [BRD](../BRD.md), [AGENTIC-WORKFLOW](../AGENTIC-WORKFLOW.md)

## Context

The D3 Education Curriculum & Assessment Design workflow transforms a `CurriculumRequest`
(`target_role`, `course_code`, `level`, `num_items`) into grounded instructional artifacts
and a side-effecting T6 export package (DOCX/PDF with tables, answer keys, and traceable
chunk citations).

Two core architectural risks must be addressed directly:

1. **Unpredictable control flow and runaway agent loops:** Open-ended autonomous supervisor
   loops (where an LLM freely chooses which agent or tool to invoke next until it decides to
   stop) introduce variable latency, unbounded token cost, brittle prompt-to-prompt handoffs,
   and hard-to-debug failure modes.
2. **Plausible-but-wrong assessment items & unapproved exports:** Generated MCQs can read
   fluently while containing ambiguous keys, trivial distractors, mismatched Bloom's taxonomy
   levels, or fabricated citations. Furthermore, exporting unreviewed content to DOCX/PDF is
   a side-effecting action that must not run without explicit Lead Instructor sign-off.

## Decision

We adopt a **Typed Sequential Pipeline with a Bounded Validation Loop** and a **Persisted,
Structurally Enforced Human Approval Gate**:

```text
CurriculumRequest
  -> StandardsMapperAgent      (allowed: search_corpus)
     -> CompetencyGapReport
  -> CurriculumDesignerAgent   (allowed: search_corpus, check_bloom_rubric)
     -> ModuleOutline
  -> ItemGeneratorAgent        (allowed: search_corpus, validate_assessment_items)
     -> AssessmentDraft + ValidationReport (bounded single repair retry on failure)
  -> ApprovalGate (PAUSED: awaiting_approval)
     -> approve | reject (reason required) | edit_and_approve (diff recorded)
  -> T6 Export (export_curriculum_package; side_effecting=True, requires approved ID)
```

## Rationale

### 1. Why a Typed Sequential Pipeline Over an Open-Ended Supervisor Loop

| Dimension | Typed Sequential Pipeline + Bounded Loop | Open-Ended Autonomous Supervisor |
| --- | --- | --- |
| **Latency & Cost** | Predictable 3-stage execution with a hard `max_iterations` breaker and at most 1 repair retry in `ItemGeneratorAgent`. | Unbounded turn count; supervisor can ping-pong between sub-agents under ambiguity. |
| **Stage Contracts** | Pure Python dataclass handoffs (`CurriculumRequest` -> `CompetencyGapReport` -> `ModuleOutline` -> `AssessmentDraft` -> `ValidationReport`) enforced by strict `mypy`. | Free-form text/JSON messages that frequently drift or drop required fields. |
| **Least Privilege** | Each agent role receives an explicit `ToolRegistry` allow-list (`STANDARDS_MAPPER`: `['search_corpus']`, `CURRICULUM_DESIGNER`: `['search_corpus', 'check_bloom_rubric']`, `ITEM_GENERATOR`: `['search_corpus', 'validate_assessment_items']`, `EXPORTER`: `['export_curriculum_package']`). | Broad shared tool surface increases blast radius and prompt-injection exposure. |
| **Debugging & Teaching** | Deterministic step order with persisted `AgentStepTrace` records (agent role, tools called, cited `chunk_ids`, latency, status) makes runs easy to inspect by `run_id` and explain to instructors/students. | Non-deterministic branching makes reproducing bugs and grading behavior difficult. |

### 2. Guarding Against Plausible-but-Wrong Assessment Items

Because LLM fluency does not guarantee assessment validity, `ItemGeneratorAgent` always
runs a deterministic `validate_assessment_items(...)` pass before leaving Stage 2:

1. **Unambiguous single correct key:** Verifies `correct_answer` is a single key present in
   `options` and matches `answer_key[item_id]`.
2. **Plausible, non-trivial distractors:** Rejects insufficient options (`< 3`), empty or
   trivially short options, duplicate option texts (case-insensitive), and shortcut markers
   such as `"all of the above"`, `"none of the above"`, or `"N/A"`.
3. **Bloom's taxonomy alignment:** Checks stem wording against the declared `BloomLevel`
   action-verb rubric to catch mismatches between stated cognitive depth and actual item
   phrasing.
4. **Grounded chunk citations:** Requires every item to reference at least one valid chunk
   UUID that actually appeared in the retrieved corpus context for that run (blocking
   fabricated or dropped citations).

If any error-level issue is detected, the agent re-prompts the LLM **once** with the exact
validation error codes and messages, then re-validates. This bounded loop catches common
defects without risking infinite retry cycles.

### 3. Structural Enforcement of the Lead Instructor Approval Gate

Human oversight is enforced in code and persistence rather than by prompt instructions:

- **Persisted run and approval state:** `agent_runs` and `approval_requests` (Alembic
  migration `0002_agent_runs_and_approvals`) persist every run, D3 artifact, step trace,
  reviewer identity, decision note, timestamp, and `edited_payload`.
- **Three explicit decisions:** `ApprovalGateUseCase.decide(...)` supports:
  - `approve` -> sets `approved`, unlocks export, transitions run to `completed`.
  - `reject` -> requires a non-empty `comment` (reason), sets `rejected`, keeps export
    locked, transitions run to `cancelled`.
  - `edit_and_approve` -> requires `edited_payload`, computes a top-level `diff_summary`
    against the original draft, sets `edited_and_approved`, unlocks export, transitions run
    to `completed`.
- **Hard side-effect block in `ToolRegistry`:** `export_curriculum_package` is registered
  with `side_effecting=True` and `requires_approval=True`. Calling
  `ToolRegistry.authorize(AgentRole.EXPORTER, ToolName.EXPORT_CURRICULUM_PACKAGE, ...)`
  raises `ApprovalRequiredError` unless an `ApprovalRequest` with status `approved` or
  `edited_and_approved` is verified for the matching `run_id`.
- **Re-decision protection:** Already-resolved approval requests reject subsequent
  decisions with `ConflictError` (HTTP `409`).

## FR-5 Runtime Guardrails

To keep the pipeline resilient under real LLM and network failures,
`D3WorkflowOrchestrator` enforces:

- **Iteration breaker:** Configurable `max_iterations` aborts runaway orchestration.
- **Per-step timeout:** Every agent invocation is wrapped in `asyncio.wait_for`.
- **Exponential backoff retries:** Transient provider/timeout errors retry up to
  `max_retries` times with exponential delay. Non-retryable policy errors
  (`ToolNotAllowedError`, `ApprovalRequiredError`) fail fast.
- **Graceful degradation:** If agent steps exhaust retries and `enable_rag_fallback=True`,
  the orchestrator falls back to a plain grounded RAG summary (`GroundedQAService`) and
  records `status="degraded"` in the run trace instead of crashing silently.

## Alternatives Considered & Rejected

| Option | Why Not Selected |
| --- | --- |
| **Open-ended supervisor / ReAct loop** | Higher latency variability, harder to bound token spend, weaker stage-level type guarantees, and significantly more difficult to audit for an educational accreditation workflow. |
| **Prompt-only approval instruction** | Asking an LLM "do not export before approval" is bypassable via prompt injection or hallucination. The gate must be enforced structurally by `ToolRegistry` and persisted state. |
| **Unbounded item-repair loop** | Re-prompting until validation passes risks infinite loops and runaway costs when the underlying context is weak; a single repair retry followed by surfacing remaining issues to the Lead Instructor is safer and more transparent. |

## Consequences

### Positive
- Predictable latency, bounded cost, and strict type-checked handoffs between agents.
- Every run is inspectable by `run_id` with full tool calls, cited chunk IDs, timings, and
  human approval audit trails.
- Unapproved exports are structurally impossible through the `ToolRegistry` contract.

### Trade-offs
- Less dynamic than an autonomous supervisor for ad-hoc, cross-domain workflows outside D3.
- Deterministic Bloom's verb checks can produce false positives on nuanced scenario stems,
  requiring occasional Lead Instructor judgment at the approval gate.
