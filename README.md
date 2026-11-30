# SkillPath AI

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

## Pipeline stages → code
| # | Stage | Package (`backend/src/skillpath/…`) |
|---|-------|---------|
| 1 | Ingestion (Bronze, retries, audit log) | `ingestion` |
| 2 | Quality gates, PII masking, pseudonymisation (Silver / Quarantine) | `quality_gates` |
| 3 | Storage layers (OLAP · Vector · OLTP) | `storage` |
| 4 | Feature store + registry | `features` |
| 5 | Plan & evaluation generation | `plan_engine` |
| 6 | Fairness audit | `features/fairness.py` |
| 7 | Event-driven schedule recalculation | `schedule_events` |
| – | Orchestration, versioning, drift | `orchestration` |
| – | HTTP API | `api` |

## Web UI pages
| Page | Shows |
|------|-------|
| Pipeline run | Run batch / batch + events, stage status & timings, versions, drift triggers, manifest |
| Quality gates | Pass vs quarantine, every issue with severity + fallback, lineage, masked stored record |
| Plans & evaluation | Gantt timeline, skill-gap bars, unsaid requirements with provenance, module + rubric table, approve/reject |
| Schedule change | Submit an event live → before/after Gantt, diff table, AT_RISK options, event history |
| Role-based view | Same record as two roles see it (RBAC / DPDP) |
| Feature store | Feature values + registry metadata, skew & leakage guard results, vector search |

See **[PLAN.md](PLAN.md)** for the design and rubric mapping, and **[TODO.md](TODO.md)** for open work.
