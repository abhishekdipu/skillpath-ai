# SkillPath AI

End-to-end data & feature pipeline for an AI-enabled **L&D Competency, Onboarding & Career Progression System**
(Architecting AI Systems — Assignment 1).

SkillPath AI ingests employee, role, learning-catalogue and schedule data, validates it through quality gates,
engineers skill-gap and capacity features, generates prerequisite-ordered training plans with evaluation rubrics,
and re-schedules plans automatically when an employee's workload changes. **AI recommends; humans approve.**

## Tracks supported
1. New-Hire Onboarding
2. Internal Promotion & Role Growth
3. Work-Stack / Temporary Assignment / PoC Shift

## Pipeline stages → code
| # | Stage | Package |
|---|-------|---------|
| 1 | Ingestion (Bronze, retries, audit log) | `src/skillpath/ingestion` |
| 2 | Quality gates, PII masking, RBAC (Silver / Quarantine) | `src/skillpath/quality_gates` |
| 3 | Storage layers (OLAP · Vector · OLTP) | `src/skillpath/storage` |
| 4 | Feature engineering + feature registry | `src/skillpath/features` |
| 5 | Plan & evaluation generation | `src/skillpath/plan_engine` |
| 6 | Event-driven schedule recalculation | `src/skillpath/schedule_events` |
| 7 | Orchestration, versioning, drift monitoring | `src/skillpath/orchestration` |
| – | HTTP API (FastAPI) | `src/skillpath/api` |
| – | Web UI (React + Vite + TS) | `ui/` |

## Layout
```
data/        synthetic/ (source inputs) · bronze/ · silver/ · quarantine/ · warehouse/ · oltp/ · vector/
src/         skillpath package (one sub-package per stage)
outputs/     generated plans (v1, v2, ...) and timeline diffs
logs/        run logs
report/      architecture report + diagrams
tests/       unit tests
scripts/     helper scripts
```

## Quick start
```bash
uv sync                                   # creates .venv with Python 3.11
uv run skillpath run --with-events        # full pipeline + replay sample schedule-change events
uv run pytest -q                          # quality gates, leakage, skew, fairness, scheduling tests
bash scripts/demo.sh                      # guided demo walkthrough
```

Outputs: plans in `outputs/plans/` (JSON + Markdown), timeline diffs in `outputs/diffs/`,
quarantined records in `data/quarantine/`, run manifests in `outputs/runs/`, logs in `logs/`,
fairness report in `outputs/governance/`. Curated, git-versioned copies: **`report/sample_outputs/`**
(refresh with `uv run skillpath export-samples`).

## Orchestration & versioning
```bash
uv sync --extra orchestration --extra versioning
uv run skillpath flow --with-events       # same stages as a Prefect flow (task retries, per-task state)
uv run prefect server start               # optional Prefect UI at http://127.0.0.1:4200
uv run dvc repro                          # DVC pipeline: re-runs only stages whose data/code/config changed
uv run dvc metrics show                   # fairness metrics tracked per commit
uv run python scripts/generate_synthetic.py   # deterministic synthetic population (seed 42)
```

## Web UI (React + FastAPI)
```bash
uv run skillpath run --with-events        # make sure data exists
uv run skillpath-api                      # API on http://localhost:8000  (OpenAPI docs: /docs)
cd ui && npm install && npm run dev       # UI on http://localhost:5173 (proxies /api to :8000)
```
Single-process demo: `cd ui && npm run build`, then `uv run skillpath-api` serves the UI at http://localhost:8000.

| Page | Shows |
|------|-------|
| Pipeline run | Run batch / batch + events, stage status & timings, versions, drift triggers, manifest |
| Quality gates | Pass vs quarantine, every issue with severity + fallback, lineage, masked stored record |
| Plans & evaluation | Gantt timeline, skill-gap bars, unsaid requirements with provenance, module + rubric table, approve/reject |
| Schedule change | Submit an event live → before/after Gantt, diff table, AT_RISK options, event history |
| Role-based view | Same record as two roles see it (RBAC / DPDP) |
| Feature store | Feature values + registry metadata, skew & leakage guard results, vector search |

See **[PLAN.md](PLAN.md)** for the design and rubric mapping, and **[TODO.md](TODO.md)** for open work.

## Status
- [x] Phase 0 — repo skeleton
- [x] Phase 1 — synthetic data (4 cases, catalogue, rubrics, JDs, schedules, events, adhoc docs)
- [x] Phase 2 — ingestion (Bronze envelopes, retries, audit log)
- [x] Phase 3 — quality gates (schema, mandatory, JD version, conflicts, temporal, PII, RBAC)
- [x] Phase 4 — storage layers (DuckDB OLAP, SQLite OLTP, TF-IDF vector store)
- [x] Phase 5 — features & registry (point-in-time, skew check, fairness invariance)
- [x] Phase 6 — plan engine (prerequisite-ordered plans + evaluation rubrics + reviewers)
- [x] Phase 7 — schedule events (event-driven reschedule + versioned diffs)
- [ ] Phase 8 — orchestration & versioning (own orchestrator + manifests done; Prefect + DVC pending)
- [ ] Phase 9 — report & demo
