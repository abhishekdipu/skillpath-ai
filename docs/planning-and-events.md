# Plan, evaluation & schedule engine

## Plan generation (stage 5: `pipeline/s5_planning/`)
1. **Requirements.** The formal baseline (pinned JD version, or the PoC target stack), plus *unsaid* requirements from notes and docs, plus levels raised by notes. Ownership language → level 3; a mention → level 2.
2. **Module selection** (`domain/catalogue.py`, pure):
   - pick the smallest level-step modules first, per gap;
   - add unmet prerequisites, and skip prerequisites the learner already satisfies;
   - flag skills no catalogue module can reach to L&D.
3. **Ordering:** a topological sort (Kahn), with ties broken by gap severity. A prerequisite of a core module is itself core.
4. **Scheduling** (`scheduler.py`):
   - capacity is counted in minutes per working day (weekly hours ÷ 5);
   - leave, crunch, travel and shift windows override that capacity;
   - modules run sequentially, so every module starts strictly after its prerequisites end; this is re-validated every time;
   - each evaluation checkpoint is the module end + 2 working days.
5. **Evaluation per module** (`evaluation.py`):
   - a hands-on task or PoC demo;
   - the rubric id and version, with weighted criteria and a pass threshold;
   - **named reviewers** (SME; manager + mentor; PoC manager + SME);
   - mandatory sign-off, and a non-punitive `on_fail`.
6. **Deadline risk:**
   - a PoC plan whose final checkpoint passes the deadline is marked **AT_RISK**;
   - it lists the h/week needed to make the deadline and the supplementary modules that could be deferred;
   - the PoC manager decides.
7. **Persistence:** `generator.publish()` validates the plan against the `Plan` contract. `stores/plans.py` then saves it to OLTP (system of record), OLAP (history) and `runtime/outputs/plans/*.{json,md}`. Its status starts as `PENDING_APPROVAL`.

## Event-driven rescheduling (stage 7: `pipeline/s7_schedule_events/`)

![Event-driven reschedule](../report/diagrams/03_event_reschedule.svg)

`POST /api/events` (webhook), `skillpath event <file>` or the inbox listener runs these steps:
1. validate against the `ScheduleEvent` contract;
2. check idempotency (`event_id`);
3. resolve the pseudonym;
4. apply the window or the new deadline on top of the **effective state** (Silver base + earlier events, `stores/effective.py`);
5. re-simulate from plan start with the **same module order**, so content never changes because of capacity;
6. re-validate prerequisites;
7. save v(N+1) with its parent and a `PENDING_APPROVAL` status;
8. write a versioned **timeline diff** (`runtime/outputs/diffs/<key>_vN_to_vN+1.{json,md}`);
9. record the event in the **durable OLTP event log**, with its latency.

Modules that finished before the event keep their dates automatically.

Silver is rebuilt from the source systems on every run, but events happened *after* ingestion. So events live in the OLTP log, and every consumer reads the effective state: features, planning, the fairness audit, the listener and the API. As a result:
- a non-destructive re-run keeps every event's effect;
- an on-demand regeneration keeps a shifted deadline;
- regeneration is **idempotent**: if a newly generated plan has the same content as the active version, no new version is created, so approvals are preserved.

## Post-training evaluation results (stage 8: `pipeline/s8_evaluation_results/`)
- A **designated reviewer** of the module (e.g. the SME assessor) records a 0–100 score per rubric criterion. Any other role gets 403.
- The weighted score is compared with the rubric's pass threshold:
  - **pass:** the module's skill levels are recorded as demonstrated, and the module is signed off;
  - **fail:** the result is a remediation proposal (the rubric's `on_fail`). It is never an automated verdict on the person.
- **Skill lift** = Σ over skills (demonstrated level − baseline level), where the baseline is the point-in-time feature snapshot.
- Sample results replayed by `make run`: E1001 passes M08 (SSIS 0 → 3) and does not yet pass M09; E2002 passes M09; E3003 passes M04.

## Results (showcase cases, `report/sample_outputs/`)

| Case | Plan v1 | Schedule event | Plan v2 |
|---|---|---|---|
| E1001 new hire → DE-II | 7 modules; SSIS ownership, on-call and stakeholder gaps found in **unsaid** Week-1 notes + KT doc; leave 24–31 Dec respected; final checkpoint 15 Feb | EVT-001 release crunch 14–27 Dec, 6 → 1.5 h/week | **+8 days** (→ 23 Feb); order and prerequisites intact; modules before the crunch unchanged |
| E2002 SDE-III → Tech Lead | 4 modules, incl. unsaid on-call ownership from meeting notes; future outcome labels blocked; ends 7 Jan | EVT-002 client travel 21 Dec–3 Jan, 1 h/week | **+13 days** (→ 20 Jan) |
| E3003 Java → Bedrock/RAG PoC | 6 modules, ends 19 Jan; deadline 12 Feb → ON_TRACK | EVT-003 deadline pulled in to 8 Jan | **AT_RISK**: options (more h/week or defer supplementary modules) for the PoC manager |
| REC-4004 malformed | **Quarantined** (6 critical issues) | – | – |

Event processing latency is about 15 ms per event locally.
