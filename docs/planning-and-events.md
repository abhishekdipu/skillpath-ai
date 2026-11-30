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
`POST /api/events` (webhook), `skillpath event <file>` or the inbox listener runs these steps:
1. validate against the `ScheduleEvent` contract;
2. check idempotency (`event_id`);
3. resolve the pseudonym;
4. append the window to the Silver schedule, or update the deadline;
5. re-simulate from plan start with the **same module order**, so content never changes because of capacity;
6. re-validate prerequisites;
7. save v(N+1) with its parent and a `PENDING_APPROVAL` status;
8. write a versioned **timeline diff** (`runtime/outputs/diffs/<key>_vN_to_vN+1.{json,md}`);
9. record latency.

Modules that finished before the event keep their dates automatically.

## Results (showcase cases, `report/sample_outputs/`)

| Case | Plan v1 | Schedule event | Plan v2 |
|---|---|---|---|
| E1001 new hire → DE-II | 7 modules; SSIS ownership, on-call and stakeholder gaps found in **unsaid** Week-1 notes + KT doc; leave 24–31 Dec respected; final checkpoint 15 Feb | EVT-001 release crunch 14–27 Dec, 6 → 1.5 h/week | **+8 days** (→ 23 Feb); order and prerequisites intact; modules before the crunch unchanged |
| E2002 SDE-III → Tech Lead | 4 modules, incl. unsaid on-call ownership from meeting notes; future outcome labels blocked; ends 7 Jan | EVT-002 client travel 21 Dec–3 Jan, 1 h/week | **+13 days** (→ 20 Jan) |
| E3003 Java → Bedrock/RAG PoC | 6 modules, ends 19 Jan; deadline 12 Feb → ON_TRACK | EVT-003 deadline pulled in to 8 Jan | **AT_RISK**: options (more h/week or defer supplementary modules) for the PoC manager |
| REC-4004 malformed | **Quarantined** (6 critical issues) | – | – |

Event processing latency is about 15 ms per event locally.
