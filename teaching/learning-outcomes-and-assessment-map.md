# Learning Outcomes & Assessment Map

Aligned with **Bloom's Revised Taxonomy**, mapping session learning outcomes directly to
lab tasks, stretch challenges, and grading rubric criteria.

| LO ID | Learning Outcome | Bloom's Level | Lab Task / Stretch | Grading Evidence & Weight |
| --- | --- | --- | --- | --- |
| **LO-1** | Explain why naive dense-only RAG fails on exact course codes, OCR noise, and missing evidence. | Understand | Lab Part 1 (Q1A), Slides 4–7 | Clear contrast between dense-only vs. hybrid RRF + refusal threshold (15%) |
| **LO-2** | Diagnose low-confidence scanned PDFs (`T6`) and justify human-in-the-loop flagging (`needs_review`). | Analyze | Lab Part 1 (steps 1–4) | Correct OCR test output + confidence threshold rationale (15%) |
| **LO-3** | Run the evaluation harness (`eval/run_eval.py`) and interpret adversarial failures honestly. | Evaluate | Lab Part 2 (Q2A), Stretch 3 | Interprets hit-rate, groundedness, refusal, and injection resistance without overclaiming offline results (20%) |
| **LO-4** | Verify typed multi-agent handoffs, `ToolRegistry` allow-lists, and server-enforced RBAC (`401`/`403`). | Apply | Lab Part 3 (steps 1–2) | Passes `test_d3_workflow_and_gate.py`; demonstrates `viewer` 403 and unapproved export 403 (20%) |
| **LO-5** | Validate T6 DOCX/PDF exports for structural quality (separated answer key + traceable chunk citations). | Evaluate | Lab Part 3 (Q3A) | Confirms page-separated answer key & complete citation metadata (10%) |
| **LO-6** | Trace end-to-end execution latency, token counts, and estimated USD cost using `X-Correlation-ID`. | Apply | Lab Part 4 (Q4A) | Queries `/api/v1/traces/{correlation_id}` and identifies `llm_usage_logs` fields (10%) |
| **LO-7** | Extend deterministic validation rules or module citation checks without breaking Clean Architecture. | Create | Stretch 1 or Stretch 2 | Passing `ruff`, `mypy src`, and new unit test with zero SDK imports in `src/application/` (10%) |

## Grading Rubric Summary

| Performance Band | Criteria |
| --- | --- |
| **Exceeds Expectations (90–100%)** | All core lab parts verified with concrete command outputs, accurate answers to Q1A–Q4A, plus at least 1 completed Stretch Challenge with passing `ruff`/`mypy`/`pytest`. |
| **Meets Expectations (75–89%)** | All 4 core lab parts completed accurately with evidence of RBAC 403, approval gate 403, DOCX/PDF export inspection, and trace lookup. |
| **Approaching Expectations (60–74%)** | Most lab steps run, but missing either adversarial failure explanation (Q2A) or approval/export verification (Part 3). |
| **Needs Revision (< 60%)** | Unable to run core tests or confuses prompt-only warnings with structural enforcement. |
