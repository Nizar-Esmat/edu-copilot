# STD-102: Cloud and DevOps Competency Framework (v2.0)

**Institution:** Nile Valley Technical Academy  
**Document Type:** Competency Framework  
**Track:** Cloud/DevOps  
**Version:** v2.0  
**Target Role:** Platform / DevOps Engineer  
**Level:** Foundation to Advanced  
**Credits:** Institutional Standard  
**Prerequisites:** STD-101  
**Primary Bloom's Focus:** Apply, Analyze, Evaluate, Create  
**Data Classification:** 100% Synthetic Curriculum Dataset (Zero Real PII)

## 1. Purpose and Scope

This competency framework defines the authoritative academic expectations for **STD-102 — Cloud and DevOps Competency Framework** within the Cloud/DevOps track at Nile Valley Technical Academy. It is designed to prepare learners for the target role of **Platform / DevOps Engineer** through structured competencies, explicit module learning outcomes, practical labs, and citation-grounded assessments. Instructors, curriculum designers, and automated agentic workflows (Standards Mapper, Curriculum Designer, and Item Generator) MUST reference version `v2.0` when aligning assessments or identifying competency gaps across cohorts.

Every requirement in this document follows constructive alignment: learning outcomes state observable behaviors using Bloom's taxonomy verbs, instructional modules build progressive mastery from foundational concepts to production-ready trade-offs, and assessment items verify those exact outcomes without ambiguity or hidden cues. Any export of derived curriculum outlines or assessment banks requires explicit Lead Instructor approval (`approve`, `reject`, or `edit-and-approve`).

## 2. Competency Matrix

| Competency ID | Observable Competency Statement | Bloom's Level | Status |
| --- | --- | --- | --- |
| `CD-C1` | Author reproducible container images and compose stacks | Apply | Required |
| `CD-C2` | Build automated CI pipelines with security scanning | Create | Required |
| `CD-C3` | Provision declarative cloud infrastructure with Terraform | Apply | Required |
| `CD-C4` | Diagnose cluster scheduling and networking faults | Analyze | Required |
| `CD-C5` | Define actionable SLOs and alert thresholds | Evaluate | Required |

Reviewers auditing a target role profile against this matrix should classify each competency as **Covered** (direct instructional hours and graded item present), **Partial** (introduced conceptually without independent assessment), or **Missing Gap** (absent from current syllabus version). Partial and missing items generate actionable recommendations prioritized by prerequisite dependencies and operational risk within real engineering teams.

## 3. Detailed Module Outline and Learning Outcomes

### 3.1 Module 1: Linux Process, Storage, and Networking Fundamentals

- **Module Code:** `STD-102-M01`
- **Aligned Competency:** `CD-C1`
- **Bloom's Level:** Apply
- **Estimated Duration:** 3h seminar + 4h guided lab

Module 1 develops deep practical fluency in **linux process, storage, and networking fundamentals** as it applies to the Platform / DevOps Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `STD-102-M01`, learners will be able to apply principles of linux process, storage, and networking fundamentals under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.2 Module 2: Container Isolation, Multi-Stage Builds, and Security

- **Module Code:** `STD-102-M02`
- **Aligned Competency:** `CD-C2`
- **Bloom's Level:** Analyze
- **Estimated Duration:** 2h seminar + 2h guided lab

Module 2 develops deep practical fluency in **container isolation, multi-stage builds, and security** as it applies to the Platform / DevOps Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `STD-102-M02`, learners will be able to analyze principles of container isolation, multi-stage builds, and security under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.3 Module 3: Continuous Integration and Supply-Chain Gates

- **Module Code:** `STD-102-M03`
- **Aligned Competency:** `CD-C3`
- **Bloom's Level:** Evaluate
- **Estimated Duration:** 3h seminar + 3h guided lab

Module 3 develops deep practical fluency in **continuous integration and supply-chain gates** as it applies to the Platform / DevOps Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `STD-102-M03`, learners will be able to evaluate principles of continuous integration and supply-chain gates under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.4 Module 4: Infrastructure as Code State and Drift Control

- **Module Code:** `STD-102-M04`
- **Aligned Competency:** `CD-C4`
- **Bloom's Level:** Create
- **Estimated Duration:** 2h seminar + 4h guided lab

Module 4 develops deep practical fluency in **infrastructure as code state and drift control** as it applies to the Platform / DevOps Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `STD-102-M04`, learners will be able to create principles of infrastructure as code state and drift control under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.5 Module 5: Kubernetes Scheduling, RBAC, and Network Policies

- **Module Code:** `STD-102-M05`
- **Aligned Competency:** `CD-C5`
- **Bloom's Level:** Apply
- **Estimated Duration:** 3h seminar + 2h guided lab

Module 5 develops deep practical fluency in **kubernetes scheduling, rbac, and network policies** as it applies to the Platform / DevOps Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `STD-102-M05`, learners will be able to apply principles of kubernetes scheduling, rbac, and network policies under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.6 Module 6: Service-Level Objectives and Error Budget Policy

- **Module Code:** `STD-102-M06`
- **Aligned Competency:** `CD-C1`
- **Bloom's Level:** Analyze
- **Estimated Duration:** 2h seminar + 3h guided lab

Module 6 develops deep practical fluency in **service-level objectives and error budget policy** as it applies to the Platform / DevOps Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `STD-102-M06`, learners will be able to analyze principles of service-level objectives and error budget policy under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.7 Module 7: Incident Command, Postmortems, and Runbooks

- **Module Code:** `STD-102-M07`
- **Aligned Competency:** `CD-C2`
- **Bloom's Level:** Evaluate
- **Estimated Duration:** 3h seminar + 4h guided lab

Module 7 develops deep practical fluency in **incident command, postmortems, and runbooks** as it applies to the Platform / DevOps Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `STD-102-M07`, learners will be able to evaluate principles of incident command, postmortems, and runbooks under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

### 3.8 Module 8: Secrets Management and Least-Privilege Access

- **Module Code:** `STD-102-M08`
- **Aligned Competency:** `CD-C3`
- **Bloom's Level:** Create
- **Estimated Duration:** 2h seminar + 2h guided lab

Module 8 develops deep practical fluency in **secrets management and least-privilege access** as it applies to the Platform / DevOps Engineer role. Learners begin by examining a realistic academy case study where naive implementations fail under growth, partial outages, or ambiguous requirements. During the seminar, instructors walk through canonical patterns, explicit trade-offs, and anti-patterns observed in technical reviews. During the guided lab, learners implement a small, testable artifact that satisfies deterministic acceptance criteria and documents key decisions in concise technical notes.

By completing `STD-102-M08`, learners will be able to create principles of secrets management and least-privilege access under realistic constraints, justify design choices using evidence from metrics or source specifications, and detect common defects during peer code review. Instructors must verify that at least one formative checkpoint and one summative assessment item trace directly back to this module's identifier.

## 4. Assessment Blueprint and Blueprint Weights

| Assessment Component | Weight | Primary Format | Aligned Bloom's Levels |
| --- | --- | --- | --- |
| Module Checkpoints (MCQ + Short Answer) | 25% | Scenario-based items | Understand, Apply |
| Guided Practical Labs | 35% | Repository submission + tests | Apply, Analyze |
| Design & Trade-Off Review | 20% | ADR + oral defense | Analyze, Evaluate |
| Capstone Integration Task | 20% | End-to-end deliverable | Evaluate, Create |

Passing requires a weighted total of at least **70%** overall and **60%** on the practical lab component to prevent purely theoretical memorization from masking implementation gaps. Automated assessment validation pipelines must reject duplicate stems, missing answer keys, missing chunk citations, or distractors that rely on obvious grammatical giveaways.

## 5. Sample MCQ Item Bank and Answer Key Guidance

### 5.1 Sample Item `STD-102-Q01`

**Prompt:** While working on a deliverable involving *container isolation, multi-stage builds, and security* for `STD-102`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `CD-C1`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `STD-102` (v2.0) and `CD-C1`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `STD-102:v2.0:module-2`

### 5.2 Sample Item `STD-102-Q02`

**Prompt:** While working on a deliverable involving *infrastructure as code state and drift control* for `STD-102`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `CD-C2`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `STD-102` (v2.0) and `CD-C2`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `STD-102:v2.0:module-4`

### 5.3 Sample Item `STD-102-Q03`

**Prompt:** While working on a deliverable involving *service-level objectives and error budget policy* for `STD-102`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `CD-C3`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `STD-102` (v2.0) and `CD-C3`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `STD-102:v2.0:module-6`

### 5.4 Sample Item `STD-102-Q04`

**Prompt:** While working on a deliverable involving *secrets management and least-privilege access* for `STD-102`, a junior engineer proposes skipping automated verification to accelerate delivery. Which response best aligns with Nile Valley Technical Academy standards for `CD-C4`?

- **A.** Merge immediately and postpone validation until learners report defects in production.
- **B.** Apply explicit verification gates, document trade-offs, and keep changes scoped to reversible increments.
- **C.** Disable static typing and remove boundary checks permanently to reduce code volume.
- **D.** Copy an unreviewed configuration from an unrelated track without checking version compatibility.

**Answer Key:** `B`  
**Rationale:** Option B enforces traceable quality controls consistent with `STD-102` (v2.0) and `CD-C4`. Options A, C, and D introduce avoidable regression risk, weaken architectural boundaries, or ignore version compatibility.  
**Citation Anchor:** `STD-102:v2.0:module-8`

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
| `v1.0` | Initial Baseline | First academy release of STD-102 | Curriculum Committee |
| `v2.0` | Current Active | Aligned outcomes, rubrics, and citation anchors | Lead Instructor (Role) |

All curriculum records in this repository are strictly synthetic and authored for the Nile Valley Technical Academy technical training benchmark. No real student, staff, or third-party personal data is included. Future revisions must increment the document version number, retain historical reference notes for auditability, and pass automated ingestion checks (including UTF-8 encoding verification and duplicate-chunk detection) before publication to the shared vector store.

## 8. Cross-References and Implementation Checklist

- Verify UTF-8 encoding (no BOM) prior to vector ingestion.
- Preserve `#`, `##`, and `###` heading hierarchy during chunking.
- Attach `document_id`, `code`, `version`, and `track` metadata to every chunk.
- Require human approval (`approve` / `reject` / `edit-and-approve`) before export.
- Include traceable chunk citation tables in all generated DOCX and PDF outputs.

*End of Document — STD-102 (v2.0) — Nile Valley Technical Academy*
