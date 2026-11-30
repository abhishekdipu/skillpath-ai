# Learning plan PLAN-EK-d65ffea8d5 v1 - Work-Stack / PoC Shift

- **Employee key:** `EK-d65ffea8d5` (pseudonymised)  
- **Target:** POC-5202  |  **Status:** PENDING_APPROVAL (approval by poc_manager)  
- **Trigger:** batch  |  **Plan start:** 2026-12-07  |  **Capacity:** 8 h/week  
- **JD match:** 0.1111  |  **Gaps:** API Design +3, Amazon Bedrock +3, AWS Fundamentals +2, Prompt Engineering +3, Python +2, Retrieval-Augmented Generation +3  
- **Unsaid (not in JD):** -  
- **Not coverable by catalogue (flag to L&D):** -  
- **Timeline:** ON_TRACK (deadline 2027-02-08)

| # | Module | Priority | Hours | Start | End | Evaluation | Pass ≥ | Reviewers | Checkpoint |
|---|--------|----------|------:|-------|-----|------------|-------:|-----------|------------|
| 1 | M18 API Design for AI Services | core | 4 | 2026-12-07 | 2026-12-09 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-ENG-03, poc_manager:POC-MGR-06 | 2026-12-11 |
| 2 | M04 Python for Data Engineering | core | 6 | 2026-12-10 | 2026-12-15 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-PY-01, poc_manager:POC-MGR-06 | 2026-12-17 |
| 3 | M15 GenAI & Prompt Engineering Basics | core | 4 | 2026-12-16 | 2026-12-18 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-AI-01, poc_manager:POC-MGR-06 | 2026-12-22 |
| 4 | M14 AWS Cloud Fundamentals | core | 6 | 2026-12-21 | 2026-12-24 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-CLOUD-01, poc_manager:POC-MGR-06 | 2026-12-28 |
| 5 | M16 Amazon Bedrock Hands-on | core | 8 | 2026-12-25 | 2026-12-31 | poc_demo (RB-DEMO v1.0) | 70 | poc_manager:POC-MGR-06, sme_assessor:SME-AI-01 | 2027-01-04 |
| 6 | M17 RAG Patterns | core | 6 | 2027-01-01 | 2027-01-06 | poc_demo (RB-DEMO v1.0) | 70 | poc_manager:POC-MGR-06, sme_assessor:SME-AI-02 | 2027-01-08 |

**Evaluation tasks**

- **M18**: Publish an OpenAPI spec and implement two endpoints with validation and error contracts.
- **M04**: Build a tested Python ingestion script with logging, retries and type hints.
- **M15**: Design and evaluate three prompt variants for a summarisation task with a small test set.
- **M14**: Deploy a Lambda behind API Gateway with least-privilege IAM and S3 access.
- **M16**: Demo a Bedrock-backed summarisation service with guardrails and cost estimate.
- **M17**: Demo RAG over the policy corpus with retrieval-quality metrics (hit-rate@5) and citations.
