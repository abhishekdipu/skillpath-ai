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

## Setup
```bash
uv sync            # creates .venv with Python 3.11
```

## Status
- [x] Phase 0 — repo skeleton
- [ ] Phase 1 — synthetic data
- [ ] Phase 2 — ingestion
- [ ] Phase 3 — quality gates
- [ ] Phase 4 — storage layers
- [ ] Phase 5 — features & registry
- [ ] Phase 6 — plan engine
- [ ] Phase 7 — schedule events
- [ ] Phase 8 — orchestration & versioning
- [ ] Phase 9 — report & demo
