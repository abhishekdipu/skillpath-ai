# SkillPath AI — Implementation Plan

> AAS Assignment 1 (EC1, 10 marks): *End-to-End Data & Feature Pipeline for an AI-Enabled L&D Competency,
> Onboarding & Career Progression System.*
>
> This file is the working plan for the repo: what we build, how, in what order, what is done, and what
> is left. Status legend: ✅ done in first draft · 🟡 partial / to improve · ⬜ not started.

---

## 1. Goal in one paragraph

Build a governed pipeline that takes employee, role, learning-catalogue and schedule data. It then:
- validates the data and quarantines bad records,
- masks personal data,
- engineers skill-gap and capacity features with leakage, skew and bias safeguards,
- generates a **prerequisite-ordered training plan with post-training evaluation criteria** for three tracks
  (New-Hire Onboarding, Internal Promotion, Work-Stack/PoC Shift),
- **re-schedules the plan automatically** when the employee's workload changes, writing a versioned diff.

**AI recommends and drafts; humans review and approve**, and nothing is auto-approved.

---

## 2. Rubric → where it is covered

| Rubric component (weight) | Evidence in this repo | Status |
|---|---|---|
| Problem formulation & CONOPS (15%) | §3 of this plan → report chapter 1; `config/rbac.yaml`; HITL statuses in plans | 🟡 report text pending |
| Data pipeline & quality gates (30%) | `ingestion/`, `quality_gates/`, `storage/`, `data/quarantine/REC-4004.json`, tests | ✅ |
| Feature store & skew/leakage prevention (20%) | `features/`, `config/feature_registry.yaml`, `tests/test_features.py`, `tests/test_fairness.py` | ✅ |
| Plan, evaluation & schedule engine (20%) | `plan_engine/`, `schedule_events/`, `outputs/plans/`, `outputs/diffs/` | ✅ |
| Versioning, orchestration & demo (15%) | `orchestration/` (plain + Prefect flow), `dvc.yaml`/`dvc.lock`, run manifests, `report/sample_outputs/`, `scripts/demo.sh`, web UI, git history | 🟡 video pending |

---

## 3. CONOPS (summary; full text goes in the report)

### 3.1 Personas and what they do

| Persona | Uses the system to… | Can see |
|---|---|---|
| Employee | View own plan, timeline, evaluation tasks | Own plan + own calendar |
| Reporting / hiring manager | Approve plans, sign off behavioural evaluations | Plan, appraisal notes (reporting), interview notes (hiring), busy/free only |
| PoC manager | Approve PoC plans, decide on AT_RISK options | Plan, busy/free |
| L&D partner | Review quarantine queue, calibrate conflicting feedback, curate catalogue | Plan, busy/free |
| SME assessor | Run hands-on evaluations against rubrics | Plan only |
| Promotion committee | Read readiness evidence | Plan, appraisals, committee inputs |
| DPO | Handle data-principal requests | PII vault only |

### 3.2 Human–AI posture and must-not-do rules
- Every plan and every reschedule is created as `PENDING_APPROVAL`, and `skillpath approve` records the human decision.
- **Must not:**
  - auto-approve a promotion
  - auto-fail probation (evaluation `on_fail` → remediation proposal only)
  - drop modules or change allocations automatically when a deadline is at risk (options are presented to a human)
  - use shift pattern or leave to score people
  - expose interview or committee notes outside their role
  - use future outcomes as features

### 3.3 Run modes

| Mode | Trigger | Command |
|---|---|---|
| Batch | Pre-joining preparation, quarterly promotion sweep | `uv run skillpath run` |
| On-demand | After a Week-1 check-in, a promotion nomination, or PoC tagging | `uv run skillpath plan <employee_id>` |
| Event-driven | HRMS / release / PoC calendar change | `uv run skillpath event <file>` or `uv run skillpath listen` |

### 3.4 Metrics

| Type | Metric | How measured (first draft) |
|---|---|---|
| Business | Plan relevance | % of plan modules that map to a JD/unsaid gap (by construction 100%; reviewer rating in report) |
| Business | Skill lift after training | post-evaluation rubric score − baseline level (future data; placeholder) |
| ML/AI | Rubric clarity | every module has task + criteria + threshold + named reviewer (test enforced) |
| ML/AI | Extraction quality | unsaid-requirement precision on the labelled synthetic notes |
| NFR | Schedule-update latency | `latency_ms` per event (≈15 ms locally) in `events_processed` |
| NFR | Fairness parity | invariance test: changing shift/leave never changes scores or modules |
| NFR | Auditability | 100% of records have lineage (source sha256) + audit log entries |

---

## 4. Architecture

```
 Sources (data/synthetic)                          Serving layers
 ┌──────────────────────┐   ┌────────┐  pass  ┌──────────┐   ┌─────────────────────────────┐
 │ profiles (4 cases)   │──▶│ BRONZE │──────▶│  SILVER  │──▶│ OLAP  DuckDB  (history, offline features, quality)
 │ catalogue + rubrics  │   │ (raw + │  gate  │ (clean,  │   │ VECTOR TF-IDF (JDs, rubrics, modules, KT/PoC docs)
 │ JDs (versioned)      │   │ lineage│───┐   │ masked,  │   │ OLTP  SQLite  (active plans, timelines, online
 │ HRMS capacity feed   │   │ hash)  │   │   │ pseudo-  │   │               features, PII vault, approvals)
 │ adhoc docs (KT, mtg, │   └────────┘   │   │ nymised) │   └──────────────┬──────────────┘
 │ PoC guide)           │                ▼   └──────────┘                  ▼
 └──────────────────────┘          QUARANTINE           Feature store ─▶ Plan + evaluation engine ─▶ plan vN
                                   (+ reason,                 ▲                                       │
                                    routed to L&D)            │        schedule-change event ─▶ re-schedule ─▶ plan vN+1 + diff
                                                              └──── same compute_features() for offline & online
 Orchestrator (pipeline.py): stage timing, logs, fail-fast, run manifest (git sha, config versions, input hashes), drift triggers
```

### 4.1 Package map

| Stage | Package | Key files |
|---|---|---|
| 1 Ingestion | `src/skillpath/ingestion` | `ingest.py` (envelopes, retries, audit), `unstructured.py` (parse + reconcile) |
| 2 Quality gates | `src/skillpath/quality_gates` | `models.py` (pydantic), `checks.py`, `pii.py`, `gate.py` |
| 3 Storage | `src/skillpath/storage` | `olap.py`, `oltp.py`, `vector.py`, `loader.py` |
| 4 Features | `src/skillpath/features` | `definitions.py`, `guards.py`, `store.py` + `config/feature_registry.yaml` |
| 5 Plans | `src/skillpath/plan_engine` | `selector.py`, `scheduler.py`, `evaluation.py`, `generator.py` |
| 6 Events | `src/skillpath/schedule_events` | `listener.py`, `diff.py` |
| 7 Orchestration | `src/skillpath/orchestration` | `pipeline.py`, `drift.py` |
| Shared | `src/skillpath/common` | `log.py`, `io.py`, `taxonomy.py`, `rbac.py` |

---

## 5. Tool choices and justification

| Need | Choice (draft) | Why | Upgrade path |
|---|---|---|---|
| Language | Python 3.11 + `uv` | One language end to end; reproducible lockfile | — |
| Schema validation | Pydantic v2 | Declarative schemas → precise error messages for quarantine reasons | Great Expectations for dataset-level checks |
| Bronze/Silver | JSON files per record | Human-inspectable in the demo; tiny data | Parquet + Delta/Iceberg |
| OLAP | DuckDB | Embedded columnar SQL, zero ops, one file | Snowflake/BigQuery |
| OLTP | SQLite | Transactional, zero ops, fast point lookups | Postgres |
| Vector store | Pure-Python TF-IDF + cosine | No model download, deterministic, same API as Chroma | ⬜ ChromaDB + sentence-transformers |
| PII | Regex (email, phone, Aadhaar, PAN) + own-name masking | Deterministic, explainable, tested | Microsoft Presidio |
| Feature store | Registry YAML + one shared compute function, offline (DuckDB) / online (SQLite) | Shows the *pattern* (skew-free by construction) without Feast's infra | Feast |
| Orchestration | Shared stage registry run by (a) a plain orchestrator and (b) a **Prefect** flow (`skillpath flow`) | Zero-dependency default + Prefect for task retries, run UI, scheduling | — |
| Versioning | Git + config versions + input hashes in manifests + **DVC pipeline** (`dvc.yaml`, `dvc.lock`, `dvc metrics`) | `dvc repro` re-runs only stages whose data/code/config changed; lock file pins every hash | DVC remote for large data |
| Events | File-drop inbox + polling listener + `POST /api/events` webhook, idempotent by `event_id` | Easy to demo live | Kafka / EventBridge |
| API | FastAPI (OpenAPI docs at `/docs`) | Exposes batch / on-demand / event-driven modes over HTTP; typed request validation | — |
| UI | React 18 + Vite + TypeScript, no UI framework, hand-rolled Gantt | Clear demo of gates, plans and live rescheduling; small bundle (~65 kB gz) | — |
| Unstructured parsing | Rule-based taxonomy extractor with line-level provenance | Deterministic & testable | ⬜ optional LLM extractor with the same output contract |

---

## 6. Data (synthetic) — `data/synthetic/`

| File | Content |
|---|---|
| `profiles/case1_new_hire.json` | Onboarding: resume, interview positives/gaps, JD v3, Week-1 unsaid notes (SSIS ownership, on-call, Finance status mail) |
| `profiles/case2_promotion.json` | SDE-III → Tech Lead: competency matrix, 2 appraisals, 360, project history, **committee notes (restricted)**, **future outcomes (leakage bait)** |
| `profiles/case3_poc_shift.json` | Java dev → Bedrock/RAG PoC, target stack, deadline |
| `profiles/case4_malformed.json` | Missing JD version, PII in free text, out-of-range levels, negative experience, conflicting ratings (5 vs 1), notes dated before joining, no schedule feed |
| `catalogue/modules.json` | 19 modules with skills/levels, hours, prerequisites, rubric, evaluation task |
| `catalogue/rubrics.json` | 4 rubric templates (hands-on, quiz+task, behavioural, PoC demo), weights, thresholds, reviewer roles |
| `catalogue/skills.json` | Skill taxonomy + synonyms (used by the text extractor) |
| `roles/jds.json` | Versioned JDs (DE-II v2 superseded, v3 current; SDE-III; TL; SDE-II) |
| `schedules/capacity.json` | HRMS feed: baseline learning hours, shift pattern, leave/shift calendar |
| `events/*.json` | EVT-001 release crunch (6 → 1.5 h/wk), EVT-002 client travel, EVT-003 PoC deadline pulled in |
| `adhoc/*.md` | KT doc (contains an email → masked), meeting notes, PoC guide — with front-matter metadata |

---

## 7. Stage-by-stage design

### 7.1 Ingestion ✅
- Every file goes to `data/bronze/<category>/` wrapped in an **envelope**: `ingest_id`, `source_path`, `source_sha256`, `ingested_at`, `run_id`, `payload`.
- `with_retries` gives exponential back-off on `TransientSourceError`. Fault injection: `SKILLPATH_FLAKY=0.3`.
- Permanent failures are logged and the batch continues. `logs/audit.jsonl` is append-only.

### 7.2 Quality gates & privacy ✅

| Check | Severity | Fallback / routing |
|---|---|---|
| Schema (types, ranges 0–5, dates, years ≥ 0) | CRITICAL | quarantine |
| Mandatory fields per track (`rules.yaml`) | CRITICAL | quarantine |
| JD version missing / unknown | CRITICAL | quarantine |
| JD version superseded | WARN | re-pin to current version + manager confirmation |
| Unknown skill ids | WARN | ignored for scoring, taxonomy review |
| Sharp feedback conflict (spread ≥ 3) | CRITICAL | L&D partner calibration queue |
| Temporal contradictions (join after as-of, notes before joining, deadline ≤ start) | CRITICAL | quarantine |
| Missing schedule feed | WARN | conservative 2 h/week default |
| PII in free text | FIXED | masked (`[EMAIL_MASKED]`, `[AADHAAR_MASKED]`, `[PAN_MASKED]`, `[PHONE_MASKED]`, `[NAME_MASKED]`) |
| Catalogue integrity (missing prerequisite, cycles, rubric weights ≠ 1) | CRITICAL | **stage fails** (all plans depend on it) |

- **Pseudonymisation:** `employee_key = EK-sha256(salt:employee_id)[:10]`. Direct identifiers go only to the OLTP `pii_vault`. Silver and OLAP never contain names, emails, phones or employee ids (test-enforced).
- **Quarantine files** are masked as well, so raw PII is never stored outside the vault.
- **RBAC** (`config/rbac.yaml`, `common/rbac.py`): data classes are identity_pii, interview_notes, committee_inputs, appraisal_notes and calendar_details. Each role gets an allow-list. Calendars are shown as *busy/free only* to managers.
- **DPDP Act 2023 mapping (report):**
  - Lawful basis: legitimate use for employment purposes, plus a notice to employees.
  - Purpose limitation: data is used for L&D only. RBAC enforces it, and promotion-committee inputs never feed features.
  - Data minimisation: Silver keeps no direct identifiers.
  - Accuracy: quality gates, and a correction flow through the L&D queue.
  - Storage limitation: retention policy, with quarantine purged after review.
  - Security safeguards: vault separation, salted pseudonyms.
  - Data-principal rights: the DPO role can access, correct or erase vault rows, and erasure cascades through `employee_key`.
  - Breach readiness: the audit log.

### 7.3 Unstructured parsing & reconciliation ✅
1. PII masking first, including the data principal's own name.
2. Taxonomy-based extraction, per line → `{skill, level, ownership, evidence, provenance{source, record_id, line}}`.
3. Reconcile against the formal JD (or the assignment target stack):
   - `confirmed`: the skill is in the JD. It may raise the required level if the notes signal ownership.
   - `unsaid`: the skill is not in the JD. It is added as a requirement at level 2, or 3 if the notes signal ownership.

Sources: Week-1 notes, PoC brief, KT docs, meeting notes. Multiple sources are merged and every provenance entry is kept.

### 7.4 Storage layers ✅
- **OLAP:** `dim_employee`, `fact_evidence`, `dim_module`, `dim_jd`, `feature_values_offline`, `quality_results`, `plan_history`, `schedule_events`.
- **OLTP:** `pii_vault`, `plans` (all versions), `active_plan`, `timeline_items`, `online_features`, `events_processed`, `approvals`.
- **Vector:** current JDs, rubrics, modules and ad-hoc docs. The plan engine attaches the top relevant reference docs (KT doc, PoC guide, JD) to each plan.

### 7.5 Feature store ✅
Features (full metadata in `config/feature_registry.yaml`):
- **Fitment:** `jd_match_score`, `skill_gaps`, `total_gap_points`, `feedback_strength`, `improvement_severity`, `unsaid_skills`, `unsaid_delta_count`, `promotion_readiness_gap`, `appraisal_trend`, `stack_delta`.
- **Capacity:** `weekly_available_hours`, `high_load_windows`, `estimated_training_hours`, `prerequisite_depth`, `ramp_urgency`.

Safeguards:
- **Leakage:** `point_in_time()` drops evidence and appraisals dated after `as_of`, and removes `historical_outcomes` and committee inputs. `assert_no_forbidden()` raises if `promotion_outcome`, `post_training_score` or `poc_outcome` reaches feature inputs. Case 2 deliberately carries future labels and the guard blocks them (test).
- **Skew:** one `compute_features()` writes both offline (DuckDB) and online (SQLite) stores, and `skew_check()` compares them every run. Mismatches = 0.
- **Fairness:** fitment features never read the schedule. Shift pattern and leave only move dates. An invariance test flips shift pattern and adds leave, and asserts that scores and selected modules are unchanged.

### 7.6 Plan & evaluation engine ✅
1. Requirements = JD + unsaid + note-raised levels. Current levels = base (resume, competency matrix or stack), overridden by point-in-time evidence.
2. Gap → module selection, picking the smallest level-step modules first. Unmet prerequisites are added (prerequisites already satisfied are skipped). Skills the catalogue can't cover are flagged to L&D.
3. Topological order (Kahn), ties broken by gap severity. A prerequisite of a core module is itself core.
4. Scheduler: minutes per working day = weekly hours / 5. Calendar windows override capacity. Modules run sequentially, so each one starts the working day after the previous ends. Checkpoint = end + 2 working days.
5. Each module gets an evaluation: task, rubric id and version, weighted criteria, pass threshold, named reviewers (SME / manager + mentor / PoC manager + SME), mandatory sign-off, and a non-punitive `on_fail`.
6. A PoC plan whose final checkpoint is after the deadline is marked `AT_RISK`, with options for a human: the h/week needed (search) and which supplementary modules could be deferred.

### 7.7 Event-driven rescheduling ✅
- Validate → idempotency check (`event_id`) → resolve pseudonym → append the window to the Silver schedule (or update the deadline) → re-simulate from plan start with the **same module order** → re-validate prerequisites → save v(N+1), parented to vN → write `outputs/diffs/<key>_vN_to_vN+1.{json,md}` → record latency.
- Modules that finished before the event keep their dates automatically, because capacity before the event is unchanged.

### 7.8 Orchestration, versioning, drift 🟡
- `pipeline.run()` runs the stages in order, timed and logged to `logs/pipeline.jsonl`. It fails fast on stage errors, while record-level errors go to quarantine instead.
- **Run manifest** (`outputs/runs/<run_id>/manifest.json`): git sha, rules/features/rbac versions, sha256 of every input and config file, per-stage status/duration/result, and a drift snapshot with triggers.
- **Drift triggers:**
  - JD version change (re-run features, L&D review)
  - shift in the mean JD-match distribution
  - unknown tech-term ratio in notes (extend the taxonomy for new stacks or PoCs)
  - recurring schedule slippage (average slip days or events per plan)
- ✅ Prefect flow (`orchestration/prefect_flow.py`) wraps the same stage registry; ingestion task retries.
- ✅ DVC pipeline (`dvc.yaml`): 6 stages with explicit deps/outs; `dvc.lock` pins hashes; fairness metrics via `dvc metrics show`.
- ✅ Fairness audit stage: counterfactual invariance for every employee (pass rate 1.0 over 21) + group parity by shift pattern / leave.

---

## 8. First-draft results (current repo)

| Case | v1 plan | Event | v2 result |
|---|---|---|---|
| 1 New hire (DE-II) | 7 modules; SSIS, on-call and stakeholder gaps picked up from **unsaid** notes; leave 24–31 Dec respected | EVT-001 release crunch, 6 → 1.5 h/wk | +10 days, order and prerequisites intact, modules before the crunch unchanged |
| 2 Promotion (TL) | 4 modules (incl. unsaid on-call ownership from meeting notes); future outcomes blocked | EVT-002 client travel, 1 h/wk | +13 days |
| 3 PoC (Bedrock) | 6 modules, ends 19 Jan, deadline 12 Feb → ON_TRACK | EVT-003 deadline pulled to 8 Jan | **AT_RISK**: needs more h/week or deferral, decided by the PoC manager |
| 4 Malformed | **Quarantined**: 6 critical issues, PII masked, routed to the L&D queue | — | — |

`uv run pytest`: 16 tests (quarantine, PII, pseudonymisation, RBAC, leakage, skew, fairness, prerequisites, evaluation completeness, reschedule, at-risk, idempotency).

---

## 9. Remaining work (next phases)

| # | Task | Owner | Priority |
|---|---|---|---|
| 1 | ✅ Prefect flow (screenshots of Prefect UI still to capture for the report) | done | — |
| 2 | ✅ DVC pipeline + lock + metrics | done | — |
| 3 | Swap TF-IDF for ChromaDB + `all-MiniLM-L6-v2`, keeping the TF-IDF fallback | me | Medium |
| 4 | Optional LLM extractor for Week-1 notes with the same output contract and a human review flag | me | Medium |
| 5 | ✅ Web UI: FastAPI (`src/skillpath/api`) + React/Vite/TS (`ui/`) with 6 pages (pipeline, quality gates, plans + Gantt + approvals, live schedule change + diff, RBAC view, feature store) | done | — |
| 6 | ✅ Deterministic population generator: +20 employees (24 records: 21 pass, 3 quarantined) | done | — |
| 7 | Architecture diagram (draw.io / Mermaid) → `report/diagrams/` | me | High |
| 8 | Report PDF (outline below) | me | High |
| 9 | ≤5-min demo video following `scripts/demo.sh` | me | High |
| 10 | Bundle ≤ 8 MB (exclude `.venv`, DBs) or Drive link | me | Final |

### Report outline (`report/`)
1. CONOPS & problem framing: personas, HITL posture, must-not-do, run modes, metrics
2. Architecture: diagram, storage layers, data-flow per track
3. Ingestion & unstructured reconciliation (with provenance example)
4. Data quality & governance: gate table, quarantine example, RBAC matrix, DPDP mapping
5. Feature store: registry table, leakage/skew/fairness safeguards with test evidence
6. Plan, evaluation & schedule engine: algorithms, sample outputs (3 cases, before/after)
7. Versioning, orchestration, drift: manifest, logs, triggers
8. Tool choices & trade-offs
9. Limitations & future work

---

## 10. How to run

```bash
uv sync
uv run skillpath run --with-events       # batch + replay the three sample events
uv run pytest -q                          # 16 tests
bash scripts/demo.sh                      # guided 5-minute walkthrough

uv run skillpath plan E1001               # on-demand plan for one employee
uv run skillpath event data/synthetic/events/EVT-001_release_crunch_E1001.json
uv run skillpath approve E1001 --version 2 --approver MGR-21
uv run skillpath view E2002 --as-role reporting_manager    # RBAC
uv run skillpath search "airflow production runbook"       # vector store
```
