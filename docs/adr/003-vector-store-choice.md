# ADR-003: Vector Store Selection (PostgreSQL 16 + pgvector + tsvector)

- **Status:** Accepted
- **Date:** 2026-12-21
- **Decision Makers:** Nizar Esmat
- **Related Documents:** [ADR-001](001-clean-architecture-and-fastapi.md), [ADR-002](002-chunking-and-retrieval-strategy.md), [BRD](../BRD.md)

## Context

`edu-copilot` requires durable storage and low-latency hybrid retrieval (dense semantic
similarity + exact keyword matching for course codes such as `SE-301`, competency IDs,
version tags, and Bloom's taxonomy verbs) over our D3 curriculum corpus and T6 OCR'd PDFs.

At the same time, the platform must persist:
- Source `documents` and ingestion status (`pending`, `indexed`, `failed`, `needs_review`)
- Embedded `chunks` with provenance metadata and OCR confidence scores
- Future agent run traces, citations, and human-in-the-loop approval gates

We evaluated using **PostgreSQL 16 with `pgvector` and native `tsvector`** against
introducing a standalone vector database (**Qdrant**, **Chroma**, or **Pinecone**).

## Decision

We select **PostgreSQL 16 (`pgvector/pgvector:pg16`) + `pgvector` (HNSW cosine index)
+ native `tsvector` (GIN index)** as the single primary datastore for both relational
application state and hybrid vector/keyword retrieval.

The implementation lives strictly behind the domain `VectorStore` port
(`src/domain/ports.py`) in `src/infrastructure/persistence/hybrid_vector_store.py`, so
`src/domain/` and `src/application/` remain completely decoupled from PostgreSQL and
SQLAlchemy.

## Rationale

### 1. Single Transactional ACID Store
- `documents`, `chunks`, hybrid dense+keyword RRF queries, agent run traces, and human
  approval gates live in one ACID database.
- `ON DELETE CASCADE` foreign keys guarantee referential integrity between documents
  and chunks without application-side orphan cleanup jobs.
- Metadata filtering (`course_code`, `doc_version`, `min_ocr_confidence`) executes via
  standard SQL `JOIN`s and bound parameters inside the same query plan as vector and
  full-text ranking.

### 2. Zero Cross-Service Sync Bugs During Idempotent Re-Ingestion
- Re-ingesting a modified document executes `UPSERT documents`, `DELETE chunks`, and
  bulk `INSERT chunks` inside a **single database transaction**.
- If embedding or insertion fails partway through, PostgreSQL rolls back atomically so
  the previously indexed version remains intact — eliminating dual-write drift and split-brain
  state between a relational DB and an external vector store.

### 3. Operational Simplicity for Local & Instructor Evaluation
- A single `docker compose up` brings up the API and `pgvector/pgvector:pg16` with no
  additional vector-DB container, cloud account, external API key, or network egress.
- Backup, restore, migrations (`alembic upgrade head`), and CI debugging all operate on
  one well-understood system.

## Scaling Limits & Migration Triggers

With `pgvector` HNSW indexing (`m = 16`, `ef_construction = 64`, `vector_cosine_ops`)
and GIN-indexed `tsvector` columns, PostgreSQL 16 comfortably handles:
- **Current scope:** ~32 documents / ~200+ pages (~1,000–2,000 chunks) with sub-10ms
  retrieval latency.
- **Practical single-node ceiling:** up to **~1M chunks** (384–1536 dims) with proper
  memory sizing (`shared_buffers`, `maintenance_work_mem`) and HNSW tuning.

We would reconsider migrating the retrieval adapter behind `VectorStore` to a dedicated
vector/search cluster (e.g., Qdrant or OpenSearch) only if **one or more** of these
triggers are hit:
1. Corpus size exceeds **~1M+ chunks** or index build/memory footprint pressures OLTP
   workloads on the primary PostgreSQL node.
2. Sustained retrieval p95 latency exceeds **150 ms** under target concurrency after
   read-replica and HNSW parameter tuning.
3. Multi-region active-active replication or specialized ANN quantization/sharding is
   required independently of relational state.

## Alternatives Considered & Rejected

| Option | Why Not Selected Now |
| --- | --- |
| **Qdrant** | Strong standalone ANN engine, but adds a second stateful service to Docker Compose, requires dual-write synchronization during idempotent re-ingestion, and still needs a relational store for approvals/audit logs. |
| **Chroma** | Convenient for local prototypes, but weaker ACID transactional guarantees alongside relational tables and fewer mature operational/backup workflows than PostgreSQL 16. |
| **Pinecone** | Managed SaaS introduces external cloud dependency, API keys, network latency, cost, and vendor lock-in incompatible with offline local/instructor evaluation via `docker compose up`. |

## Consequences

### Positive
- Atomic, consistent idempotent ingestion and relational metadata filtering.
- Minimal infrastructure footprint and zero extra credentials for evaluators.
- Clean migration path preserved via the domain `VectorStore` / `HybridSearchPort` ports.

### Trade-offs
- Heavy bulk HNSW index builds compete with OLTP memory/CPU on a single PostgreSQL node.
- Large-scale multi-tenant vector sharding is less turnkey than purpose-built distributed
  vector engines.
