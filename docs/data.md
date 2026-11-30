# Synthetic data (`data/synthetic/`)

All employee data is synthetic. Names, emails and phone numbers are fictional, and the domain is `example.com`.

## Showcase cases (hand-written)

| File | Case |
|---|---|
| `profiles/case1_new_hire.json` | **E1001** onboarding: resume, interview positives and gaps, JD v3, Week-1 unsaid notes (SSIS ownership, on-call, Finance status mail) |
| `profiles/case2_promotion.json` | **E2002** SDE-III → Tech Lead: competency matrix, 2 appraisals, 360, project history, committee notes (restricted), **future outcome labels (leakage bait)** |
| `profiles/case3_poc_shift.json` | **E3003** Java developer → Amazon Bedrock / RAG PoC: current vs target stack, deadline |
| `profiles/case4_malformed.json` | **E4004** missing JD version, PII in free text, out-of-range level, negative experience, 5-vs-1 rating conflict, notes dated before joining, no schedule feed |

## Generated population
`scripts/generate_synthetic.py` (`make data`) is deterministic (seed 42). It adds 20 employees across the three tracks,
covering:
- variety in shift pattern and leave (for the fairness audit);
- two employees without an HRMS feed (fallback path);
- one superseded-JD record (WARN and re-pin);
- two more malformed records.

## Reference data

| File | Content |
|---|---|
| `catalogue/modules.json` | 19 modules: skills/levels taught, hours, prerequisites, rubric, evaluation task (`catalogue_version`) |
| `catalogue/rubrics.json` | 4 versioned rubric templates (hands-on, quiz+task, behavioural, PoC demo) with weights, pass thresholds and reviewer roles |
| `catalogue/skills.json` | Skill taxonomy + synonyms used by the text extractor (`taxonomy_version`) |
| `catalogue/sme_directory.json` | SME assessor per skill |
| `roles/jds.json` | Versioned JDs (DE-II v2 superseded / v3 current, SDE-II, SDE-III, Tech Lead) |
| `schedules/capacity*.json` | HRMS feeds: baseline learning hours, shift pattern, leave / shift calendar |
| `events/*.json` | EVT-001 release crunch · EVT-002 client travel · EVT-003 PoC deadline pulled in |
| `adhoc/*.md` | KT document (contains an email → masked), meeting notes, PoC guide, with front-matter metadata |
