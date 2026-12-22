# Common Trainee Mistakes — 1-Page Quick Reference

Five predictable misconceptions when building agentic RAG systems, and how to correct each
using `edu-copilot` as the concrete reference implementation.

---

### 1. Trusting Cosine Similarity Alone Without a Refusal Threshold
- **Mistake:** Always passing the top-k vector results to the LLM, even when the query is out-of-corpus (*"What is the cafeteria menu?"*). Top-k always returns *something* — forcing the LLM to hallucinate.
- **How to Correct:** Combine dense similarity with lexical search (`pgvector` + `tsvector` RRF) and enforce a **pre-LLM refusal threshold** (`RAG_MIN_EVIDENCE_SCORE=0.015` in `src/application/rag_qa.py`). If evidence is too weak, refuse immediately with `"Not enough information in the corpus."`.

### 2. Letting Agents Call Write/Export Tools Before Human Approval
- **Mistake:** Adding `"Only export after the instructor approves"` inside the system prompt and assuming the LLM will obey.
- **How to Correct:** Prompt instructions are **not** security boundaries. Enforce approval **structurally in code and persistence**: mark `export_curriculum_package` as `side_effecting=True` / `requires_approval=True` in `ToolRegistry` (`src/application/tool_registry.py`) and block execution with `ApprovalRequiredError` unless a matching `approved` or `edited_and_approved` row exists in `approval_requests`.

### 3. Ignoring OCR Confidence Noise on Scanned PDFs
- **Mistake:** Running OCR on scanned documents and indexing every character blindly — turning `80%` into `80S` or corrupting rubric point values inside vector chunks.
- **How to Correct:** Compute **word-weighted per-page OCR confidence** (`src/infrastructure/ocr/processor.py`), persist it on each chunk (`ocr_confidence`), flag pages below `OCR_CONFIDENCE_THRESHOLD` (`0.75`) as `needs_review`, and expose `min_ocr_confidence` as a retrieval filter.

### 4. Importing LLM, DB, or HTTP SDKs Inside Domain / Application Logic
- **Mistake:** Calling `openai.ChatCompletion`, `sqlalchemy.Session`, or `fastapi.HTTPException` directly inside agent classes. Result: untestable code coupled to one vendor.
- **How to Correct:** Follow **Clean Architecture** ([ADR-001](../docs/adr/001-clean-architecture-and-fastapi.md)): define pure Python dataclasses and `Protocol` ports in `src/domain/`, write agents/orchestrators strictly against ports in `src/application/`, and wire concrete adapters in `create_app()` (`src/infrastructure/api/main.py`).

### 5. Treating Retrieved Chunks as Trusted System Instructions
- **Mistake:** Concatenating raw chunk text directly into the prompt alongside system instructions — opening the door to **indirect prompt injection** embedded in uploaded PDFs.
- **How to Correct:** Isolate every chunk inside `<retrieved_context>...</retrieved_context>` tags, escape any embedded closing tags (`</retrieved_context>`, `</chunk>`), explicitly instruct the model to treat retrieved content strictly as untrusted data, validate all emitted citation UUIDs against actual retrieved chunks, and test with adversarial cases (`eval/golden_set.json`).
