# Tool choices & trade-offs

| Need | Choice | Why | Upgrade path |
|---|---|---|---|
| Language / env | Python 3.11 + `uv` (backend), Node + npm (frontend) | One language per side; reproducible lockfiles (`uv.lock`, `package-lock.json`) | — |
| Layout | `backend/` + `frontend/` + shared `config/`, `data/`, `docs/`, `report/`; root `Makefile` | Each side is self-contained; shared assets aren't owned by one side; one entry point for every command | — |
| Contracts | Pydantic v2 models (`domain/models.py`), extra fields forbidden; TS types generated from OpenAPI | One definition of every record shape, from producer through API to UI | — |
| Raw-input validation | Pydantic schemas + rule checks | Precise, explainable quarantine reasons | Great Expectations for dataset-level checks |
| Bronze / Silver | JSON files per record behind `stores/lake.py` | Human-inspectable in the demo; layout changes in one place | Parquet + Delta / Iceberg on object storage |
| OLAP | DuckDB | Embedded columnar SQL, zero ops | Snowflake / BigQuery |
| OLTP | SQLite | Transactional, zero ops, fast point lookups | Postgres |
| Vector store | TF-IDF (default, deterministic, DVC-tracked) **or ChromaDB** + all-MiniLM-L6-v2 embeddings (`SKILLPATH_VECTOR=chroma`, `vector` extra), with automatic fallback | Dense retrieval finds semantically related docs with no keyword overlap; TF-IDF keeps runs reproducible and dependency-free | Managed vector DB (pgvector / Pinecone) |
| PII | Regex (email, phone, Aadhaar, PAN) + own-name masking | Deterministic, explainable, unit-tested | Microsoft Presidio (NER) |
| Feature store | Registry YAML + one shared compute function; offline DuckDB / online SQLite | Shows the skew-free *pattern* without Feast's infrastructure | Feast |
| Orchestration | Stage registry run by a plain runner, a **Prefect** flow and **DVC** | Zero-dependency default; Prefect adds retries, UI and scheduling; DVC adds incremental, hash-pinned re-runs | Prefect deployments / Airflow |
| Versioning | Git + config versions + manifest input hashes + `dvc.lock` + versioned plans | Any run is reproducible from (git sha, input hashes) | DVC remote for large data |
| Events | `POST /api/events` webhook + file-drop listener, idempotent by `event_id` | Easy to demo live | Kafka / EventBridge consumer |
| API | FastAPI with typed response models, split into routers | Exposes the batch / on-demand / event-driven modes; exact OpenAPI schema | AuthN/Z ([TODO](../TODO.md) B3) |
| UI | React 18 + Vite + TypeScript, no UI framework, hand-rolled Gantt chart | A clear demo of gates, plans and live rescheduling; ~65 kB gzipped | — |
| Unstructured parsing | Rule-based taxonomy extractor with line-level provenance (always) + **optional Claude extractor** (`SKILLPATH_EXTRACTOR=llm`): structured output constrained to the taxonomy, additive, validated, `needs_human_review` | Rules are deterministic and testable; the LLM catches paraphrased needs the synonyms miss, behind a human-review flag; masked text only | — |
| Tests | pytest: unit (pure functions) + integration (pipeline, real API server) + an architecture rule test | Fast feedback, and the layering can't silently erode | CI ([TODO](../TODO.md) D5) |
