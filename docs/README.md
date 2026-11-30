# SkillPath AI — Documentation

| Doc | Covers | Rubric component |
|---|---|---|
| [conops.md](conops.md) | Personas, human–AI posture, must-not-do rules, run modes, metrics | Problem formulation & CONOPS (15%) |
| [architecture.md](architecture.md) | System diagram, layers, stage contracts, storage layers, orchestration, versioning, drift | Data pipeline (30%) · Versioning & orchestration (15%) |
| [data-governance.md](data-governance.md) | Quality gates, quarantine, PII masking, pseudonymisation, RBAC, DPDP Act mapping | Data pipeline & quality gates (30%) |
| [feature-store.md](feature-store.md) | Features, offline/online store, leakage, skew and fairness safeguards | Feature store & skew/leakage prevention (20%) |
| [planning-and-events.md](planning-and-events.md) | Plan + evaluation generation, scheduler, event-driven rescheduling, results | Plan, evaluation & schedule engine (20%) |
| [data.md](data.md) | Synthetic dataset: showcase cases, generated population, catalogue, events | All |
| [decisions.md](decisions.md) | Tool choices, trade-offs, upgrade paths | Tool justification (15%) |

Open work lives in [../TODO.md](../TODO.md). Commands are in the [root README](../README.md).

## Rubric → evidence in the repo

| Rubric component | Where to look |
|---|---|
| Problem formulation & CONOPS | `docs/conops.md`, `config/rbac.yaml`, `PENDING_APPROVAL` status on every plan version |
| Data pipeline & quality gates | `backend/src/skillpath/pipeline/s1_ingestion … s3_storage`, `stores/`, `report/sample_outputs/quarantine/`, `tests/integration/test_quality_gates.py` |
| Feature store & skew/leakage | `pipeline/s4_feature_store/`, `config/feature_registry.yaml`, `tests/unit/test_guards_and_models.py`, `tests/integration/test_features.py`, `pipeline/s6_fairness_audit/` |
| Plan, evaluation & schedule engine | `pipeline/s5_planning/`, `pipeline/s7_schedule_events/`, `report/sample_outputs/{plans,diffs}/` |
| Versioning, orchestration & demo | `orchestration/` (plain runner + Prefect), `dvc.yaml`/`dvc.lock`, run manifests, `scripts/demo.sh`, web UI, git history |
