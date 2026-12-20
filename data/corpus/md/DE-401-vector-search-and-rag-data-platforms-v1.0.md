# DE-401: Vector Search and Retrieval-Augmented Data Platforms (v1.0)

**Institution:** Nile Valley Technical Academy  
**Document Type:** Course Syllabus  
**Track:** Data Engineering  
**Version:** v1.0  
**Target Role:** AI Data Platform Engineer  
**Level:** 400 - Advanced  
**Credits:** 4  
**Prerequisites:** DE-302, SE-301  
**Primary Bloom's Focus:** Analyze, Evaluate, Create  
**Data Classification:** 100% Synthetic Curriculum Dataset (Zero Real PII)

## 1. Purpose and Scope

This course syllabus defines the authoritative academic expectations for **DE-401 — Vector Search and Retrieval-Augmented Data Platforms** within the Data Engineering track at Nile Valley Technical Academy. It is designed to prepare learners for the target role of **AI Data Platform Engineer** through structured competencies, explicit module learning outcomes, practical labs, and citation-grounded assessments. Instructors, curriculum designers, and automated agentic workflows (Standards Mapper, Curriculum Designer, and Item Generator) MUST reference version `v1.0` when aligning assessments or identifying competency gaps across cohorts.

Every requirement in this document follows constructive alignment: learning outcomes state observable behaviors using Bloom's taxonomy verbs, instructional modules build progressive mastery from foundational concepts to production-ready trade-offs, and assessment items verify those exact outcomes without ambiguity or hidden cues. Any export of derived curriculum outlines or assessment banks requires explicit Lead Instructor approval (`approve`, `reject`, or `edit-and-approve`).

## 2. Competency Matrix

| Competency ID | Observable Competency Statement | Bloom's Level | Status |
| --- | --- | --- | --- |
| `DE-401-L1` | Build OCR-aware ingestion pipelines with confidence flags | Create | Required |
| `DE-401-L2` | Design heading-preserving chunking with provenance | Create | Required |
| `DE-401-L3` | Tune pgvector retrieval for latency and recall | Analyze | Required |
| `DE-401-L4` | Evaluate RAG pipelines using golden benchmark sets | Evaluate | Required |

Reviewers auditing a target role profile against this matrix should classify each competency as **Covered** (direct instructional hours and graded item present), **Partial** (introduced conceptually without independent assessment), or **Missing Gap** (absent from current syllabus version). Partial and missing items generate actionable recommendations prioritized by prerequisite dependencies and operational risk within real engineering teams.

## 3. Detailed Module Outline and Learning Outcomes

### 3.1 Module 1: Document Ingestion, Normalization, and OCR Pipelines

- **Module Code:** `DE-401-M01`
- **Aligned Competency:** `DE-401-L1`
- **Bloom's Level:** Analyze
- **Estimated Duration:** 3h seminar + 4h guided lab

Module 1 develops deep practical fluency in **document ingestion, normalization, and ocr pipelines** as it applies to the AI Data Platform Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-401-M01`, learners will be able to analyze principles of document ingestion, normalization, and ocr pipelines under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.2 Module 2: Confidence Scoring and Low-Confidence Flagging for OCR

- **Module Code:** `DE-401-M02`
- **Aligned Competency:** `DE-401-L2`
- **Bloom's Level:** Evaluate
- **Estimated Duration:** 2h seminar + 2h guided lab

Module 2 develops deep practical fluency in **confidence scoring and low-confidence flagging for ocr** as it applies to the AI Data Platform Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-401-M02`, learners will be able to evaluate principles of confidence scoring and low-confidence flagging for ocr under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.3 Module 3: Heading-Aware Chunking, Overlap, and Token Budgets

- **Module Code:** `DE-401-M03`
- **Aligned Competency:** `DE-401-L3`
- **Bloom's Level:** Create
- **Estimated Duration:** 3h seminar + 3h guided lab

Module 3 develops deep practical fluency in **heading-aware chunking, overlap, and token budgets** as it applies to the AI Data Platform Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-401-M03`, learners will be able to create principles of heading-aware chunking, overlap, and token budgets under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.4 Module 4: Embedding Generation, Batching, and Dimension Versioning

- **Module Code:** `DE-401-M04`
- **Aligned Competency:** `DE-401-L4`
- **Bloom's Level:** Analyze
- **Estimated Duration:** 2h seminar + 4h guided lab

Module 4 develops deep practical fluency in **embedding generation, batching, and dimension versioning** as it applies to the AI Data Platform Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-401-M04`, learners will be able to analyze principles of embedding generation, batching, and dimension versioning under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.5 Module 5: pgvector Indexing (HNSW vs IVFFlat) and Recall Tuning

- **Module Code:** `DE-401-M05`
- **Aligned Competency:** `DE-401-L1`
- **Bloom's Level:** Evaluate
- **Estimated Duration:** 3h seminar + 2h guided lab

Module 5 develops deep practical fluency in **pgvector indexing (hnsw vs ivfflat) and recall tuning** as it applies to the AI Data Platform Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-401-M05`, learners will be able to evaluate principles of pgvector indexing (hnsw vs ivfflat) and recall tuning under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.6 Module 6: Hybrid Lexical + Dense Retrieval and Reranking

- **Module Code:** `DE-401-M06`
- **Aligned Competency:** `DE-401-L2`
- **Bloom's Level:** Create
- **Estimated Duration:** 2h seminar + 3h guided lab

Module 6 develops deep practical fluency in **hybrid lexical + dense retrieval and reranking** as it applies to the AI Data Platform Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-401-M06`, learners will be able to create principles of hybrid lexical + dense retrieval and reranking under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.7 Module 7: Citation Grounding and Traceable Chunk Provenance

- **Module Code:** `DE-401-M07`
- **Aligned Competency:** `DE-401-L3`
- **Bloom's Level:** Analyze
- **Estimated Duration:** 3h seminar + 4h guided lab

Module 7 develops deep practical fluency in **citation grounding and traceable chunk provenance** as it applies to the AI Data Platform Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-401-M07`, learners will be able to analyze principles of citation grounding and traceable chunk provenance under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.8 Module 8: Evaluation Metrics: Recall@K, MRR, and Groundedness

- **Module Code:** `DE-401-M08`
- **Aligned Competency:** `DE-401-L4`
- **Bloom's Level:** Evaluate
- **Estimated Duration:** 2h seminar + 2h guided lab

Module 8 develops deep practical fluency in **evaluation metrics: recall@k, mrr, and groundedness** as it applies to the AI Data Platform Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-401-M08`, learners will be able to evaluate principles of evaluation metrics: recall@k, mrr, and groundedness under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

## 4. Assessment Blueprint and Blueprint Weights

| Assessment Component | Weight | Primary Format | Aligned Bloom's Levels |
| --- | --- | --- | --- |
| Module Checkpoints (MCQ + Short Answer) | 25% | Scenario-based items | Understand, Apply |
| Guided Practical Labs | 35% | Repository submission + tests | Apply, Analyze |
| Design & Trade-Off Review | 20% | ADR + oral defense | Analyze, Evaluate |
| Capstone Integration Task | 20% | End-to-end deliverable | Evaluate, Create |

Passing requires a weighted total of at least **70%** overall and **60%** on the practical lab component to prevent purely theoretical memorization from masking implementation gaps. Automated assessment validation pipelines must reject duplicate stems, missing answer keys, missing chunk citations, or distractors that rely on obvious grammatical giveaways.

## 5. Sample MCQ Item Bank and Answer Key Guidance

### 5.1 Sample Item `DE-401-Q01`

**Prompt:** While working on a deliverable involving *confidence scoring and low-confidence flagging for ocr* for `DE-401`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `DE-401-L1`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `DE-401` (v1.0) and `DE-401-L1`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `DE-401:v1.0:module-2`

### 5.2 Sample Item `DE-401-Q02`

**Prompt:** While working on a deliverable involving *embedding generation, batching, and dimension versioning* for `DE-401`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `DE-401-L2`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `DE-401` (v1.0) and `DE-401-L2`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `DE-401:v1.0:module-4`

### 5.3 Sample Item `DE-401-Q03`

**Prompt:** While working on a deliverable involving *hybrid lexical + dense retrieval and reranking* for `DE-401`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `DE-401-L3`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `DE-401` (v1.0) and `DE-401-L3`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `DE-401:v1.0:module-6`

### 5.4 Sample Item `DE-401-Q04`

**Prompt:** While working on a deliverable involving *evaluation metrics: recall@k, mrr, and groundedness* for `DE-401`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `DE-401-L4`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `DE-401` (v1.0) and `DE-401-L4`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `DE-401:v1.0:module-8`

## 6. Grading Rubric Summary

| Criterion | Exemplary (90-100%) | Proficient (75-89%) | Developing (55-74%) | Unsatisfactory (<55%) |
| --- | --- | --- | --- | --- |
| Technical Accuracy | Complete, edge cases handled | Minor non-critical gaps | Partial logic errors | Fails core requirement |
| Architecture & Hygiene | Clean layer boundaries, typed | Mostly clean, small coupling | Mixed concerns present | Severe boundary violations |
| Testing & Evidence | Deterministic automated suite | Core paths tested | Minimal smoke checks | No verifiable tests |
| Documentation & Citations | Clear rationale and exact refs | Adequate notes | Sparse explanations | Missing or fabricated refs |

When grading capstone submissions, assessors must document one concrete strength, one highest-priority improvement item, and exact line or section references so learners receive actionable feedback. Any moderation disagreement exceeding 10 percentage points between two instructors triggers a third-reviewer calibration meeting within five working days.

## 7. Governance, Version History, and Review Notes

| Version | Release Stage | Summary of Changes | Approved By |
| --- | --- | --- | --- |
| `v1.0` | Initial Baseline | First academy release of DE-401 | Curriculum Committee |
| `v1.0` | Current Active | Aligned outcomes, rubrics, and citation anchors | Lead Instructor (Role) |

All curriculum records in this repository are strictly synthetic and authored for the Nile Valley Technical Academy technical training benchmark. No real student, staff, or third-party personal data is included. Future revisions must increment the document version number, retain historical reference notes for auditability, and pass automated ingestion checks (including UTF-8 encoding verification and duplicate-chunk detection) before publication to the shared vector store.

## 8. Cross-References and Implementation Checklist

- Verify UTF-8 encoding (no BOM) prior to vector ingestion.
- Preserve `#`, `##`, and `###` heading hierarchy during chunking.
- Attach `document_id`, `code`, `version`, and `track` metadata to every chunk.
- Require human approval (`approve` / `reject` / `edit-and-approve`) before export.
- Include traceable chunk citation tables in all generated DOCX and PDF outputs.

*End of Document — DE-401 (v1.0) — Nile Valley Technical Academy*
