# DE-202: Batch ETL Pipelines and Workflow Orchestration (v1.2)

**Institution:** Nile Valley Technical Academy  
**Document Type:** Course Syllabus  
**Track:** Data Engineering  
**Version:** v1.2  
**Target Role:** Data Engineer  
**Level:** 200 - Intermediate  
**Credits:** 3  
**Prerequisites:** DE-201  
**Primary Bloom's Focus:** Apply, Analyze, Evaluate, Create  
**Data Classification:** 100% Synthetic Curriculum Dataset (Zero Real PII)

## 1. Purpose and Scope

This course syllabus defines the authoritative academic expectations for **DE-202 — Batch ETL Pipelines and Workflow Orchestration** within the Data Engineering track at Nile Valley Technical Academy. It is designed to prepare learners for the target role of **Data Engineer** through structured competencies, explicit module learning outcomes, practical labs, and citation-grounded assessments. Instructors, curriculum designers, and automated agentic workflows (Standards Mapper, Curriculum Designer, and Item Generator) MUST reference version `v1.2` when aligning assessments or identifying competency gaps across cohorts.

Every requirement in this document follows constructive alignment: learning outcomes state observable behaviors using Bloom's taxonomy verbs, instructional modules build progressive mastery from foundational concepts to production-ready trade-offs, and assessment items verify those exact outcomes without ambiguity or hidden cues. Any export of derived curriculum outlines or assessment banks requires explicit Lead Instructor approval (`approve`, `reject`, or `edit-and-approve`).

## 2. Competency Matrix

| Competency ID | Observable Competency Statement | Bloom's Level | Status |
| --- | --- | --- | --- |
| `DE-202-L1` | Author idempotent DAG tasks supporting safe backfills | Create | Required |
| `DE-202-L2` | Implement medallion staging layers with clear SLAs | Apply | Required |
| `DE-202-L3` | Diagnose skew, retries, and watermark drift | Analyze | Required |
| `DE-202-L4` | Evaluate orchestration retry and alerting rules | Evaluate | Required |

Reviewers auditing a target role profile against this matrix should classify each competency as **Covered** (direct instructional hours and graded item present), **Partial** (introduced conceptually without independent assessment), or **Missing Gap** (absent from current syllabus version). Partial and missing items generate actionable recommendations prioritized by prerequisite dependencies and operational risk within real engineering teams.

## 3. Detailed Module Outline and Learning Outcomes

### 3.1 Module 1: Directed Acyclic Graphs (DAGs) and Task Dependencies

- **Module Code:** `DE-202-M01`
- **Aligned Competency:** `DE-202-L1`
- **Bloom's Level:** Apply
- **Estimated Duration:** 3h seminar + 4h guided lab

Module 1 develops deep practical fluency in **directed acyclic graphs (dags) and task dependencies** as it applies to the Data Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-202-M01`, learners will be able to apply principles of directed acyclic graphs (dags) and task dependencies under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.2 Module 2: Idempotency, Atomic Swaps, and Safe Re-Runs

- **Module Code:** `DE-202-M02`
- **Aligned Competency:** `DE-202-L2`
- **Bloom's Level:** Analyze
- **Estimated Duration:** 2h seminar + 2h guided lab

Module 2 develops deep practical fluency in **idempotency, atomic swaps, and safe re-runs** as it applies to the Data Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-202-M02`, learners will be able to analyze principles of idempotency, atomic swaps, and safe re-runs under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.3 Module 3: Backfill Windows and Catchup Policies

- **Module Code:** `DE-202-M03`
- **Aligned Competency:** `DE-202-L3`
- **Bloom's Level:** Evaluate
- **Estimated Duration:** 3h seminar + 3h guided lab

Module 3 develops deep practical fluency in **backfill windows and catchup policies** as it applies to the Data Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-202-M03`, learners will be able to evaluate principles of backfill windows and catchup policies under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.4 Module 4: SLA Monitoring, Failure Alerts, and Dead-Letter Storage

- **Module Code:** `DE-202-M04`
- **Aligned Competency:** `DE-202-L4`
- **Bloom's Level:** Create
- **Estimated Duration:** 2h seminar + 4h guided lab

Module 4 develops deep practical fluency in **sla monitoring, failure alerts, and dead-letter storage** as it applies to the Data Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-202-M04`, learners will be able to create principles of sla monitoring, failure alerts, and dead-letter storage under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.5 Module 5: Bronze, Silver, and Gold Medallion Architecture

- **Module Code:** `DE-202-M05`
- **Aligned Competency:** `DE-202-L1`
- **Bloom's Level:** Apply
- **Estimated Duration:** 3h seminar + 2h guided lab

Module 5 develops deep practical fluency in **bronze, silver, and gold medallion architecture** as it applies to the Data Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-202-M05`, learners will be able to apply principles of bronze, silver, and gold medallion architecture under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.6 Module 6: Incremental Extraction Using Watermarks and CDC

- **Module Code:** `DE-202-M06`
- **Aligned Competency:** `DE-202-L2`
- **Bloom's Level:** Analyze
- **Estimated Duration:** 2h seminar + 3h guided lab

Module 6 develops deep practical fluency in **incremental extraction using watermarks and cdc** as it applies to the Data Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-202-M06`, learners will be able to analyze principles of incremental extraction using watermarks and cdc under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.7 Module 7: Resource Pools, Concurrency Caps, and Backpressure

- **Module Code:** `DE-202-M07`
- **Aligned Competency:** `DE-202-L3`
- **Bloom's Level:** Evaluate
- **Estimated Duration:** 3h seminar + 4h guided lab

Module 7 develops deep practical fluency in **resource pools, concurrency caps, and backpressure** as it applies to the Data Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-202-M07`, learners will be able to evaluate principles of resource pools, concurrency caps, and backpressure under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.8 Module 8: Testing DAG Integrity and Transformation Contracts

- **Module Code:** `DE-202-M08`
- **Aligned Competency:** `DE-202-L4`
- **Bloom's Level:** Create
- **Estimated Duration:** 2h seminar + 2h guided lab

Module 8 develops deep practical fluency in **testing dag integrity and transformation contracts** as it applies to the Data Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `DE-202-M08`, learners will be able to create principles of testing dag integrity and transformation contracts under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

## 4. Assessment Blueprint and Blueprint Weights

| Assessment Component | Weight | Primary Format | Aligned Bloom's Levels |
| --- | --- | --- | --- |
| Module Checkpoints (MCQ + Short Answer) | 25% | Scenario-based items | Understand, Apply |
| Guided Practical Labs | 35% | Repository submission + tests | Apply, Analyze |
| Design & Trade-Off Review | 20% | ADR + oral defense | Analyze, Evaluate |
| Capstone Integration Task | 20% | End-to-end deliverable | Evaluate, Create |

Passing requires a weighted total of at least **70%** overall and **60%** on the practical lab component to prevent purely theoretical memorization from masking implementation gaps. Automated assessment validation pipelines must reject duplicate stems, missing answer keys, missing chunk citations, or distractors that rely on obvious grammatical giveaways.

## 5. Sample MCQ Item Bank and Answer Key Guidance

### 5.1 Sample Item `DE-202-Q01`

**Prompt:** While working on a deliverable involving *idempotency, atomic swaps, and safe re-runs* for `DE-202`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `DE-202-L1`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `DE-202` (v1.2) and `DE-202-L1`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `DE-202:v1.2:module-2`

### 5.2 Sample Item `DE-202-Q02`

**Prompt:** While working on a deliverable involving *sla monitoring, failure alerts, and dead-letter storage* for `DE-202`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `DE-202-L2`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `DE-202` (v1.2) and `DE-202-L2`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `DE-202:v1.2:module-4`

### 5.3 Sample Item `DE-202-Q03`

**Prompt:** While working on a deliverable involving *incremental extraction using watermarks and cdc* for `DE-202`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `DE-202-L3`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `DE-202` (v1.2) and `DE-202-L3`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `DE-202:v1.2:module-6`

### 5.4 Sample Item `DE-202-Q04`

**Prompt:** While working on a deliverable involving *testing dag integrity and transformation contracts* for `DE-202`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `DE-202-L4`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `DE-202` (v1.2) and `DE-202-L4`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `DE-202:v1.2:module-8`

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
| `v1.0` | Initial Baseline | First academy release of DE-202 | Curriculum Committee |
| `v1.2` | Current Active | Aligned outcomes, rubrics, and citation anchors | Lead Instructor (Role) |

All curriculum records in this repository are strictly synthetic and authored for the Nile Valley Technical Academy technical training benchmark. No real student, staff, or third-party personal data is included. Future revisions must increment the document version number, retain historical reference notes for auditability, and pass automated ingestion checks (including UTF-8 encoding verification and duplicate-chunk detection) before publication to the shared vector store.

## 8. Cross-References and Implementation Checklist

- Verify UTF-8 encoding (no BOM) prior to vector ingestion.
- Preserve `#`, `##`, and `###` heading hierarchy during chunking.
- Attach `document_id`, `code`, `version`, and `track` metadata to every chunk.
- Require human approval (`approve` / `reject` / `edit-and-approve`) before export.
- Include traceable chunk citation tables in all generated DOCX and PDF outputs.

*End of Document — DE-202 (v1.2) — Nile Valley Technical Academy*
