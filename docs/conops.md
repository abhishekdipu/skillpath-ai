# Concept of Operations (CONOPS)

## Problem
Enterprise L&D runs on static, generic catalogues that don't match day-to-day job demands. SkillPath AI builds a
**personalised, prerequisite-ordered training plan with objective post-training evaluation criteria**, and
**re-schedules it automatically** when the employee's work schedule changes. It covers three employee transitions:

| Track | Inputs |
|---|---|
| **New-Hire Onboarding** | Resume, interview positives and improvement areas, JD, **Week-1 "unsaid" expectations** (undocumented handoffs, legacy tools, informal stakeholder expectations) |
| **Internal Promotion** | Target-role JD and competency matrix, past appraisals, project history, 360° / mentor feedback |
| **Work-Stack / PoC Shift** | Current stack, PoC / assignment brief, target platform, tight delivery window |

## Personas

| Persona | Uses the system to… | Can see (RBAC) |
|---|---|---|
| Employee | View own plan, timeline and evaluation tasks | Own plan + own calendar |
| Reporting / hiring manager | Approve plans, sign off behavioural evaluations | Plan; appraisal notes (reporting) or interview notes (hiring); calendar as busy/free only |
| PoC manager | Approve PoC plans, decide on AT_RISK options | Plan, busy/free |
| L&D partner | Work the quarantine queue, calibrate conflicting feedback, curate the catalogue | Plan, busy/free |
| SME assessor | Run hands-on evaluations against rubrics | Plan only |
| Promotion committee | Read readiness evidence | Plan, appraisals, committee inputs |
| DPO | Handle data-principal requests (access, correction, erasure) | PII vault only |

## Human–AI interaction posture
**AI recommends and drafts; humans review and approve.**
- Every plan version, including every automatic reschedule, is created as `PENDING_APPROVAL`.
- A named human approves or rejects it (`make` → UI "Approve", or `skillpath approve`). The decision is stored with role, id and comment.

### Must-not-do boundaries
The system must never:
- auto-approve a promotion, or treat a plan as a promotion decision;
- auto-fail probation: a failed evaluation produces a remediation proposal (`on_fail`), not a verdict;
- drop modules or change someone's allocation when a deadline is at risk (it presents options to the PoC manager);
- use shift pattern, rotational duty or approved leave to score people. Those only move dates, and this is proven by the fairness audit;
- expose interview notes, committee inputs or calendar details outside the roles allowed to see them;
- use future outcomes (promotion results, post-training scores) as features.

## Operational constraints
- Personal data falls under the DPDP Act 2023 (see [data-governance.md](data-governance.md)).
- Learning time is limited (typically 1.5–10 h/week) and competes with delivery.
- Plans must respect prerequisites.
- Source data is messy: free-text notes, conflicting feedback, missing feeds, outdated JD versions.

## Run modes

| Mode | When | How |
|---|---|---|
| **Batch** | Pre-joining preparation, quarterly promotion sweeps | `make run` · `POST /api/runs` · Prefect flow · `dvc repro` |
| **On-demand** | After a Week-1 check-in, a promotion nomination, PoC tagging | `skillpath plan <id>` · `POST /api/employees/{id}/plan` |
| **Event-driven** | HRMS leave/shift change, release crunch, client travel, PoC deadline shift | `POST /api/events` (webhook) · `skillpath event <file>` · `skillpath listen` |

## Success metrics

| Type | Metric | How it is measured |
|---|---|---|
| Business | Plan relevance | Share of modules traceable to a JD / unsaid gap. 100% by construction, since every item carries a `reason`. A reviewer rating is captured on approval |
| Business | Skill lift after training | Σ (level demonstrated by passed module evaluations − baseline level), measured by stage 8 (`GET /api/employees/{id}/evaluations`) |
| ML/AI | Rubric clarity | Every module has task + weighted criteria + pass threshold + named reviewer (test-enforced) |
| ML/AI | Extraction quality | Precision of unsaid-requirement extraction on labelled synthetic notes |
| NFR | Schedule-update latency | `latency_ms` per event (≈15 ms locally), stored in OLTP `events_processed` and OLAP `schedule_events` |
| NFR | Fairness parity | Counterfactual invariance pass rate (1.0 over 21 employees) + group parity by shift / leave |
| NFR | Auditability | 100% of records carry lineage (source sha256); append-only audit log; run manifests |
