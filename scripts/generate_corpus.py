"""Generate a synthetic 32-document curriculum corpus for Nile Valley Technical Academy.

Produces:
- 28 multi-page Markdown documents in data/corpus/md/
- 4 multi-page image-only (scanned) PDFs in data/corpus/scanned_pdfs/
  with no embedded text layer (for T6 OCR confidence testing).

Strictly synthetic content: zero real personal data.
"""

from __future__ import annotations

import math
import random
import textwrap
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

INSTITUTION = "Nile Valley Technical Academy"
WORDS_PER_PAGE = 450
BASE_DIR = Path(__file__).resolve().parent.parent
MD_DIR = BASE_DIR / "data" / "corpus" / "md"
PDF_DIR = BASE_DIR / "data" / "corpus" / "scanned_pdfs"


@dataclass(frozen=True)
class MarkdownDocSpec:
    code: str
    slug: str
    title: str
    track: str
    doc_type: str
    version: str
    target_role: str
    level: str
    credits: int
    prerequisites: tuple[str, ...]
    topics: tuple[str, ...]
    competencies: tuple[tuple[str, str, str], ...]
    bloom_focus: tuple[str, ...]


@dataclass(frozen=True)
class ScannedPdfSpec:
    filename: str
    code: str
    title: str
    version: str
    track: str
    pages: tuple[tuple[str, tuple[str, ...], bool], ...]  # (heading, lines, simulate_low_conf)


MD_SPECS: tuple[MarkdownDocSpec, ...] = (
    # --- Competency Frameworks (4) ---
    MarkdownDocSpec(
        code="STD-101",
        slug="software-engineering-competency-framework",
        title="Software Engineering Competency Framework",
        track="Software Engineering",
        doc_type="Competency Framework",
        version="v2.1",
        target_role="Backend Software Engineer",
        level="Foundation to Advanced",
        credits=0,
        prerequisites=("None",),
        topics=(
            "Core Algorithmic Thinking and Complexity Analysis",
            "Object-Oriented Modeling and Design Patterns",
            "Clean Architecture and Dependency Inversion",
            "Relational Schema Design and Transaction Safety",
            "HTTP API Contract Design and Versioning",
            "Automated Testing Pyramids and Code Quality",
            "Distributed Systems Reliability and Observability",
            "Secure Coding Practices and Threat Modeling",
        ),
        competencies=(
            ("SE-C1", "Implement modular, typed Python services", "Apply"),
            ("SE-C2", "Design REST APIs with explicit error contracts", "Analyze"),
            ("SE-C3", "Enforce Clean Architecture layer boundaries", "Evaluate"),
            ("SE-C4", "Construct unit and integration test suites", "Create"),
            ("SE-C5", "Diagnose latency, concurrency, and failure paths", "Analyze"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="STD-102",
        slug="cloud-devops-competency-framework",
        title="Cloud and DevOps Competency Framework",
        track="Cloud/DevOps",
        doc_type="Competency Framework",
        version="v2.0",
        target_role="Platform / DevOps Engineer",
        level="Foundation to Advanced",
        credits=0,
        prerequisites=("STD-101",),
        topics=(
            "Linux Process, Storage, and Networking Fundamentals",
            "Container Isolation, Multi-Stage Builds, and Security",
            "Continuous Integration and Supply-Chain Gates",
            "Infrastructure as Code State and Drift Control",
            "Kubernetes Scheduling, RBAC, and Network Policies",
            "Service-Level Objectives and Error Budget Policy",
            "Incident Command, Postmortems, and Runbooks",
            "Secrets Management and Least-Privilege Access",
        ),
        competencies=(
            ("CD-C1", "Author reproducible container images and compose stacks", "Apply"),
            ("CD-C2", "Build automated CI pipelines with security scanning", "Create"),
            ("CD-C3", "Provision declarative cloud infrastructure with Terraform", "Apply"),
            ("CD-C4", "Diagnose cluster scheduling and networking faults", "Analyze"),
            ("CD-C5", "Define actionable SLOs and alert thresholds", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="STD-103",
        slug="data-engineering-competency-framework",
        title="Data Engineering Competency Framework",
        track="Data Engineering",
        doc_type="Competency Framework",
        version="v1.3",
        target_role="Associate Data Engineer",
        level="Foundation to Advanced",
        credits=0,
        prerequisites=("STD-101",),
        topics=(
            "Batch and Streaming Data Pipeline Patterns",
            "Dimensional Modeling and Slowly Changing Dimensions",
            "Idempotent ETL, Backfills, and Schema Evolution",
            "Event-Driven Ingestion and Delivery Semantics",
            "Data Quality Assertions and Contract Testing",
            "Lineage, Metadata Catalogs, and Privacy Controls",
            "Vector Indexing and Retrieval-Augmented Data Stores",
            "Cost-Aware Partitioning and Query Optimization",
        ),
        competencies=(
            ("DE-C1", "Model analytical schemas for query efficiency", "Analyze"),
            ("DE-C2", "Implement idempotent orchestrated ETL pipelines", "Create"),
            ("DE-C3", "Handle late-arriving and duplicate streaming events", "Apply"),
            ("DE-C4", "Validate data quality rules before warehouse publish", "Evaluate"),
            ("DE-C5", "Design chunking and pgvector retrieval pipelines", "Create"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="STD-104",
        slug="cross-track-professional-skills-standard",
        title="Cross-Track Professional and Engineering Skills Standard",
        track="Cross-Track",
        doc_type="Competency Framework",
        version="v1.1",
        target_role="All Technical Academy Graduates",
        level="Core",
        credits=0,
        prerequisites=("None",),
        topics=(
            "Architecture Decision Records and Technical Writing",
            "Code Review Etiquette and Defect Prevention",
            "Git Branching, Conventional Commits, and PR Hygiene",
            "Ethics, Privacy, and Responsible AI Governance",
            "Requirement Scoping and Acceptance Criteria",
            "Structured Debugging and Root-Cause Analysis",
            "Time Estimation and Milestone Tracking",
            "Human-in-the-Loop Verification for AI Outputs",
        ),
        competencies=(
            ("CT-C1", "Document technical trade-offs in structured ADRs", "Create"),
            ("CT-C2", "Conduct constructive, boundary-aware code reviews", "Evaluate"),
            ("CT-C3", "Identify privacy and security risks before release", "Analyze"),
            ("CT-C4", "Verify AI-generated artifacts against cited sources", "Evaluate"),
            ("CT-C5", "Communicate system designs to technical stakeholders", "Apply"),
        ),
        bloom_focus=("Understand", "Apply", "Analyze", "Evaluate"),
    ),
    # --- Software Engineering Syllabi (6) ---
    MarkdownDocSpec(
        code="SE-101",
        slug="programming-fundamentals-and-algorithms",
        title="Programming Fundamentals and Algorithmic Thinking",
        track="Software Engineering",
        doc_type="Course Syllabus",
        version="v1.2",
        target_role="Junior Software Developer",
        level="100 - Foundation",
        credits=4,
        prerequisites=("None",),
        topics=(
            "Variables, Control Flow, and Modular Functions",
            "Data Structures: Lists, Sets, Maps, Stacks, and Queues",
            "Recursion, Iteration, and Call-Stack Reasoning",
            "Sorting and Searching Complexity Trade-Offs",
            "Error Handling, Exceptions, and Defensive Parsing",
            "File I/O, Encoding (UTF-8), and Structured Formats",
            "Static Typing Basics and Docstring Conventions",
            "Introduction to Automated Unit Testing with Pytest",
        ),
        competencies=(
            ("SE-101-L1", "Implement modular Python solutions with type hints", "Apply"),
            ("SE-101-L2", "Select appropriate data structures for task constraints", "Analyze"),
            ("SE-101-L3", "Estimate Big-O time and space complexity", "Analyze"),
            ("SE-101-L4", "Write boundary-case unit tests using pytest", "Create"),
        ),
        bloom_focus=("Remember", "Understand", "Apply", "Analyze"),
    ),
    MarkdownDocSpec(
        code="SE-201",
        slug="object-oriented-design-and-patterns",
        title="Object-Oriented Design and Architectural Patterns",
        track="Software Engineering",
        doc_type="Course Syllabus",
        version="v2.0",
        target_role="Backend Software Engineer",
        level="200 - Intermediate",
        credits=4,
        prerequisites=("SE-101",),
        topics=(
            "Encapsulation, Cohesion, and Coupling Metrics",
            "SOLID Principles with Refactoring Case Studies",
            "Composition vs Inheritance in Domain Modeling",
            "Protocol-Based Interfaces and Structural Typing",
            "Strategy, Adapter, Factory, and Repository Patterns",
            "Value Objects, Entities, and Immutability",
            "Dependency Injection Without Heavy Frameworks",
            "Refactoring Legacy Procedural Codebases",
        ),
        competencies=(
            ("SE-201-L1", "Apply SOLID principles to decouple business logic", "Apply"),
            ("SE-201-L2", "Define Protocol ports for external integrations", "Create"),
            ("SE-201-L3", "Critique class hierarchies for coupling flaws", "Evaluate"),
            ("SE-201-L4", "Refactor duplicated logic into composable patterns", "Create"),
        ),
        bloom_focus=("Understand", "Apply", "Analyze", "Evaluate"),
    ),
    MarkdownDocSpec(
        code="SE-202",
        slug="relational-databases-and-sql",
        title="Relational Databases, SQL Optimization, and Transactions",
        track="Software Engineering",
        doc_type="Course Syllabus",
        version="v1.1",
        target_role="Backend Software Engineer",
        level="200 - Intermediate",
        credits=3,
        prerequisites=("SE-101",),
        topics=(
            "Entity-Relationship Modeling and Normalization",
            "Primary Keys, Foreign Keys, and Integrity Constraints",
            "Complex Joins, Window Functions, and CTEs",
            "B-Tree, GIN, and Vector Index Fundamentals",
            "Query Execution Plans and Sequential Scan Elimination",
            "ACID Transactions, Isolation Levels, and Deadlocks",
            "Schema Migrations and Zero-Downtime Rollouts",
            "Parameterized Queries and SQL Injection Defense",
        ),
        competencies=(
            ("SE-202-L1", "Design normalized PostgreSQL schemas with constraints", "Create"),
            ("SE-202-L2", "Write analytical SQL using CTEs and window functions", "Apply"),
            ("SE-202-L3", "Diagnose slow queries using EXPLAIN ANALYZE", "Analyze"),
            ("SE-202-L4", "Prevent race conditions with transaction isolation", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="SE-301",
        slug="web-api-engineering-and-clean-architecture",
        title="Web API Engineering and Clean Architecture",
        track="Software Engineering",
        doc_type="Course Syllabus",
        version="v2.1",
        target_role="Senior Backend Engineer",
        level="300 - Core Specialization",
        credits=4,
        prerequisites=("SE-201", "SE-202"),
        topics=(
            "Clean Architecture Layer Rules (Domain, App, Infra)",
            "REST Resource Design, Status Codes, and Idempotency",
            "FastAPI Routing, Dependency Injection, and Validation",
            "Pagination Strategies: Cursor vs Offset Trade-Offs",
            "Structured Error Contracts and Domain Error Mapping",
            "Authentication, Authorization, and Rate Limiting",
            "Liveness (/health) and Readiness (/ready) Probes",
            "OpenAPI Contracts and Consumer-Driven Testing",
        ),
        competencies=(
            ("SE-301-L1", "Enforce inward-only dependencies across layers", "Evaluate"),
            ("SE-301-L2", "Build FastAPI services wired through port protocols", "Create"),
            ("SE-301-L3", "Design consistent error payloads and idempotent writes", "Create"),
            ("SE-301-L4", "Verify probe behavior under dependency outages", "Analyze"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="SE-302",
        slug="automated-testing-and-quality-engineering",
        title="Automated Testing and Quality Engineering",
        track="Software Engineering",
        doc_type="Course Syllabus",
        version="v1.0",
        target_role="Software Quality / Backend Engineer",
        level="300 - Core Specialization",
        credits=3,
        prerequisites=("SE-201",),
        topics=(
            "Test Pyramid Strategy: Unit, Integration, and E2E",
            "Pytest Fixtures, Parametrization, and Test Isolation",
            "Fakes, Stubs, and Mocks Against Domain Ports",
            "Contract Testing for HTTP APIs and Schemas",
            "Property-Based Testing for Edge-Case Discovery",
            "Static Analysis with Ruff and Strict MyPy",
            "Mutation Testing and Flaky Test Triage",
            "CI Quality Gates and Coverage Interpretation",
        ),
        competencies=(
            ("SE-302-L1", "Design isolated unit tests using in-memory fakes", "Create"),
            ("SE-302-L2", "Enforce typing and lint gates in automated CI", "Apply"),
            ("SE-302-L3", "Diagnose brittle assertions and non-determinism", "Analyze"),
            ("SE-302-L4", "Evaluate test suite effectiveness against defects", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="SE-401",
        slug="distributed-systems-and-resilience",
        title="Distributed Systems and Fault-Tolerant Design",
        track="Software Engineering",
        doc_type="Course Syllabus",
        version="v1.4",
        target_role="Staff / Senior Backend Engineer",
        level="400 - Advanced",
        credits=4,
        prerequisites=("SE-301", "SE-302"),
        topics=(
            "Latency, Throughput, and Tail-Latency Amplification",
            "Consistency Models, Quorums, and CAP/PACELC",
            "Timeouts, Exponential Backoff with Jitter, and Retries",
            "Circuit Breakers, Bulkheads, and Graceful Degradation",
            "Asynchronous Queues, Outbox Pattern, and Deduplication",
            "Distributed Tracing and Correlation Identifiers",
            "Caching Strategies and Stampede Prevention",
            "Multi-Region Failover and Disaster Recovery Drills",
        ),
        competencies=(
            ("SE-401-L1", "Analyze failure propagation across service boundaries", "Analyze"),
            ("SE-401-L2", "Design resilient retry and circuit-breaker policies", "Create"),
            ("SE-401-L3", "Select consistency guarantees per workflow", "Evaluate"),
            ("SE-401-L4", "Instrument traces to isolate latency bottlenecks", "Apply"),
        ),
        bloom_focus=("Analyze", "Evaluate", "Create"),
    ),
    # --- Cloud/DevOps Syllabi (6) ---
    MarkdownDocSpec(
        code="CD-101",
        slug="linux-administration-and-networking",
        title="Linux System Administration and Networking Foundations",
        track="Cloud/DevOps",
        doc_type="Course Syllabus",
        version="v1.2",
        target_role="Junior Systems Administrator",
        level="100 - Foundation",
        credits=3,
        prerequisites=("None",),
        topics=(
            "Filesystem Hierarchy, Permissions, and Ownership",
            "Process Lifecycle, Signals, and systemd Units",
            "Shell Scripting Safety and Exit-Code Discipline",
            "TCP/IP, Subnets, DNS Resolution, and TLS Handshakes",
            "HTTP Proxies, Reverse Proxies, and Ports",
            "SSH Hardening and Key-Based Authentication",
            "Resource Inspection: CPU, Memory, Disk, and I/O",
            "Firewall Rules and Least-Exposure Networking",
        ),
        competencies=(
            ("CD-101-L1", "Troubleshoot service startup and permission failures", "Analyze"),
            ("CD-101-L2", "Trace DNS and TLS connectivity issues end to end", "Analyze"),
            ("CD-101-L3", "Configure secure SSH and firewall baselines", "Apply"),
            ("CD-101-L4", "Automate routine diagnostics with shell scripts", "Create"),
        ),
        bloom_focus=("Understand", "Apply", "Analyze"),
    ),
    MarkdownDocSpec(
        code="CD-201",
        slug="containerization-and-docker-operations",
        title="Containerization and Docker Operations",
        track="Cloud/DevOps",
        doc_type="Course Syllabus",
        version="v2.0",
        target_role="DevOps Engineer",
        level="200 - Intermediate",
        credits=3,
        prerequisites=("CD-101",),
        topics=(
            "Namespaces, Cgroups, and Overlay Filesystems",
            "Minimal, Multi-Stage Dockerfiles and Layer Caching",
            "Non-Root Container Users and Read-Only Filesystems",
            "Docker Compose Networks, Volumes, and Healthchecks",
            "Environment Configuration Without Baked-In Secrets",
            "Image Vulnerability Scanning and SBOM Basics",
            "Logging Drivers and Container Resource Limits",
            "Local Development Parity with Production Stacks",
        ),
        competencies=(
            ("CD-201-L1", "Build slim, non-root Python container images", "Create"),
            ("CD-201-L2", "Orchestrate multi-service Compose stacks with probes", "Apply"),
            ("CD-201-L3", "Identify image bloat and secret-leakage risks", "Analyze"),
            ("CD-201-L4", "Evaluate container runtime security settings", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="CD-202",
        slug="cicd-pipelines-and-release-engineering",
        title="CI/CD Pipelines and Release Engineering",
        track="Cloud/DevOps",
        doc_type="Course Syllabus",
        version="v1.3",
        target_role="Release / DevOps Engineer",
        level="200 - Intermediate",
        credits=3,
        prerequisites=("CD-201",),
        topics=(
            "Trunk-Based Development and Pull-Request Gates",
            "GitHub Actions Workflows, Jobs, and Concurrency",
            "Dependency Caching and Reproducible Builds",
            "Automated Lint, Type Check, and Test Stages",
            "Dependency Auditing with pip-audit and Secret Scanning",
            "Artifact Signing and Immutable Release Tagging",
            "Blue-Green, Canary, and Rolling Deployments",
            "Automated Rollback Criteria and Deployment Verification",
        ),
        competencies=(
            ("CD-202-L1", "Author least-privilege GitHub Actions workflows", "Create"),
            ("CD-202-L2", "Integrate lint, test, and security gates on PRs", "Apply"),
            ("CD-202-L3", "Diagnose flaky or slow CI pipeline runs", "Analyze"),
            ("CD-202-L4", "Select deployment strategies based on risk profile", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="CD-301",
        slug="infrastructure-as-code-and-terraform",
        title="Infrastructure as Code with Terraform",
        track="Cloud/DevOps",
        doc_type="Course Syllabus",
        version="v1.1",
        target_role="Cloud Engineer",
        level="300 - Core Specialization",
        credits=4,
        prerequisites=("CD-201", "CD-202"),
        topics=(
            "Declarative Infrastructure and Desired-State Graphs",
            "Terraform Providers, Resources, Variables, and Outputs",
            "Remote State Locking and Environment Isolation",
            "Reusable Module Design and Semantic Versioning",
            "Plan Review Workflows and Drift Detection",
            "Policy as Code and Compliance Guardrails",
            "Secrets Injection Without Plaintext State Exposure",
            "Safe Refactoring with State Move Blocks",
        ),
        competencies=(
            ("CD-301-L1", "Author modular, reusable Terraform configurations", "Create"),
            ("CD-301-L2", "Manage remote state and locking securely", "Apply"),
            ("CD-301-L3", "Detect and reconcile infrastructure drift", "Analyze"),
            ("CD-301-L4", "Audit planned changes for destructive actions", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="CD-302",
        slug="kubernetes-orchestration-and-security",
        title="Kubernetes Orchestration and Cluster Security",
        track="Cloud/DevOps",
        doc_type="Course Syllabus",
        version="v2.1",
        target_role="Platform Engineer",
        level="300 - Core Specialization",
        credits=4,
        prerequisites=("CD-201", "CD-301"),
        topics=(
            "Control Plane Components and Worker Node Architecture",
            "Deployments, ReplicaSets, Services, and Ingress",
            "Liveness, Readiness, and Startup Probe Tuning",
            "Resource Requests, Limits, and Horizontal Autoscaling",
            "ConfigMaps, Secrets, and External Secret Stores",
            "RBAC Least Privilege and Pod Security Standards",
            "Network Policies for Zero-Trust Service Isolation",
            "Troubleshooting CrashLoopBackOff and ImagePullBackOff",
        ),
        competencies=(
            ("CD-302-L1", "Deploy stateless APIs with tuned probes and limits", "Create"),
            ("CD-302-L2", "Enforce RBAC and NetworkPolicy isolation rules", "Apply"),
            ("CD-302-L3", "Diagnose pod scheduling and rollout failures", "Analyze"),
            ("CD-302-L4", "Evaluate cluster manifests against security baselines", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="CD-401",
        slug="observability-sre-and-incident-response",
        title="Observability, SRE, and Incident Response",
        track="Cloud/DevOps",
        doc_type="Course Syllabus",
        version="v1.0",
        target_role="Site Reliability Engineer",
        level="400 - Advanced",
        credits=4,
        prerequisites=("CD-302",),
        topics=(
            "Metrics, Structured Logs, and Distributed Traces",
            "RED and USE Methods for Service Instrumentation",
            "SLIs, SLOs, and Error-Budget Burn-Rate Alerts",
            "Alert Fatigue Reduction and On-Call Escalation",
            "Dashboard Design for Rapid Triage",
            "Blameless Postmortems and Action-Item Tracking",
            "Chaos Experiments and Game-Day Drills",
            "Capacity Planning and Cost-Reliability Trade-Offs",
        ),
        competencies=(
            ("CD-401-L1", "Define measurable SLIs and SLOs for user journeys", "Create"),
            ("CD-401-L2", "Build burn-rate alerts minimizing false positives", "Apply"),
            ("CD-401-L3", "Correlate logs, metrics, and traces during outages", "Analyze"),
            ("CD-401-L4", "Facilitate blameless postmortems with systemic fixes", "Evaluate"),
        ),
        bloom_focus=("Analyze", "Evaluate", "Create"),
    ),
    # --- Data Engineering Syllabi (6) ---
    MarkdownDocSpec(
        code="DE-101",
        slug="python-for-data-workflows",
        title="Python Engineering for Data Workflows",
        track="Data Engineering",
        doc_type="Course Syllabus",
        version="v1.1",
        target_role="Junior Data Engineer",
        level="100 - Foundation",
        credits=3,
        prerequisites=("SE-101",),
        topics=(
            "Generators, Iterators, and Memory-Efficient Streaming",
            "Parsing CSV, JSONL, Parquet, and Compressed Archives",
            "Schema Validation with Dataclasses and Typed Contracts",
            "HTTP Ingestion with Pagination, Retries, and Rate Limits",
            "Structured Logging and Run Metadata Tracking",
            "Unit Testing Data Transformations with Fixtures",
            "Character Encodings, Time Zones, and UTC Normalization",
            "CLI Packaging with argparse and Reproducible Scripts",
        ),
        competencies=(
            ("DE-101-L1", "Process large files incrementally without OOM errors", "Apply"),
            ("DE-101-L2", "Validate incoming records against explicit schemas", "Apply"),
            ("DE-101-L3", "Normalize encodings and timestamps to UTF-8 and UTC", "Analyze"),
            ("DE-101-L4", "Test transformation edge cases systematically", "Create"),
        ),
        bloom_focus=("Understand", "Apply", "Analyze", "Create"),
    ),
    MarkdownDocSpec(
        code="DE-201",
        slug="data-modeling-and-warehousing",
        title="Analytical Data Modeling and Cloud Warehousing",
        track="Data Engineering",
        doc_type="Course Syllabus",
        version="v2.0",
        target_role="Data Engineer",
        level="200 - Intermediate",
        credits=4,
        prerequisites=("SE-202", "DE-101"),
        topics=(
            "OLTP vs OLAP Workload Characteristics",
            "Star Schema, Snowflake Schema, and Fact Table Grains",
            "Slowly Changing Dimensions (Types 1, 2, and 3)",
            "Partitioning, Clustering, and Columnar Compression",
            "Incremental Materialization and Snapshot Tables",
            "Semantic Metrics Layers and Consistent Definitions",
            "Cost Estimation and Query Pruning Strategies",
            "Documentation of Table Ownership and SLAs",
        ),
        competencies=(
            ("DE-201-L1", "Design star schemas with explicit fact granularity", "Create"),
            ("DE-201-L2", "Implement SCD Type 2 history tracking safely", "Apply"),
            ("DE-201-L3", "Optimize scan volume through partitioning strategies", "Analyze"),
            ("DE-201-L4", "Evaluate denormalization trade-offs for BI consumers", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="DE-202",
        slug="batch-etl-and-orchestration",
        title="Batch ETL Pipelines and Workflow Orchestration",
        track="Data Engineering",
        doc_type="Course Syllabus",
        version="v1.2",
        target_role="Data Engineer",
        level="200 - Intermediate",
        credits=3,
        prerequisites=("DE-201",),
        topics=(
            "Directed Acyclic Graphs (DAGs) and Task Dependencies",
            "Idempotency, Atomic Swaps, and Safe Re-Runs",
            "Backfill Windows and Catchup Policies",
            "SLA Monitoring, Failure Alerts, and Dead-Letter Storage",
            "Bronze, Silver, and Gold Medallion Architecture",
            "Incremental Extraction Using Watermarks and CDC",
            "Resource Pools, Concurrency Caps, and Backpressure",
            "Testing DAG Integrity and Transformation Contracts",
        ),
        competencies=(
            ("DE-202-L1", "Author idempotent DAG tasks supporting safe backfills", "Create"),
            ("DE-202-L2", "Implement medallion staging layers with clear SLAs", "Apply"),
            ("DE-202-L3", "Diagnose skew, retries, and watermark drift", "Analyze"),
            ("DE-202-L4", "Evaluate orchestration retry and alerting rules", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="DE-301",
        slug="streaming-pipelines-and-event-processing",
        title="Streaming Pipelines and Event-Driven Processing",
        track="Data Engineering",
        doc_type="Course Syllabus",
        version="v1.0",
        target_role="Senior Data Engineer",
        level="300 - Core Specialization",
        credits=4,
        prerequisites=("DE-202",),
        topics=(
            "Event Logs, Topics, Partitions, and Consumer Groups",
            "At-Least-Once vs At-Most-Once vs Effective Exactly-Once",
            "Windowing: Tumbling, Hopping, and Session Windows",
            "Watermarks, Allowed Lateness, and Out-of-Order Events",
            "Idempotent Sinks and Deduplication Keys",
            "Schema Registry and Backward/Forward Compatibility",
            "Poison-Pill Messages and Dead-Letter Queues",
            "Consumer Lag Monitoring and Rebalance Stability",
        ),
        competencies=(
            ("DE-301-L1", "Design partitioned event schemas for ordering needs", "Create"),
            ("DE-301-L2", "Handle duplicate and late-arriving events cleanly", "Apply"),
            ("DE-301-L3", "Diagnose consumer lag and partition hot spots", "Analyze"),
            ("DE-301-L4", "Select delivery semantics aligned to business risk", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="DE-302",
        slug="data-quality-governance-and-lineage",
        title="Data Quality, Governance, and Lineage Engineering",
        track="Data Engineering",
        doc_type="Course Syllabus",
        version="v2.1",
        target_role="Data Governance / Platform Engineer",
        level="300 - Core Specialization",
        credits=3,
        prerequisites=("DE-201",),
        topics=(
            "Dimensions of Quality: Completeness, Accuracy, Freshness",
            "Automated Quality Gates and Quarantine Tables",
            "Column-Level Lineage and Impact Analysis",
            "PII Classification, Masking, and Retention Policies",
            "Synthetic Test Data Generation Without Real PII",
            "Audit Trails and Reproducible Dataset Versioning",
            "Data Contracts Between Producers and Consumers",
            "Incident Triage for Silent Data Corruption",
        ),
        competencies=(
            ("DE-302-L1", "Implement automated freshness and schema checks", "Create"),
            ("DE-302-L2", "Trace downstream impact via lineage graphs", "Analyze"),
            ("DE-302-L3", "Apply synthetic masking to eliminate PII exposure", "Apply"),
            ("DE-302-L4", "Evaluate datasets against governance policies", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="DE-401",
        slug="vector-search-and-rag-data-platforms",
        title="Vector Search and Retrieval-Augmented Data Platforms",
        track="Data Engineering",
        doc_type="Course Syllabus",
        version="v1.0",
        target_role="AI Data Platform Engineer",
        level="400 - Advanced",
        credits=4,
        prerequisites=("DE-302", "SE-301"),
        topics=(
            "Document Ingestion, Normalization, and OCR Pipelines",
            "Confidence Scoring and Low-Confidence Flagging for OCR",
            "Heading-Aware Chunking, Overlap, and Token Budgets",
            "Embedding Generation, Batching, and Dimension Versioning",
            "pgvector Indexing (HNSW vs IVFFlat) and Recall Tuning",
            "Hybrid Lexical + Dense Retrieval and Reranking",
            "Citation Grounding and Traceable Chunk Provenance",
            "Evaluation Metrics: Recall@K, MRR, and Groundedness",
        ),
        competencies=(
            ("DE-401-L1", "Build OCR-aware ingestion pipelines with confidence flags", "Create"),
            ("DE-401-L2", "Design heading-preserving chunking with provenance", "Create"),
            ("DE-401-L3", "Tune pgvector retrieval for latency and recall", "Analyze"),
            ("DE-401-L4", "Evaluate RAG pipelines using golden benchmark sets", "Evaluate"),
        ),
        bloom_focus=("Analyze", "Evaluate", "Create"),
    ),
    # --- Bloom's Taxonomy Rubrics & Assessment Guidelines (6) ---
    MarkdownDocSpec(
        code="QA-101",
        slug="blooms-taxonomy-learning-outcome-rubric",
        title="Bloom's Taxonomy Learning Outcome Design Rubric",
        track="Assessment & QA",
        doc_type="Rubric & Standard",
        version="v2.1",
        target_role="Curriculum Designer / Lead Instructor",
        level="Institutional Standard",
        credits=0,
        prerequisites=("STD-104",),
        topics=(
            "Six Cognitive Levels: Remember to Create",
            "Measurable Action Verbs vs Vague Verbs",
            "Aligning Outcomes with Target Role Seniority",
            "Constructive Alignment: Outcomes, Activities, Assessments",
            "Common Authoring Errors in Technical Syllabi",
            "Calibration Across Multiple Tracks and Reviewers",
            "Mapping Assessment Formats to Cognitive Levels",
            "Version Control and Periodic Outcome Audits",
        ),
        competencies=(
            ("QA-101-R1", "Replace non-measurable verbs with observable criteria", "Apply"),
            ("QA-101-R2", "Verify outcome-to-assessment cognitive alignment", "Evaluate"),
            ("QA-101-R3", "Calibrate rubric levels across academy tracks", "Analyze"),
            ("QA-101-R4", "Author complete, role-aligned module outcomes", "Create"),
        ),
        bloom_focus=("Understand", "Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="QA-102",
        slug="mcq-item-writing-and-distractor-guidelines",
        title="Multiple-Choice Question (MCQ) and Distractor Guidelines",
        track="Assessment & QA",
        doc_type="Assessment Guideline",
        version="v2.0",
        target_role="Assessment Author / Item Generator",
        level="Institutional Standard",
        credits=0,
        prerequisites=("QA-101",),
        topics=(
            "Single-Best-Answer Stem Construction",
            "Plausible Distractors Based on Real Misconceptions",
            "Eliminating Grammatical and Length-Based Cues",
            "Avoiding 'All of the Above' and Double Negatives",
            "Writing Scenario-Based Higher-Order MCQs",
            "Answer Key Justification with Chunk Citations",
            "Readability, Fairness, and Bias Review",
            "Item Difficulty and Discrimination Calibration",
        ),
        competencies=(
            ("QA-102-R1", "Draft unambiguous stems targeting one outcome", "Create"),
            ("QA-102-R2", "Craft three plausible, misconception-driven distractors", "Create"),
            ("QA-102-R3", "Identify giveaway cues and flawed item wording", "Analyze"),
            ("QA-102-R4", "Ground every answer key in cited source chunks", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="QA-103",
        slug="practical-lab-and-capstone-rubric",
        title="Practical Lab and Capstone Evaluation Rubric",
        track="Assessment & QA",
        doc_type="Rubric & Standard",
        version="v1.3",
        target_role="Technical Instructor / Assessor",
        level="Institutional Standard",
        credits=0,
        prerequisites=("QA-101",),
        topics=(
            "Analytic Rubric Structure and Performance Bands",
            "Functional Correctness vs Architectural Quality",
            "Automated Grading Hooks and Reproducible Environments",
            "Security, Privacy, and Repository Hygiene Checks",
            "Code Readability, Typing, and Test Coverage Criteria",
            "Oral Defense and Design Trade-Off Questioning",
            "Inter-Rater Reliability and Moderation Samples",
            "Actionable Feedback Framing for Learners",
        ),
        competencies=(
            ("QA-103-R1", "Define observable rubric criteria per performance band", "Create"),
            ("QA-103-R2", "Score submissions consistently across reviewers", "Evaluate"),
            ("QA-103-R3", "Balance automated checks with human judgment", "Analyze"),
            ("QA-103-R4", "Provide specific, growth-oriented learner feedback", "Apply"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="QA-104",
        slug="automated-item-validation-checklist",
        title="Automated Assessment Item Validation Checklist",
        track="Assessment & QA",
        doc_type="Validation Policy",
        version="v1.0",
        target_role="Item Generator / QA Pipeline",
        level="Institutional Standard",
        credits=0,
        prerequisites=("QA-102",),
        topics=(
            "Structural Checks: Option Count, Key Presence, Formatting",
            "Cognitive-Level Mismatch Detection",
            "Duplicate and Near-Duplicate Item Screening",
            "Citation Verification Against Retrieved Chunk IDs",
            "Banned Phrase Detection (Absolute Qualifiers, Ambiguity)",
            "Length-Variance Check Across Options",
            "Confidence Scoring and Escalation to Human Review",
            "Validation Report Schema for Audit Trails",
        ),
        competencies=(
            ("QA-104-R1", "Validate structural completeness before review", "Apply"),
            ("QA-104-R2", "Flag missing or mismatched source citations", "Analyze"),
            ("QA-104-R3", "Detect duplicate stems across generated sets", "Analyze"),
            ("QA-104-R4", "Gate low-scoring items from instructor export", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate"),
    ),
    MarkdownDocSpec(
        code="QA-105",
        slug="target-role-to-competency-mapping-guide",
        title="Target Role to Competency Gap Mapping Guide",
        track="Assessment & QA",
        doc_type="Workflow Guide",
        version="v1.2",
        target_role="Standards Mapper Agent / Lead Instructor",
        level="Institutional Standard",
        credits=0,
        prerequisites=("STD-101", "STD-102", "STD-103"),
        topics=(
            "Decomposing Target Role Descriptions into Skills",
            "Mapping Skills to Academy Competency Codes",
            "Classifying Coverage: Covered, Partial, or Missing Gap",
            "Prioritizing Gaps by Risk, Frequency, and Prerequisites",
            "Translating Competency Gaps into Module Proposals",
            "Citation Requirements for Every Mapping Decision",
            "Handling Conflicting Standards Across Versions",
            "Output Schema for Downstream Curriculum Designers",
        ),
        competencies=(
            ("QA-105-R1", "Decompose role briefs into testable competencies", "Analyze"),
            ("QA-105-R2", "Quantify coverage gaps with versioned references", "Evaluate"),
            ("QA-105-R3", "Prioritize module additions using prerequisite graphs", "Evaluate"),
            ("QA-105-R4", "Emit structured mapping artifacts with citations", "Create"),
        ),
        bloom_focus=("Analyze", "Evaluate", "Create"),
    ),
    MarkdownDocSpec(
        code="QA-106",
        slug="human-approval-and-assessment-audit-policy",
        title="Human Approval Gate and Assessment Export Audit Policy",
        track="Assessment & QA",
        doc_type="Governance Policy",
        version="v1.1",
        target_role="Lead Instructor / Program Director",
        level="Institutional Standard",
        credits=0,
        prerequisites=("QA-104", "QA-105"),
        topics=(
            "Mandatory Lead Instructor Approval Before Export",
            "Decision States: Approve, Reject, and Edit-and-Approve",
            "Immutable Audit Records for Every Decision",
            "Handling Low-Confidence OCR Inputs in Source Packs",
            "DOCX and PDF Export Formatting Standards",
            "Traceable Chunk Citation Appendices in Exports",
            "Revision Cycles After Rejection Feedback",
            "Retention and Periodic Governance Reviews",
        ),
        competencies=(
            ("QA-106-R1", "Enforce approval gates before any write/export action", "Evaluate"),
            ("QA-106-R2", "Record decision rationale and reviewer metadata", "Apply"),
            ("QA-106-R3", "Inspect flagged OCR pages before approving citations", "Analyze"),
            ("QA-106-R4", "Verify exported DOCX/PDF answer keys and tables", "Evaluate"),
        ),
        bloom_focus=("Apply", "Analyze", "Evaluate"),
    ),
)


PDF_SPECS: tuple[ScannedPdfSpec, ...] = (
    ScannedPdfSpec(
        filename="SCAN-SE-301-legacy-api-assessment-bank-v1.0.pdf",
        code="SE-301",
        title="Legacy API Engineering Assessment Bank (Scanned)",
        version="v1.0",
        track="Software Engineering",
        pages=(
            (
                "Page 1 - Cover & Exam Instructions",
                (
                    "Nile Valley Technical Academy - Legacy Scanned Archive",
                    "Course: SE-301 Web API Engineering and Clean Architecture",
                    "Document ID: SCAN-SE-301 | Version: v1.0 | Classification: Synthetic",
                    "Duration: 90 Minutes | Total Marks: 60 | Passing Score: 42 (70%)",
                    "Instructions: Answer all questions. Cite architectural layer rules.",
                    "Do not import infrastructure SDKs inside src/domain or src/application.",
                    "Note: This archive copy was scanned from printed committee sheets.",
                ),
                False,
            ),
            (
                "Page 2 - Part A: Multiple-Choice Questions (Q1-Q3)",
                (
                    "Q1. Which layer may define Protocol interfaces for LLM providers?",
                    "  (A) src/infrastructure/api  (B) src/domain/ports",
                    "  (C) docker-compose.yml      (D) tests/integration",
                    "Q2. Which HTTP status code best represents a failed readiness probe?",
                    "  (A) 200 OK   (B) 204 No Content   (C) 404 Not Found   (D) 503",
                    "Q3. Which key improves safety when retrying POST payment requests?",
                    "  (A) Cursor token  (B) Idempotency key  (C) Offset  (D) ETag only",
                ),
                False,
            ),
            (
                "Page 3 - Part A: Multiple-Choice Questions (Q4-Q6)",
                (
                    "Q4. Why should /health avoid querying external paid APIs?",
                    "  (A) Liveness must check process responsiveness only.",
                    "  (B) Health endpoints cannot return JSON payloads.",
                    "  (C) Containers restart only on HTTP 200 responses.",
                    "Q5. Which dependency direction obeys Clean Architecture?",
                    "  (A) domain -> infrastructure   (B) application -> fastapi",
                    "  (C) infrastructure -> application -> domain",
                    "Q6. Which pagination method avoids drift on rapidly growing tables?",
                    "  (A) Cursor pagination  (B) Large OFFSET  (C) Full table dump",
                ),
                True,  # simulated noisy scan for low-confidence OCR testing
            ),
            (
                "Page 4 - Part B: Short Answer Prompts",
                (
                    "SA1. Explain why domain models should remain pure Python dataclasses",
                    "     instead of ORM models bound to PostgreSQL tables. (10 marks)",
                    "SA2. Describe the difference between GET /health and GET /ready",
                    "     during a temporary database outage. (10 marks)",
                    "SA3. List two benefits of translating psycopg exceptions into",
                    "     domain errors before returning an API response. (10 marks)",
                ),
                False,
            ),
            (
                "Page 5 - Answer Key & Marking Guide",
                (
                    "Q1: (B) src/domain/ports defines vendor-neutral Protocol contracts.",
                    "Q2: (D) 503 Service Unavailable signals traffic should wait.",
                    "Q3: (B) Idempotency keys prevent duplicate side effects on retry.",
                    "Q4: (A) External latency must not trigger false restart loops.",
                    "Q5: (C) Dependencies point strictly inward toward the domain.",
                    "Q6: (A) Cursor pagination stays stable under concurrent inserts.",
                ),
                True,  # simulated degraded scan
            ),
            (
                "Page 6 - Committee Sign-Off & Revision Note",
                (
                    "Reviewed by: Curriculum Committee (Role Account - Synthetic)",
                    "Approval Gate: Lead Instructor must verify scanned citations.",
                    "Low-clarity pages (Pages 3 and 5) require manual inspection",
                    "prior to importing answer keys into the active question bank.",
                    "Next Review Cycle: Align with SE-301 syllabus version v2.1.",
                ),
                False,
            ),
        ),
    ),
    ScannedPdfSpec(
        filename="SCAN-CD-302-kubernetes-lab-rubric-v1.1.pdf",
        code="CD-302",
        title="Kubernetes Practical Lab Grading Sheet (Scanned)",
        version="v1.1",
        track="Cloud/DevOps",
        pages=(
            (
                "Page 1 - Lab Rubric Overview",
                (
                    "Nile Valley Technical Academy - Practical Assessment Archive",
                    "Course: CD-302 Kubernetes Orchestration and Security | v1.1",
                    "Scenario: Deploy stateless API with PostgreSQL pgvector dependency.",
                    "Total Points: 100 | Minimum Pass Threshold: 75 points.",
                    "All container images must run as a non-root user account.",
                ),
                False,
            ),
            (
                "Page 2 - Criterion 1: Manifest Structure & Probes",
                (
                    "Exemplary (25 pts): Liveness, readiness, and startup probes tuned;",
                    "  zero hardcoded secrets; resource requests and limits defined.",
                    "Proficient (18 pts): Basic probes present; minor tuning gaps.",
                    "Developing (10 pts): Missing readiness probe or default limits.",
                    "Unsatisfactory (0 pts): Container runs crash loop or privileged.",
                ),
                False,
            ),
            (
                "Page 3 - Criterion 2: RBAC & Network Policies",
                (
                    "Exemplary (25 pts): Namespaced Role with minimal verbs; explicit",
                    "  default-deny ingress and egress NetworkPolicies validated.",
                    "Proficient (18 pts): RBAC scoped, partial egress restrictions.",
                    "Developing (10 pts): Overbroad ClusterRoleBinding detected.",
                    "Unsatisfactory (0 pts): Default admin token mounted in pods.",
                ),
                True,  # simulated low-confidence page
            ),
            (
                "Page 4 - Criterion 3: Troubleshooting Evidence",
                (
                    "Learner must diagnose one injected ImagePullBackOff and one",
                    "CrashLoopBackOff incident using kubectl describe and logs.",
                    "Exemplary (25 pts): Root cause identified within 15 minutes",
                    "  with exact remediation commands documented.",
                    "Proficient (18 pts): Correct fix applied with minor delay.",
                ),
                False,
            ),
            (
                "Page 5 - Assessor Checklist & Moderation",
                (
                    "Criterion 4: Hygiene & Reproducibility (25 pts).",
                    "Confirm zero secrets committed to manifests or history.",
                    "Confirm README documents teardown steps cleanly.",
                    "Moderation sample: 15% of graded labs reviewed by senior peer.",
                    "Status: Synthetic reference scan for T6 OCR pipeline testing.",
                ),
                False,
            ),
        ),
    ),
    ScannedPdfSpec(
        filename="SCAN-DE-302-data-governance-checklist-v1.0.pdf",
        code="DE-302",
        title="Data Governance and Synthetic Corpus Audit Checklist (Scanned)",
        version="v1.0",
        track="Data Engineering",
        pages=(
            (
                "Page 1 - Governance Audit Scope",
                (
                    "Nile Valley Technical Academy - Data Governance Board",
                    "Course: DE-302 Data Quality, Governance, and Lineage | v1.0",
                    "Purpose: Verify every corpus document used in RAG experiments",
                    "contains zero real personal data and tracks document provenance.",
                    "All dates and identities in training sets must be synthetic.",
                ),
                False,
            ),
            (
                "Page 2 - Completeness & Freshness Checks",
                (
                    "[ ] Every Markdown file includes course code and version tag.",
                    "[ ] Ingestion timestamps stored in UTC (ISO-8601 format).",
                    "[ ] Missing required metadata triggers quarantine, not silent drop.",
                    "[ ] Freshness SLA breaches raise structured warnings in logs.",
                    "[ ] Checksum hashes recorded to detect duplicate re-ingestion.",
                ),
                False,
            ),
            (
                "Page 3 - Privacy & PII Screening",
                (
                    "[ ] Zero real email addresses, phone numbers, or national IDs.",
                    "[ ] Role accounts replace personal instructor names in records.",
                    "[ ] Secret scanner (gitleaks) runs across full git history.",
                    "[ ] Retention schedules defined for raw uploads and exports.",
                    "[ ] Access control separates draft items from approved keys.",
                ),
                True,  # simulated low-confidence page
            ),
            (
                "Page 4 - Lineage & Citation Traceability",
                (
                    "[ ] Every chunk links to parent document_id and page_number.",
                    "[ ] Generated MCQs store exact chunk_id references in answer key.",
                    "[ ] Superseded document versions remain distinguishable (v1 vs v2).",
                    "[ ] Re-embedding jobs log model name and vector dimensions.",
                    "[ ] Exported DOCX/PDF appendices list all cited chunk IDs.",
                ),
                False,
            ),
            (
                "Page 5 - OCR Quality Thresholds (T6 Twist)",
                (
                    "Recommended per-page OCR confidence threshold: 0.80 (80%).",
                    "Pages scoring below 0.80 MUST be flagged low_confidence=True.",
                    "Flagged pages require Lead Instructor review prior to approval.",
                    "Document average confidence and lowest page score in audit log.",
                    "Never silently discard unreadable pages from ingestion reports.",
                ),
                True,  # simulated low-confidence page
            ),
            (
                "Page 6 - Sign-Off Template (Blank Role Fields)",
                (
                    "Audit Run ID: ___________________   Date (UTC): ______________",
                    "Reviewer Role: Data Governance Officer (Synthetic)",
                    "Result:  [ ] Approved   [ ] Approved w/ Notes   [ ] Rejected",
                    "Required Actions Before Next Release:",
                    "1. Verify flagged OCR pages against source scans.",
                    "2. Confirm updated version tags match academy registry.",
                ),
                False,
            ),
        ),
    ),
    ScannedPdfSpec(
        filename="SCAN-QA-101-accreditation-ocr-review-memo-v1.0.pdf",
        code="QA-101",
        title="Internal Accreditation Memo on OCR and Export Standards (Scanned)",
        version="v1.0",
        track="Assessment & QA",
        pages=(
            (
                "Page 1 - Memorandum Header",
                (
                    "Nile Valley Technical Academy - Academic Quality Office",
                    "MEMO ID: SCAN-QA-101 | Version: v1.0 | Status: Reference Copy",
                    "To: Curriculum Designers and Technical Instructors",
                    "Subject: Handling Scanned Standards and Approval-Gated Exports",
                    "This memo summarizes mandatory controls for Document In/Out (T6).",
                ),
                False,
            ),
            (
                "Page 2 - Document In (OCR) Expectations",
                (
                    "Legacy competency sheets often arrive as image-only PDFs.",
                    "OCR pipelines must calculate confidence scores per page.",
                    "Skewed, faded, or low-resolution scans must trigger warnings",
                    "so reviewers can inspect uncertain formulas or option letters.",
                    "All extracted text retains source filename and page number.",
                ),
                False,
            ),
            (
                "Page 3 - Human-in-the-Loop Approval Gate",
                (
                    "No generated curriculum pack, MCQ bank, or answer key may be",
                    "exported until the Lead Instructor submits an explicit decision:",
                    "  1. approve           - export as generated",
                    "  2. reject            - halt export and return with notes",
                    "  3. edit-and-approve  - save instructor edits, then export",
                ),
                False,
            ),
            (
                "Page 4 - Document Out (DOCX & PDF) Expectations",
                (
                    "Final exports must include professionally formatted tables:",
                    "  - Competency gap summary table with coverage status",
                    "  - Module outline with hours, prerequisites, and Bloom level",
                    "  - Assessment items with separated answer key appendix",
                    "  - Traceable chunk citation table for every answer key",
                ),
                True,  # simulated low-confidence page
            ),
            (
                "Page 5 - Archival Policy",
                (
                    "Generated DOCX and PDF files are ignored by git (*.docx, *.pdf).",
                    "Only synthetic test fixture PDFs under data/corpus/scanned_pdfs/",
                    "are tracked for automated regression testing of OCR pipelines.",
                    "End of synthetic memorandum.",
                ),
                False,
            ),
        ),
    ),
)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a readable monospace/sans font with safe cross-platform fallback."""
    candidates = (
        "arial.ttf",
        "DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/consola.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def build_markdown_document(spec: MarkdownDocSpec) -> str:
    """Render a multi-page, richly structured Markdown document (~2,300+ words)."""
    prereq_text = ", ".join(spec.prerequisites)
    bloom_text = ", ".join(spec.bloom_focus)
    comp_rows = "\n".join(
        f"| `{cid}` | {desc} | {level} | Required |" for cid, desc, level in spec.competencies
    )

    sections: list[str] = [
        f"# {spec.code}: {spec.title} ({spec.version})",
        "",
        f"**Institution:** {INSTITUTION}  ",
        f"**Document Type:** {spec.doc_type}  ",
        f"**Track:** {spec.track}  ",
        f"**Version:** {spec.version}  ",
        f"**Target Role:** {spec.target_role}  ",
        f"**Level:** {spec.level}  ",
        f"**Credits:** {spec.credits if spec.credits else 'Institutional Standard'}  ",
        f"**Prerequisites:** {prereq_text}  ",
        f"**Primary Bloom's Focus:** {bloom_text}  ",
        "**Data Classification:** 100% Synthetic Curriculum Dataset (Zero Real PII)",
        "",
        "## 1. Purpose and Scope",
        "",
        (
            f"This {spec.doc_type.lower()} defines the authoritative academic expectations for "
            f"**{spec.code} — {spec.title}** within the {spec.track} track at {INSTITUTION}. "
            f"It is designed to prepare learners for the target role of **{spec.target_role}** "
            "through structured competencies, explicit module learning outcomes, practical labs, "
            "and citation-grounded assessments. Instructors, curriculum designers, and automated "
            "agentic workflows (Standards Mapper, Curriculum Designer, and Item Generator) MUST "
            f"reference version `{spec.version}` when aligning assessments or identifying "
            "competency gaps across cohorts."
        ),
        "",
        (
            "Every requirement in this document follows constructive alignment: learning outcomes "
            "state observable behaviors using Bloom's taxonomy verbs, instructional modules build "
            "progressive mastery from foundational concepts to production-ready trade-offs, and "
            "assessment items verify those exact outcomes without ambiguity or hidden cues. "
            "Any export of derived curriculum outlines or assessment banks requires explicit "
            "Lead Instructor approval (`approve`, `reject`, or `edit-and-approve`)."
        ),
        "",
        "## 2. Competency Matrix",
        "",
        "| Competency ID | Observable Competency Statement | Bloom's Level | Status |",
        "| --- | --- | --- | --- |",
        comp_rows,
        "",
        (
            "Reviewers auditing a target role profile against this matrix should classify each "
            "competency as **Covered** (direct instructional hours and graded item present), "
            "**Partial** (introduced conceptually without independent assessment), or **Missing "
            "Gap** (absent from current syllabus version). Partial and missing items generate "
            "actionable recommendations prioritized by prerequisite dependencies and operational "
            "risk within real engineering teams."
        ),
        "",
        "## 3. Detailed Module Outline and Learning Outcomes",
        "",
    ]

    for idx, topic in enumerate(spec.topics, start=1):
        bloom_level = spec.bloom_focus[(idx - 1) % len(spec.bloom_focus)]
        comp_id = spec.competencies[(idx - 1) % len(spec.competencies)][0]
        hours_lecture = 2 + (idx % 2)
        hours_lab = 2 + ((idx + 1) % 3)
        sections.extend(
            [
                f"### 3.{idx} Module {idx}: {topic}",
                "",
                f"- **Module Code:** `{spec.code}-M{idx:02d}`",
                f"- **Aligned Competency:** `{comp_id}`",
                f"- **Bloom's Level:** {bloom_level}",
                f"- **Estimated Duration:** {hours_lecture}h seminar + {hours_lab}h guided lab",
                "",
                (
                    f"Module {idx} develops deep practical fluency in **{topic.lower()}** as it "
                    f"applies to the {spec.target_role} role. Learners begin by examining a "
                    "realistic academy case study where naive implementations fail under growth, "
                    "partial outages, or ambiguous requirements. During the seminar, instructors "
                    "walk through canonical patterns, explicit trade-offs, and anti-patterns "
                    "observed in technical reviews. During the guided lab, learners implement a "
                    "small, testable artifact that satisfies deterministic acceptance criteria "
                    "and documents key decisions in concise technical notes."
                ),
                "",
                (
                    f"By completing `{spec.code}-M{idx:02d}`, learners will be able to "
                    f"{bloom_level.lower()} principles of {topic.lower()} under realistic "
                    "constraints, justify design choices using evidence from metrics or source "
                    "specifications, and detect common defects during peer code review. "
                    "Instructors must verify that at least one formative checkpoint and one "
                    "summative assessment item trace directly back to this module's identifier."
                ),
                "",
            ]
        )

    sections.extend(
        [
            "## 4. Assessment Blueprint and Blueprint Weights",
            "",
            "| Assessment Component | Weight | Primary Format | Aligned Bloom's Levels |",
            "| --- | --- | --- | --- |",
            (
                "| Module Checkpoints (MCQ + Short Answer) | 25% "
                "| Scenario-based items | Understand, Apply |"
            ),
            "| Guided Practical Labs | 35% | Repository submission + tests | Apply, Analyze |",
            "| Design & Trade-Off Review | 20% | ADR + oral defense | Analyze, Evaluate |",
            "| Capstone Integration Task | 20% | End-to-end deliverable | Evaluate, Create |",
            "",
            (
                "Passing requires a weighted total of at least **70%** overall and **60%** on "
                "the practical lab component to prevent purely theoretical memorization from "
                "masking implementation gaps. Automated assessment validation pipelines must "
                "reject duplicate stems, missing answer keys, missing chunk citations, or "
                "distractors that rely on obvious grammatical giveaways."
            ),
            "",
            "## 5. Sample MCQ Item Bank and Answer Key Guidance",
            "",
        ]
    )

    for q_idx in range(1, 5):
        topic = spec.topics[(q_idx * 2 - 1) % len(spec.topics)]
        comp_id = spec.competencies[(q_idx - 1) % len(spec.competencies)][0]
        sections.extend(
            [
                f"### 5.{q_idx} Sample Item `{spec.code}-Q{q_idx:02d}`",
                "",
                (
                    f"**Prompt:** While working on a deliverable involving *{topic.lower()}* "
                    f"for `{spec.code}`, a junior engineer proposes skipping automated "
                    "verification to accelerate delivery. Which response best aligns with "
                    f"{INSTITUTION} standards for `{comp_id}`?"
                ),
                "",
                (
                    "- **A.** Merge immediately and postpone validation until learners report "
                    "defects in production."
                ),
                (
                    "- **B.** Apply explicit verification gates, document trade-offs, and keep "
                    "changes scoped to reversible increments."
                ),
                (
                    "- **C.** Disable static typing and remove boundary checks permanently to "
                    "reduce code volume."
                ),
                (
                    "- **D.** Copy an unreviewed configuration from an unrelated track without "
                    "checking version compatibility."
                ),
                "",
                (
                    f"**Answer Key:** `B`  \n"
                    f"**Rationale:** Option B enforces traceable quality controls consistent "
                    f"with `{spec.code}` ({spec.version}) and `{comp_id}`. Options A, C, and D "
                    "introduce avoidable regression risk, weaken architectural boundaries, or "
                    "ignore version compatibility.  \n"
                    f"**Citation Anchor:** `{spec.code}:{spec.version}:module-{q_idx * 2}`"
                ),
                "",
            ]
        )

    sections.extend(
        [
            "## 6. Grading Rubric Summary",
            "",
            (
                "| Criterion | Exemplary (90-100%) | Proficient (75-89%) "
                "| Developing (55-74%) | Unsatisfactory (<55%) |"
            ),
            "| --- | --- | --- | --- | --- |",
            (
                "| Technical Accuracy | Complete, edge cases handled "
                "| Minor non-critical gaps | Partial logic errors | Fails core requirement |"
            ),
            (
                "| Architecture & Hygiene | Clean layer boundaries, typed "
                "| Mostly clean, small coupling | Mixed concerns present "
                "| Severe boundary violations |"
            ),
            (
                "| Testing & Evidence | Deterministic automated suite "
                "| Core paths tested | Minimal smoke checks | No verifiable tests |"
            ),
            (
                "| Documentation & Citations | Clear rationale and exact refs "
                "| Adequate notes | Sparse explanations | Missing or fabricated refs |"
            ),
            "",
            (
                "When grading capstone submissions, assessors must document one concrete strength, "
                "one highest-priority improvement item, and exact line or section references so "
                "learners receive actionable feedback. Any moderation disagreement exceeding 10 "
                "percentage points between two instructors triggers a third-reviewer calibration "
                "meeting within five working days."
            ),
            "",
            "## 7. Governance, Version History, and Review Notes",
            "",
            "| Version | Release Stage | Summary of Changes | Approved By |",
            "| --- | --- | --- | --- |",
            (
                f"| `v1.0` | Initial Baseline | First academy release of {spec.code} "
                "| Curriculum Committee |"
            ),
            (
                f"| `{spec.version}` | Current Active "
                "| Aligned outcomes, rubrics, and citation anchors | Lead Instructor (Role) |"
            ),
            "",
            (
                "All curriculum records in this repository are strictly synthetic and authored "
                f"for the {INSTITUTION} technical training benchmark. No real student, staff, "
                "or third-party personal data is included. Future revisions must increment the "
                "document version number, retain historical reference notes for auditability, "
                "and pass automated ingestion checks (including UTF-8 encoding verification and "
                "duplicate-chunk detection) before publication to the shared vector store."
            ),
            "",
            "## 8. Cross-References and Implementation Checklist",
            "",
            "- Verify UTF-8 encoding (no BOM) prior to vector ingestion.",
            "- Preserve `#`, `##`, and `###` heading hierarchy during chunking.",
            "- Attach `document_id`, `code`, `version`, and `track` metadata to every chunk.",
            "- Require human approval (`approve` / `reject` / `edit-and-approve`) before export.",
            "- Include traceable chunk citation tables in all generated DOCX and PDF outputs.",
            "",
            f"*End of Document — {spec.code} ({spec.version}) — {INSTITUTION}*",
        ]
    )

    return "\n".join(sections) + "\n"


def render_scanned_pdf(spec: ScannedPdfSpec, output_path: Path) -> int:
    """Render text strictly onto raster images and save as an image-only PDF."""
    rng = random.Random(spec.filename)
    width, height = 1275, 1650  # US Letter @ 150 DPI
    title_font = _load_font(34)
    heading_font = _load_font(28)
    body_font = _load_font(23)
    footer_font = _load_font(18)

    images: list[Image.Image] = []
    for page_idx, (heading, lines, low_conf) in enumerate(spec.pages, start=1):
        bg = (243, 240, 232) if low_conf else (250, 249, 245)
        img = Image.new("RGB", (width, height), bg)
        draw = ImageDraw.Draw(img)

        # Header band & rule
        draw.text(
            (90, 75),
            f"{INSTITUTION}  |  {spec.code} ({spec.version})",
            fill=(25, 25, 35),
            font=title_font,
        )
        draw.line([(90, 130), (width - 90, 130)], fill=(70, 70, 85), width=3)

        # Page heading
        y = 185
        draw.text((90, y), heading, fill=(20, 20, 30), font=heading_font)
        y += 68

        # Body content wrapped cleanly
        for raw_line in lines:
            wrapped = textwrap.wrap(raw_line, width=68) or [""]
            for line in wrapped:
                text_color = (95, 95, 100) if low_conf else (30, 30, 38)
                draw.text((100, y), line, fill=text_color, font=body_font)
                y += 42
            y += 14

        # Subtle synthetic stamp box on page 1
        if page_idx == 1:
            draw.rectangle([(90, y + 60), (620, y + 170)], outline=(120, 60, 60), width=3)
            draw.text(
                (115, y + 90),
                "SYNTHETIC SCANNED ARCHIVE",
                fill=(120, 60, 60),
                font=heading_font,
            )
            draw.text(
                (115, y + 130),
                "NO EMBEDDED TEXT LAYER (OCR TEST)",
                fill=(120, 60, 60),
                font=footer_font,
            )

        # Footer
        draw.line([(90, height - 110), (width - 90, height - 110)], fill=(120, 120, 130), width=1)
        note = " [degraded scan sample]" if low_conf else ""
        draw.text(
            (90, height - 88),
            f"{spec.title} — Page {page_idx} of {len(spec.pages)}{note}",
            fill=(90, 90, 100),
            font=footer_font,
        )

        # Simulate real scan imperfections on flagged low-confidence pages
        if low_conf:
            for _ in range(1800):
                px = rng.randint(0, width - 1)
                py = rng.randint(0, height - 1)
                shade = rng.randint(150, 215)
                img.putpixel((px, py), (shade, shade, shade))
            img = img.rotate(
                rng.uniform(-1.1, 1.1),
                resample=Image.Resampling.BICUBIC,
                fillcolor=bg,
            )
            img = img.filter(ImageFilter.GaussianBlur(radius=0.8))

        images.append(img.convert("RGB"))

    first, *rest = images
    first.save(output_path, "PDF", resolution=150.0, save_all=True, append_images=rest)
    return len(images)


def main() -> None:
    MD_DIR.mkdir(parents=True, exist_ok=True)
    PDF_DIR.mkdir(parents=True, exist_ok=True)

    total_md_words = 0
    total_md_pages = 0
    for spec in MD_SPECS:
        filename = f"{spec.code}-{spec.slug}-{spec.version}.md"
        path = MD_DIR / filename
        content = build_markdown_document(spec)
        path.write_text(content, encoding="utf-8", newline="\n")
        words = len(content.split())
        est_pages = max(1, math.ceil(words / WORDS_PER_PAGE))
        total_md_words += words
        total_md_pages += est_pages

    total_pdf_pages = 0
    for pdf_spec in PDF_SPECS:
        pdf_path = PDF_DIR / pdf_spec.filename
        total_pdf_pages += render_scanned_pdf(pdf_spec, pdf_path)

    total_docs = len(MD_SPECS) + len(PDF_SPECS)
    total_pages = total_md_pages + total_pdf_pages

    print("=== Nile Valley Technical Academy — Synthetic Corpus Summary ===")
    print(f"Markdown documents     : {len(MD_SPECS)} ({MD_DIR.relative_to(BASE_DIR)})")
    print(f"Markdown total words   : {total_md_words:,}")
    print(f"Markdown est. pages    : {total_md_pages} (@ {WORDS_PER_PAGE} words/page)")
    print(f"Scanned PDF documents  : {len(PDF_SPECS)} ({PDF_DIR.relative_to(BASE_DIR)})")
    print(f"Scanned PDF pages      : {total_pdf_pages} (image-only, no text layer)")
    print(f"TOTAL DOCUMENTS        : {total_docs}")
    print(f"TOTAL PAGES (est+act)  : {total_pages}")

    if total_docs != 32:
        raise SystemExit(f"Expected 32 documents, got {total_docs}")
    if total_pages < 150:
        raise SystemExit(f"Expected >= 150 pages, got {total_pages}")


if __name__ == "__main__":
    main()
