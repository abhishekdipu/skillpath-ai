# Learning plan PLAN-EK-07ffb5e6be v1 - Work-Stack / PoC Shift

- **Employee key:** `EK-07ffb5e6be` (pseudonymised)  
- **Target:** POC-5203  |  **Status:** PENDING_APPROVAL (approval by poc_manager)  
- **Trigger:** batch  |  **Plan start:** 2026-12-07  |  **Capacity:** 4 h/week  
- **JD match:** 0.0556  |  **Gaps:** API Design +3, Amazon Bedrock +3, AWS Fundamentals +3, Prompt Engineering +3, Python +2, Retrieval-Augmented Generation +3  
- **Unsaid (not in JD):** -  
- **Not coverable by catalogue (flag to L&D):** -  
- **Timeline:** ON_TRACK (deadline 2027-03-01)

| # | Module | Priority | Hours | Start | End | Evaluation | Pass ≥ | Reviewers | Checkpoint |
|---|--------|----------|------:|-------|-----|------------|-------:|-----------|------------|
| 1 | M14 AWS Cloud Fundamentals | core | 6 | 2026-12-07 | 2026-12-16 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-CLOUD-01, poc_manager:POC-MGR-01 | 2026-12-18 |
| 2 | M18 API Design for AI Services | core | 4 | 2026-12-17 | 2026-12-23 | hands_on_task (RB-HANDSON v2.1) | 70 | sme_assessor:SME-ENG-03, poc_manager:POC-MGR-01 | 2026-12-25 |
| 3 | M04 Python for Data Engineering | core | 6 | 2027-01-04 | 2027-01-13 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-PY-01, poc_manager:POC-MGR-01 | 2027-01-15 |
| 4 | M15 GenAI & Prompt Engineering Basics | core | 4 | 2027-01-14 | 2027-01-25 | quiz_plus_task (RB-QUIZTASK v1.4) | 75 | sme_assessor:SME-AI-01, poc_manager:POC-MGR-01 | 2027-01-27 |
| 5 | M16 Amazon Bedrock Hands-on | core | 8 | 2027-01-26 | 2027-02-08 | poc_demo (RB-DEMO v1.0) | 70 | poc_manager:POC-MGR-01, sme_assessor:SME-AI-01 | 2027-02-10 |
| 6 | M17 RAG Patterns | core | 6 | 2027-02-09 | 2027-02-18 | poc_demo (RB-DEMO v1.0) | 70 | poc_manager:POC-MGR-01, sme_assessor:SME-AI-02 | 2027-02-22 |

**Evaluation tasks**

- **M14**: Deploy a Lambda behind API Gateway with least-privilege IAM and S3 access.
- **M18**: Publish an OpenAPI spec and implement two endpoints with validation and error contracts.
- **M04**: Build a tested Python ingestion script with logging, retries and type hints.
- **M15**: Design and evaluate three prompt variants for a summarisation task with a small test set.
- **M16**: Demo a Bedrock-backed summarisation service with guardrails and cost estimate.
- **M17**: Demo RAG over the policy corpus with retrieval-quality metrics (hit-rate@5) and citations.
