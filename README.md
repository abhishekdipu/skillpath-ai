# SkillPath AI

[![CI](https://github.com/abhishekdipu/skillpath-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/abhishekdipu/skillpath-ai/actions/workflows/ci.yml)

End-to-end data & feature pipeline for an AI-enabled **L&D Competency, Onboarding & Career Progression System**
(Architecting AI Systems — Assignment 1).

SkillPath AI:
- ingests employee, role, learning-catalogue and schedule data
- validates it through quality gates
- engineers skill-gap and capacity features
- generates prerequisite-ordered training plans with evaluation rubrics
- re-schedules plans automatically when an employee's workload changes

**AI recommends; humans approve.**

Tracks: **New-Hire Onboarding** · **Internal Promotion** · **Work-Stack / PoC Shift**

## Repository layout
```
backend/            Python package `skillpath`: pipeline + orchestrators + FastAPI   (uv, pyproject.toml)
frontend/           React + Vite + TypeScript UI                                      (npm, package.json)
config/             versioned rules · feature registry · RBAC policy      (shared, read by the backend)
data/synthetic/     source inputs: 4 showcase cases + generated population, catalogue, JDs, schedules, events
runtime/            ALL generated state - lake (bronze/silver/quarantine), stores, events, outputs, logs  (git-ignored)
report/             report sources, diagrams/, sample_outputs/ (curated, versioned evidence)
scripts/            demo.sh · generate_synthetic.py
dvc.yaml/dvc.lock   DVC pipeline (stage deps/outs + pinned hashes)
Makefile            one entry point for every command
```

## Quick start
```bash
make setup      # backend (uv, Python 3.11) + frontend (npm) dependencies
make run        # full pipeline + replay the sample schedule-change events
make test       # backend tests
make dev        # API on :8000 + UI on :5173 together
make demo       # guided 5-minute walkthrough
make help       # every target
```

| Command | What it does |
|---|---|
| `make run` / `make run-batch` | Plain orchestrator: ingestion → quality gates → storage → feature store → plans → fairness audit (→ events) |
| `make flow` | Same stages as a **Prefect** flow (task retries, per-task state) |
| `make dvc` / `make metrics` | **DVC** pipeline: re-runs only stages whose data/code/config changed; fairness metrics |
| `make api` | FastAPI on http://localhost:8000 (OpenAPI docs at `/docs`; serves `frontend/dist` if built) |
| `make ui` / `make build-ui` | UI dev server on :5173 / production build |
| `make data` | Regenerate the deterministic synthetic population (seed 42) |
| `make samples` | Copy curated evidence into `report/sample_outputs/` |
| `make clean` | Delete `runtime/` |
| `SKILLPATH_EXTRACTOR=llm make run` | Also run the optional Claude extractor on masked notes (needs `uv sync --extra llm` and Anthropic credentials; findings are flagged `needs_human_review`) |
| `SKILLPATH_VECTOR=chroma make run` | Use ChromaDB + all-MiniLM-L6-v2 embeddings for retrieval (needs `uv sync --extra vector`; falls back to TF-IDF) |

## Backend architecture
Layers depend only on the layers to their left. `tests/test_architecture.py` enforces this.

```
core → domain → governance → stores → pipeline → orchestration → interfaces
```

| Layer (`backend/src/skillpath/…`) | Contents |
|---|---|
| `core/` | `settings.py` (all paths from one root), `log.py` (structured + audit log), `io.py` |
| `domain/` | `enums.py` (tracks, event types, statuses), `catalogue.py` (JD baseline, module selection, ordering), `taxonomy.py`, `models.py` |
| `governance/` | `pii.py` (masking, pseudonymisation), `rbac.py` (role-based visibility) |
| `stores/` | `lake.py` (Bronze/Silver/Quarantine), `oltp.py` (SQLite), `olap.py` (DuckDB), `vector.py`, `plans.py` (plan repository) |
| `pipeline/` | one package per stage, numbered in run order (see below) |
| `orchestration/` | `stages.py` (registry), `runner.py`, `manifest.py`, `prefect_flow.py`, `drift.py` |
| `interfaces/` | `cli.py`, `services.py`, `api/` (FastAPI app + routers) |

### Pipeline stages
| # | Stage | Package (`pipeline/…`) |
|---|---|---|
| 1 | Ingestion: Bronze envelopes, retries, audit log | `s1_ingestion` |
| 2 | Quality gates: validate, route to Silver/Quarantine, mask, pseudonymise, reconcile notes | `s2_quality_gates` |
| 3 | Storage: OLAP, Vector and OLTP serving layers | `s3_storage` |
| 4 | Feature store: shared offline/online features, leakage and skew guards | `s4_feature_store` |
| 5 | Planning: modules, schedule, evaluation rubrics | `s5_planning` |
| 6 | Fairness audit: counterfactual invariance, group parity | `s6_fairness_audit` |
| 7 | Schedule events: event-driven reschedule, versioned diffs | `s7_schedule_events` |

## Web UI pages
| Page | Shows |
|------|-------|
| Pipeline run | Run batch / batch + events, stage status & timings, versions, drift triggers, manifest |
| Quality gates | Pass vs quarantine, every issue with severity + fallback, lineage, masked stored record |
| Plans & evaluation | Gantt timeline, skill-gap bars, unsaid requirements with provenance, module + rubric table, approve/reject |
| Schedule change | Submit an event live → before/after Gantt, diff table, AT_RISK options, event history |
| Role-based view | Same record as two roles see it (RBAC / DPDP) |

The sidebar **"Viewing as"** switcher sets the caller role. Every page and action is authorised per role; see [docs/data-governance.md](docs/data-governance.md#api-access-control-configrbacyaml--api_access).
| Feature store | Feature values + registry metadata, skew & leakage guard results, vector search |

Design docs: **[docs/](docs/README.md)** (CONOPS, architecture, governance, feature store, planning, data, decisions). Open work: **[TODO.md](TODO.md)**.
