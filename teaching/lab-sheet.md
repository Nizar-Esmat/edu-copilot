# Hands-On Lab Sheet — `edu-copilot` (`D3` + `T6`)

**Estimated Time:** 45–60 minutes (core tasks) + 30 minutes (stretch challenges)
**Prerequisites:** Docker Compose running (`docker compose up --build`) **or** local `.venv` activated (`pytest`, `python -m eval.run_eval`).

---

## Part 1 — Ingesting a Low-Confidence Scanned PDF (`T6`)

1. Inspect the scanned PDF fixtures under `data/corpus/scanned_pdfs/`:
   - `SCAN-CD-302-kubernetes-lab-rubric-v1.1.pdf`
   - `SCAN-DE-302-data-governance-checklist-v1.0.pdf`
   - `SCAN-QA-101-accreditation-ocr-review-memo-v1.0.pdf`
   - `SCAN-SE-301-legacy-api-assessment-bank-v1.0.pdf`
2. Run the unit/integration OCR tests:
   ```bash
   pytest tests/test_ocr.py tests/integration/test_ocr_scanned_pdf.py -v
   ```
3. In the Web UI (`http://localhost:8000/`):
   - Sign in as `instructor@nilevalley.edu` (using your `DEMO_INSTRUCTOR_PASSWORD` from `.env`).
   - Run **Ingest** with path `data/corpus/scanned_pdfs`.
   - Record the returned `status` and `ocr_avg_confidence` for each PDF.
4. **Question 1A:** Why does `edu-copilot` flag pages with confidence `< 0.75` as `needs_review` instead of dropping or silently indexing them?

---

## Part 2 — Running the Evaluation Harness & Inspecting Failures (`FR-3`)

1. Execute the offline baseline evaluation:
   ```bash
   python -m eval.run_eval --mode offline
   ```
2. Open `docs/EVALUATION.md` and `eval/results/baseline.json`.
3. Inspect the failing adversarial cases (`ADV-02`, `ADV-03`, `ADV-05`, `ADV-08`–`ADV-10`).
4. **Question 2A:** Why is `adversarial_refusal_rate` lower in `--mode offline` even though `hit_rate@k` and `groundedness` are high?
5. Run the harness unit tests:
   ```bash
   pytest tests/unit/test_eval_harness.py -v
   ```

---

## Part 3 — Executing a D3 Workflow & Testing the Approval Gate (`D3` + `T6`)

1. Run the D3 contract test suite:
   ```bash
   pytest tests/unit/test_d3_workflow_and_gate.py -v
   ```
2. In the Web UI (`http://localhost:8000/`):
   - As `viewer@nilevalley.edu`, try clicking **Start D3 Stream** -> verify you receive **HTTP 403 Forbidden**.
   - Switch to `instructor@nilevalley.edu`.
   - Start a D3 workflow (`Backend Engineer`, `SE-301`, `intermediate`, `num_items=3`).
   - Watch the live SSE events: `agent_started`, `tool_called`, `chunk_retrieved`, `approval_required`, `done`.
   - **Before approving**, click **Download DOCX** -> verify **HTTP 403**.
   - Click **Approve** (or **Edit & Approve** with edited JSON), then download both **DOCX** and **PDF**.
3. **Question 3A:** Verify in the downloaded DOCX/PDF that the **Instructor Answer Key** is on a separate page from the **Student Assessment**, and that the **References & Chunk Citations** table lists `chunk_id`, `source_path`, `section_title`, and `page_number`.

---

## Part 4 — Inspecting Traces & Cost by Correlation ID (`FR-9`)

1. From any completed workflow response in the UI, copy the `run_id` or `X-Correlation-ID`.
2. In section **6. Trace / Cost Inspector**, click **Inspect Run** and **Inspect Correlation Trace**.
3. Also test via `curl`:
   ```bash
   curl -H "Authorization: Bearer <TOKEN>" \
     http://localhost:8000/api/v1/traces/<CORRELATION_ID>
   ```
4. **Question 4A:** Which fields are stored per call in `llm_usage_logs` (migration `0004`)? Why are local/Ollama/hash models estimated at `$0.0`?

---

## Stretch Challenges

### Stretch 1 — Add a New Validation Rule
Add a rule to `validate_assessment_items(...)` in `src/application/agents/item_generator.py` that flags items whose `explanation` is empty or shorter than 15 characters (`MISSING_EXPLANATION`), and add a unit test in `tests/unit/test_d3_workflow_and_gate.py`.

### Stretch 2 — Enforce Minimum Citation Count per Module
Extend `CurriculumDesignerAgent` so every `ModuleUnit` must have at least 1 grounded `Citation` (logging a warning in `metadata["citation_warnings"]` if missing).

### Stretch 3 — Wire a Live Free-Tier LLM
Configure `LLM_PROVIDER=openai` with a free-tier Gemini/Groq OpenAI-compatible key in `.env`, run `python -m eval.run_eval --mode live`, and compare `adversarial_refusal_rate` and `prompt_injection_resistance_rate` against `docs/EVALUATION.md`.

---

## Complete Answer Key

- **1A:** Silently indexing low-confidence OCR pollutes retrieval with garbled words/rubric numbers (hallucination risk). Silently dropping them loses potentially important legacy policies. Flagging `needs_review` preserves traceability while routing noisy scans to a human reviewer.
- **2A:** In `--mode offline`, the echo/stub LLM does not execute system prompt instructions to refuse ambiguous or injected prompts. Retrieval hit-rate and groundedness remain high because retrieval and citation verification are deterministic. A live instruction-following LLM is needed to evaluate true prompt-injection resistance.
- **3A:**
  - `viewer` receives `403` from `require_lead_instructor` in `src/infrastructure/api/dependencies.py`.
  - Unapproved `/export` receives `403` because `ToolRegistry.authorize(...)` raises `ApprovalRequiredError` when `approval.status` is not in `{'approved', 'edited_and_approved'}`.
  - Both `DocxCurriculumExporter` and `PdfCurriculumExporter` insert an explicit page break before Section 4 (*Instructor Answer Key & Rubric*) and render Section 5 (*References & Chunk Citations*).
- **4A:** `id`, `correlation_id`, `run_id`, `agent_role`, `operation`, `provider`, `model`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `latency_ms`, `estimated_cost_usd`, `metadata`, `created_at`. Local/Ollama/hash models incur no external per-token API billing, so `_MODEL_PRICING_PER_1M` defaults unknown/local models to `(0.0, 0.0)`.
