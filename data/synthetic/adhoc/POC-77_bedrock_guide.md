---
doc_id: POC-77-GUIDE
doc_type: poc_guide
employee_id: E3003
date: 2026-11-29
author_role: poc_manager
---
# PoC guide: GenAI claims summarisation on Amazon Bedrock
- Use Amazon Bedrock with a Claude model for summarisation; set guardrails for PII.
- Retrieval over the policy corpus with embeddings and vector search (RAG); report hit-rate@5.
- Expose summarise and ask endpoints as a REST API with an OpenAPI contract.
- Track token cost per claim; IAM least privilege on S3 buckets.
