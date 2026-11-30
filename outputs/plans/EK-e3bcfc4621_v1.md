# Learning plan PLAN-EK-e3bcfc4621 v1 - New-Hire Onboarding

- **Employee key:** `EK-e3bcfc4621` (pseudonymised)  
- **Target:** ROLE-DE-II  |  **Status:** PENDING_APPROVAL (approval by reporting_manager)  
- **Trigger:** batch  |  **Plan start:** 2026-12-07  |  **Capacity:** 6 h/week  
- **JD match:** 0.6667  |  **Gaps:** Data Modeling +1, dbt +2, Git & Team Workflow +2, Python +2, SQL +2, Stakeholder Management +2  
- **Unsaid (not in JD):** dbt, Stakeholder Management  
- **Not coverable by catalogue (flag to L&D):** -  
- **Timeline:** ON_TRACK

| # | Module | Priority | Hours | Start | End | Evaluation | Pass ≥ | Reviewers | Checkpoint |
|---|--------|----------|------:|-------|-----|------------|-------:|-----------|------------|
| 1 | M01 Git & Team Workflow | core | 4 | 2026-12-07 | 2026-12-10 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-ENG-01 | 2026-12-14 |
| 2 | M02 SQL Foundations | core | 6 | 2026-12-11 | 2026-12-24 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-DATA-02 | 2026-12-28 |
| 3 | M03 Advanced SQL & Data Modeling | core | 8 | 2026-12-25 | 2027-01-04 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-DATA-02 | 2027-01-06 |
| 4 | M04 Python for Data Engineering | core | 6 | 2027-01-05 | 2027-01-11 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-PY-01 | 2027-01-13 |
| 5 | M11 Stakeholder Management | core | 5 | 2027-01-12 | 2027-01-18 | scenario_roleplay (RB-BEHAV v1.2) | 65 | reporting_manager:MGR-21, mentor:MEN-04 | 2027-01-20 |
| 6 | M19 dbt Fundamentals | core | 5 | 2027-01-19 | 2027-01-25 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-DATA-02 | 2027-01-27 |

**Evaluation tasks**

- **M01**: Raise, review and merge a feature-branch PR with a clean commit history and a resolved merge conflict.
- **M02**: Write 10 analytical queries (joins, window functions, CTEs) against the training warehouse.
- **M03**: Design a star schema for the HR-learning mart and tune two slow queries with explain plans.
- **M04**: Build a tested Python ingestion script with logging, retries and type hints.
- **M11**: Run a mock status review with a 'difficult' stakeholder and send a written status update.
- **M19**: Build three dbt models with tests and docs on the training warehouse.
