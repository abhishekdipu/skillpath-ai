# Learning plan PLAN-EK-01fac7f3d4 v1 - New-Hire Onboarding

- **Employee key:** `EK-01fac7f3d4` (pseudonymised)  
- **Target:** ROLE-DE-II  |  **Status:** PENDING_APPROVAL (approval by reporting_manager)  
- **Trigger:** batch  |  **Plan start:** 2026-12-07  |  **Capacity:** 6 h/week  
- **JD match:** 0.381  |  **Gaps:** Apache Airflow +2, Git & Team Workflow +3, Observability +2, Python +2, Apache Spark +2, SQL +2  
- **Unsaid (not in JD):** -  
- **Not coverable by catalogue (flag to L&D):** -  
- **Timeline:** ON_TRACK

| # | Module | Priority | Hours | Start | End | Evaluation | Pass ≥ | Reviewers | Checkpoint |
|---|--------|----------|------:|-------|-----|------------|-------:|-----------|------------|
| 1 | M01 Git & Team Workflow | core | 4 | 2026-12-07 | 2026-12-10 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-ENG-01 | 2026-12-14 |
| 2 | M02 SQL Foundations | core | 6 | 2026-12-11 | 2026-12-17 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-DATA-02 | 2026-12-21 |
| 3 | M03 Advanced SQL & Data Modeling | core | 8 | 2026-12-18 | 2026-12-28 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-DATA-02 | 2026-12-30 |
| 4 | M04 Python for Data Engineering | core | 6 | 2026-12-29 | 2027-01-04 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-PY-01 | 2027-01-06 |
| 5 | M05 Airflow Fundamentals | core | 6 | 2027-01-05 | 2027-01-11 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-DATA-03 | 2027-01-13 |
| 6 | M06 Airflow in Production | core | 8 | 2027-01-12 | 2027-01-20 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-DATA-03 | 2027-01-22 |
| 7 | M07 Spark Essentials | core | 10 | 2027-01-21 | 2027-02-02 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-DATA-04 | 2027-02-04 |
| 8 | M09 Observability & On-call | core | 6 | 2027-02-03 | 2027-02-09 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-SRE-01 | 2027-02-11 |

**Evaluation tasks**

- **M01**: Raise, review and merge a feature-branch PR with a clean commit history and a resolved merge conflict.
- **M02**: Write 10 analytical queries (joins, window functions, CTEs) against the training warehouse.
- **M03**: Design a star schema for the HR-learning mart and tune two slow queries with explain plans.
- **M04**: Build a tested Python ingestion script with logging, retries and type hints.
- **M05**: Author a DAG with three dependent tasks, retries and an SLA alert.
- **M06**: Productionise the team's nightly DAG: backfills, sensors, idempotent tasks and a failure runbook.
- **M07**: Rewrite a pandas job in PySpark, partition the output and explain the physical plan.
- **M09**: Build a Grafana panel for pipeline freshness and handle a simulated P2 incident using the runbook.
