# ADR-002: Chunking and Hybrid Retrieval Strategy

- **Status:** Accepted
- **Date:** 2026-12-20
- **Decision Makers:** Nizar Esmat
- **Related Documents:** [ADR-001](001-clean-architecture-and-fastapi.md), [BRD](../BRD.md) (`BR-03`, `BR-04`, `BR-05`)

## Context

`edu-copilot` indexes a heterogeneous D3 curriculum corpus for **Nile Valley
Technical Academy** (`data/corpus/`), consisting of:

- 28 structured Markdown documents (`data/corpus/md/`) with `#`, `##`, and `###`
  headings, competency matrices, Bloom's taxonomy rubrics, course codes
  (e.g., `SE-301`, `CD-302`, `DE-401`), and version tags (`v1.0`–`v2.1`).
- 4 image-only scanned PDFs (`data/corpus/scanned_pdfs/`) processed via OCR
  with per-page confidence scores (T6 twist).

Downstream agents (`Standards Mapper`, `Curriculum Designer`, and `Item Generator`)
depend on high-precision retrieval so every competency gap, module outline, and
MCQ answer key cites exact source chunks—and refuses cleanly when the corpus
lacks sufficient evidence.

## Decision

### 1. Structure-Aware Section Chunking

We adopt **structure-aware section chunking** implemented behind the domain
`Chunk` model (`src/domain/models.py`):

- **Split boundaries:** Split primarily on Markdown/document heading boundaries
  (`#`, `##`, `###`) and keep rubric/competency Markdown tables intact within a
  single chunk whenever they fit within the token budget.
- **Target size & overlap:** Target **`~450` tokens per chunk** with a
  **`60`-token overlap** when a long section must be split across multiple chunks
  (oversized tables split strictly on row boundaries with the table header row
  repeated on continuation chunks).
- **Mandatory preserved metadata** on every chunk:
  - `doc_id` (UUID linking to parent `Document`)
  - `source_file` (relative corpus filename)
  - `section_title` (nearest heading path / section label)
  - `page_number` (1-indexed physical page for PDFs/OCR, or `None`/estimated for Markdown)
  - `course_code` (e.g., `SE-301`, `CD-201`, `QA-102`)
  - `doc_version` (e.g., `v1.0`, `v2.1`)
- **OCR provenance (T6):** Chunks sourced from scanned PDFs additionally carry
  `ocr_confidence` and `low_confidence` (`< 0.80`) flags so reviewers and
  downstream prompts can surface uncertainty explicitly.

### 2. Hybrid Retrieval with Reciprocal Rank Fusion (RRF)

We combine dense semantic search and lexical keyword search inside PostgreSQL
(keeping operational complexity minimal with our existing `pgvector/pgvector:pg16`
service from ADR-001):

1. **Dense retrieval:** `pgvector` cosine similarity over chunk embeddings.
2. **Keyword (lexical) retrieval:** PostgreSQL full-text search using `tsvector`
   and `ts_rank_cd` (GIN-indexed) over chunk content, headings, and metadata.
3. **Rank fusion:** Merge dense and lexical candidate lists using **Reciprocal
   Rank Fusion (RRF)** with smoothing constant **`k = 60`**:

   $$\text{RRF}(d) = \sum_{r \in \{\text{dense}, \text{lexical}\}} \frac{1}{60 + \text{rank}_r(d)}$$

4. **Metadata filtering:** Support pre-filtering/scoping by `course_code` and
   `doc_version` (defaulting to the latest active version when unspecified) to
   prevent cross-version drift (e.g., mixing `SE-301 v1.0` with `v2.1`).
5. **Minimum evidence threshold & explicit refusal:** Enforce a configurable
   minimum evidence threshold on retrieval scores prior to answer generation.
   When no candidates pass the threshold, the pipeline MUST return:

   > **"Not enough information in the corpus."**

   with zero invented citations.

## Consequences

### Positive
- Rubric tables, MCQ stems/options, and learning-outcome mappings remain intact
  and interpretable for both agents and human reviewers.
- Exact identifiers (`SE-301`, `DE-C4`, `v2.1`, Bloom's taxonomy verbs) match
  reliably via `tsvector`/`ts_rank_cd` while semantic paraphrases match via
  `pgvector`.
- Single-database hybrid retrieval avoids operating a separate search cluster
  (e.g., Elasticsearch/OpenSearch) during early development.
- Low-evidence refusal prevents hallucinated curriculum guidance or fabricated
  answer keys.

### Trade-offs
- Heading- and table-aware splitting is more complex to implement and unit-test
  than a naive character-count splitter.
- Dual-signal scoring (RRF + minimum evidence threshold) requires calibration
  against the golden-set evaluation suite (`BR-06`) to avoid over-refusal or
  under-refusal.

## Alternatives Considered & Rejected

1. **Fixed-size character chunking:**
   - *Rejected* because arbitrary character cuts split rubric tables mid-row,
     separate MCQ stems from answer keys, and sever learning-outcome-to-competency
     mappings, degrading both retrieval quality and citation clarity.
2. **Dense-only vector retrieval:**
   - *Rejected* because pure embedding similarity frequently under-ranks exact
     alphanumeric tokens such as course codes (`SE-301`, `CD-302`), competency IDs
     (`SE-C3`), version numbers (`v2.1`), and specific Bloom's taxonomy verbs
     (`Evaluate` vs `Analyze`).
3. **Separate dedicated search engine (e.g., OpenSearch) for lexical search:**
   - *Rejected* for the current scope because PostgreSQL `tsvector` + `pgvector`
     covers the ~200+ page synthetic corpus within one ACID store and keeps
     Docker Compose deployment simple.
