# Architecture

## System overview

![System overview](../report/diagrams/01_system_overview.svg)

Text version:

```
 data/synthetic (sources)                                   runtime/stores (serving layers)
 ┌──────────────────────┐  ┌──────────┐  pass  ┌──────────┐  ┌──────────────────────────────────────────────┐
 │ profiles (24)        │─▶│  BRONZE  │──────▶│  SILVER  │─▶│ OLAP   DuckDB   history, offline features, quality│
 │ catalogue + rubrics  │  │ enveloped│  gate  │ masked,  │  │ VECTOR TF-IDF   JDs, rubrics, modules, KT/PoC docs│
 │ JDs (versioned)      │  │ + sha256 │───┐   │ pseudo-  │  │ OLTP   SQLite   plans, timelines, online features,│
 │ HRMS capacity feeds  │  └──────────┘   │   │ nymised  │  │                 PII vault, approvals, events      │
 │ ad-hoc docs          │                 ▼   └──────────┘  └───────────────┬──────────────────────────────┘
 └──────────────────────┘           QUARANTINE                              ▼
                                   (masked + reasons,     feature store ─▶ planning ─▶ plan vN (PENDING_APPROVAL)
                                    routed to L&D)       (same code offline │                │
                                                          and online)       │   schedule event ─▶ reschedule ─▶ vN+1 + diff
                                                                     fairness audit
 Orchestrators: plain runner · Prefect flow · DVC — all run the same stage registry and write a run manifest
```

## Repository layout
`backend/` (Python) · `frontend/` (React) · `config/` · `data/synthetic/` · `runtime/` (generated, ignored) ·
`report/` · `scripts/` · `docs/` · `dvc.yaml` · `Makefile`. See the [root README](../README.md).

## Backend layers
```
core → domain → governance → stores → pipeline → orchestration → interfaces
```
A module may import only from its own layer or the layers to its left. Inside `pipeline`, stage *sN* may
import only *s1…sN*. `backend/tests/unit/test_architecture.py` enforces both rules.

| Layer | Responsibility |
|---|---|
| `core` | `settings.py` (every path from one root, nothing computed at import), `log.py` (structured JSON-lines + audit log), `io.py` |
| `domain` | `enums.py` (vocabulary), `models.py` (typed contracts), `records.py` (raw input schemas), `catalogue.py` (JD baseline, module selection, ordering, pure), `taxonomy.py` (skills + text extraction) |
| `governance` | `pii.py` (masking, pseudonymisation), `rbac.py` (role-based visibility) |
| `stores` | `lake.py` (Bronze/Silver/Quarantine access), `effective.py` (Silver + durable event log = current state), `oltp.py`, `olap.py`, `vector.py`, `plans.py` (plan repository) |
| `pipeline` | `s1_ingestion` · `s2_quality_gates` · `s3_storage` · `s4_feature_store` · `s5_planning` · `s6_fairness_audit` · `s7_schedule_events` |
| `orchestration` | `stages.py` (registry), `runner.py`, `manifest.py`, `prefect_flow.py`, `drift.py` |
| `interfaces` | `services.py` (the only thing CLI/API call), `cli.py`, `api/` (FastAPI app + routers) |

## Stage contracts
Each stage reads its inputs and writes its outputs through `stores/`. The outputs are validated against typed contracts
(`domain/models.py`), and unknown fields are forbidden.

| # | Stage | Reads | Writes (contract) |
|---|---|---|---|
| 1 | Ingestion | `data/synthetic/**` | Bronze envelopes `{ingest_id, source_path, source_sha256, ingested_at, run_id, payload}` |
| 2 | Quality gates | Bronze | Silver `SilverProfile`, `Schedule`, ad-hoc docs, reference data · quarantine records · PII vault rows |
| 3 | Storage | Silver | OLAP tables, vector index |
| 4 | Feature store | Silver | offline (DuckDB) + online (SQLite) features from one function · feature snapshots |
| 5 | Planning | features, Silver, vector | `Plan` versions (OLTP + OLAP + JSON/MD export) |
| 6 | Fairness audit | Silver, features, plans | fairness report + DVC metrics |
| 7 | Schedule events | `ScheduleEvent`, active plan | updated `Schedule`, `Plan` v(N+1), `Diff` |

## Storage layers

![Storage layers](../report/diagrams/02_storage_layers.svg)

- **Bronze** (`runtime/lake/bronze/`): immutable, enveloped source records with a content hash for lineage.
- **Silver** (`runtime/lake/silver/`): clean, masked, pseudonymised profiles, schedules, ad-hoc docs, reference data, feature snapshots.
- **Quarantine** (`runtime/lake/quarantine/`): failed records (masked) with every issue and its routing.
- **OLAP** (DuckDB): `dim_employee`, `fact_evidence`, `dim_module`, `dim_jd`, `feature_values_offline`, `quality_results`, `plan_history`, `schedule_events`.
- **OLTP** (SQLite): `pii_vault`, `plans` (all versions), `active_plan`, `timeline_items`, `online_features`, `events_processed` (the durable event log, with the full event JSON), `approvals`.
- **Vector / document store**: current JDs, rubrics, module descriptions and masked ad-hoc docs. Planning attaches the most relevant ones to each plan.
  - The **TF-IDF** index is always built; it's deterministic and DVC-tracked.
  - **ChromaDB** with dense all-MiniLM-L6-v2 embeddings is used when `SKILLPATH_VECTOR=chroma` (`uv sync --extra vector`). `open_store()` falls back to TF-IDF if Chroma is unavailable.

## Interfaces
- **CLI** (`skillpath …`) and **HTTP API** (`/api/*`, OpenAPI at `/docs`). Both sit on `interfaces/services.py`.
- **API routers:** `system` (health, meta, registry, search, roles), `runs`, `quality`, `employees`, `events`.
- **Frontend:** its TypeScript types are generated from the OpenAPI schema (`make types`), and its vocabulary comes from `GET /api/meta`.

## Orchestration, versioning, drift
- **One stage registry, three orchestrators:**
  - the plain runner (`make run`): fail-fast, stage timings, logs;
  - Prefect (`make flow`): task retries on ingestion, per-task state and UI;
  - DVC (`make dvc`): re-runs only stages whose data, code or config changed.
- **Run manifest** (`runtime/outputs/runs/<run_id>/manifest.json`): git commit, rules/features/RBAC versions, sha256 of every input and config file, per-stage status/duration/result, and a drift snapshot.
- **Versioning:**
  - git for code, config and data;
  - `dvc.lock` for stage input/output hashes;
  - config files carry versions (`rules_version`, `registry_version`, `rbac_version`, `taxonomy_version`, catalogue and rubric versions);
  - every plan is versioned with its parent.
- **Drift triggers** (`orchestration/drift.py`, thresholds in `config/rules.yaml`):

  | Trigger | Action |
  |---|---|
  | JD version change | re-run gap features, L&D review |
  | Mean JD-match distribution shift | recalibrate scoring rules |
  | Unknown tech-term ratio in notes | extend the taxonomy for new stacks or PoCs |
  | Recurring schedule slippage | lower default capacity, flag overloaded teams |
