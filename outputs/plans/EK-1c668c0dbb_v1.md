# Learning plan PLAN-EK-1c668c0dbb v1 - Work-Stack / PoC Shift

- **Employee key:** `EK-1c668c0dbb` (pseudonymised)  
- **Target:** POC-5201  |  **Status:** PENDING_APPROVAL (approval by poc_manager)  
- **Trigger:** batch  |  **Plan start:** 2026-12-07  |  **Capacity:** 5 h/week  
- **JD match:** 0.2  |  **Gaps:** Apache Airflow +3, AWS Fundamentals +1, dbt +3, Python +2, Apache Spark +3  
- **Unsaid (not in JD):** -  
- **Not coverable by catalogue (flag to L&D):** -  
- **Timeline:** AT_RISK (deadline 2027-01-25)

| # | Module | Priority | Hours | Start | End | Evaluation | Pass ≥ | Reviewers | Checkpoint |
|---|--------|----------|------:|-------|-----|------------|-------:|-----------|------------|
| 1 | M03 Advanced SQL & Data Modeling | core | 8 | 2026-12-07 | 2026-12-16 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-DATA-02, poc_manager:POC-MGR-09 | 2026-12-18 |
| 2 | M19 dbt Fundamentals | core | 5 | 2026-12-17 | 2026-12-23 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-DATA-02, poc_manager:POC-MGR-09 | 2026-12-25 |
| 3 | M04 Python for Data Engineering | core | 6 | 2026-12-24 | 2026-12-31 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-PY-01, poc_manager:POC-MGR-09 | 2027-01-04 |
| 4 | M05 Airflow Fundamentals | core | 6 | 2027-01-01 | 2027-01-08 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-DATA-03, poc_manager:POC-MGR-09 | 2027-01-12 |
| 5 | M06 Airflow in Production | core | 8 | 2027-01-11 | 2027-01-20 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-DATA-03, poc_manager:POC-MGR-09 | 2027-01-22 |
| 6 | M07 Spark Essentials | core | 10 | 2027-01-21 | 2027-02-03 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-DATA-04, poc_manager:POC-MGR-09 | 2027-02-05 |
| 7 | M14 AWS Cloud Fundamentals | supplementary | 6 | 2027-02-04 | 2027-02-11 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-CLOUD-01, poc_manager:POC-MGR-09 | 2027-02-15 |

**⚠ At risk - options for the PoC manager:**
- Increase learning allocation to 8.0 h/week
- Defer supplementary modules: M14
- System does not drop modules or change allocations automatically; PoC manager decides.

**Evaluation tasks**

- **M03**: Design a star schema for the HR-learning mart and tune two slow queries with explain plans.
- **M19**: Build three dbt models with tests and docs on the training warehouse.
- **M04**: Build a tested Python ingestion script with logging, retries and type hints.
- **M05**: Author a DAG with three dependent tasks, retries and an SLA alert.
- **M06**: Productionise the team's nightly DAG: backfills, sensors, idempotent tasks and a failure runbook.
- **M07**: Rewrite a pandas job in PySpark, partition the output and explain the physical plan.
- **M14**: Deploy a Lambda behind API Gateway with least-privilege IAM and S3 access.
