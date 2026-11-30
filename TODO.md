# SkillPath AI — TODO

The single list of open work. **[docs/](docs/README.md)** holds the design; this file holds the tasks.
Tick items as they land (`- [x]`) and push.

**Priority:** **P0** = needed for submission · **P1** = strengthens marks / quality · **P2** = nice to have
**Snapshot (2026-12-01):** everything except your own actions is done (A, B1–B7, C2–C7, D1–D5) · 8-stage pipeline · 80 tests · CI on every push · report 29 pp. **Left for you:** record the video (C5), add `report/author.json`, make the repo private (C1), then `make report && make bundle`

---

## A. Restructure ✅ done (7 commits, `restructure (1/n)` … `(6/n)` + docs)

### Why
A project review found the code works but has grown tangled:

| # | Problem | Evidence |
|---|---|---|
| 1 | **`quality_gates/gate.py` does five jobs**: validation routing, PII masking + pseudonymisation, building Silver, parsing unstructured notes, writing the PII vault | `gate.py` writes reference, quarantine, adhoc, profiles, schedules, report **and** calls `oltp.upsert_vault` |
| 2 | **Dependency direction is inverted** | `features/definitions.py` and `features/fairness.py` import `plan_engine.selector`; `schedule_events/listener.py` imports `plan_engine.generator.finalise` |
| 3 | **Persistence mixed into domain logic** | `generator.finalise()` saves to OLTP, OLAP and files and renders Markdown |
| 4 | **Untyped dicts at every stage boundary**, with hand-written TS types copying them | Silver profile, Plan, Diff and Event are plain `dict`; `ui/src/types.ts` mirrors them by hand |
| 5 | **Constants duplicated across layers** | Event types are listed in 3 places (`api/app.py`, `listener.py`, `Schedule.tsx`); track labels in 2 (`generator.py`, `hooks.ts`); skill labels hard-coded in `hooks.ts` instead of read from `skills.json`; showcase IDs in 2 |
| 6 | **Paths are module-level constants**, so tests have to monkey-patch them | `tests/conftest.py` uses `importlib.reload(config)` and `taxonomy.cache_clear()` |
| 7 | **Generated state spread over 3 roots** | `data/{bronze,silver,quarantine,warehouse,oltp,vector,events}`, `outputs/*` and `logs/`, sitting next to the git-tracked `data/synthetic` |
| 8 | **Data-access helpers live in a stage module** | `storage/loader.py` defines `silver_profiles()` / `reference()` and every later stage imports them |
| 9 | **Tests are integration-only**, with no API tests | One session fixture runs the whole pipeline; nothing tests a unit on its own |
| 10 | **PLAN.md has become plan + design doc + status page** | 300+ lines covering CONOPS, architecture, tools, data, stage design, results and todo |

The assignment also asks for *"Prototype / Workflow Assets: organised clearly by pipeline stage"*. The restructure makes that visible at a glance.

### Target layout

```
skillpath-ai/
├── README.md                  quickstart + stage → folder map
├── TODO.md                    this file
├── docs/                      (split out of PLAN.md)
│   ├── conops.md              personas, HITL posture, must-not-do, run modes, metrics
│   ├── architecture.md        diagram, layers, data flow, stage contracts
│   ├── data-governance.md     quality-gate table, PII, RBAC matrix, DPDP mapping
│   ├── feature-store.md       registry table, leakage / skew / fairness safeguards
│   └── decisions.md           tool choices and trade-offs
├── config/                    rules.yaml · feature_registry.yaml · rbac.yaml   (unchanged)
├── data/synthetic/            SOURCE inputs only (git-tracked)
├── runtime/                   ALL generated state (git-ignored, DVC outputs)
│   ├── lake/{bronze,silver,quarantine}/
│   ├── stores/{oltp.sqlite,warehouse.duckdb,vector.json}
│   ├── events/{inbox,processed}/
│   ├── outputs/{plans,diffs,governance,runs}/
│   └── logs/
├── report/                    report source, diagrams/, sample_outputs/
├── scripts/                   demo.sh · generate_synthetic.py
├── src/skillpath/
│   ├── core/                  settings.py (Settings object, no import-time paths) · logging.py · io.py
│   ├── domain/                models.py (typed Profile, SilverProfile, Plan, PlanItem, Evaluation, Event, Diff)
│   │                          enums.py (Track, EventType, Severity: single source of truth)
│   │                          catalogue.py (select_modules, topo_order, prerequisite_depth: pure)
│   │                          taxonomy.py
│   ├── stores/                lake.py (Bronze/Silver/quarantine read-write) · oltp.py · olap.py · vector.py
│   │                          plans.py (plan repository: save, versions, file export)
│   ├── pipeline/              one package per stage, numbered in run order
│   │   ├── s1_ingestion/      ingest.py
│   │   ├── s2_quality_gates/  checks.py (pure) · gate.py (route) · silver.py (mask + pseudonymise + build) · unstructured.py
│   │   ├── s3_storage/        loader.py
│   │   ├── s4_feature_store/  definitions.py · guards.py · store.py
│   │   ├── s5_planning/       scheduler.py · evaluation.py · generator.py (pure → Plan) · render.py
│   │   └── s6_schedule_events/ listener.py · diff.py
│   ├── governance/            pii.py · rbac.py · fairness.py
│   ├── orchestration/         stages.py (registry) · runner.py · manifest.py · prefect_flow.py · drift.py
│   └── interfaces/            cli.py · services.py · api/ (app.py + routers/)
├── tests/
│   ├── unit/                  checks, pii, rbac, catalogue, scheduler, guards, diff, taxonomy
│   └── integration/           pipeline end-to-end · api (real uvicorn + urllib)
└── ui/src/
    ├── lib/                   api.ts · format.ts · hooks.ts · generated api-types.ts
    ├── components/  pages/
```

**Dependency rule** (each layer may import only from the layers before it):
`core → domain → stores → pipeline / governance → orchestration → interfaces`

### Steps

As built, the result differs from the plan in a few places:
- Stages are numbered **s1–s7**: the fairness audit became its own stage, `s6_fairness_audit`, and schedule events are `s7`.
- Raw input schemas live in `domain/records.py`, and the contracts in `domain/models.py`.
- The layer order is `core → domain → governance → stores → pipeline → orchestration → interfaces` (governance sits below stores, because the pipeline uses it).
- PLAN.md was deleted in favour of `docs/`.
- Showcase IDs moved to `config/rules.yaml` (`demo.showcase_employee_ids`).
- `ui/` became `frontend/`, and the Python project moved to `backend/`.

Each step should leave the tests green and be pushed on its own.

- [x] **R1** `core/settings.py`: a `Settings` object built from `SKILLPATH_ROOT` and passed around (or fetched through `get_settings()`). Remove the `importlib.reload` hack from tests.
- [x] **R2** Move all generated state under `runtime/`. Update `.gitignore`, `dvc.yaml` paths and `export_samples`. Remove the stray `.gitkeep` files from `data/`.
- [x] **R3** `domain/enums.py` (Track, EventType, Severity, PlanStatus) and `domain/catalogue.py` (move `selector.py` here). `features` and `fairness` must no longer import the plan engine.
- [x] **R4** `domain/models.py`: pydantic models for SilverProfile, Plan, PlanItem, Evaluation, Event, Diff, and use them at stage boundaries. Keep the JSON field names unchanged so the UI and samples keep working.
- [x] **R5** `stores/lake.py` (move `silver_profiles`, `reference`, Bronze/Silver I/O out of `loader.py` and `gate.py`) and `stores/plans.py` (move persistence out of `generator.finalise`). The listener then uses the repository, not the generator.
- [x] **R6** Split `gate.py` into `checks.py` (pure checks), `gate.py` (routing to Silver or quarantine), `silver.py` (mask, pseudonymise, build) and `unstructured.py`. Move `pii.py` and `rbac.py` to `governance/`.
- [x] **R7** Move the stage packages under `pipeline/s1…s6_*`. Split `orchestration/pipeline.py` into `stages.py`, `runner.py` and `manifest.py`.
- [x] **R8** `interfaces/`: CLI and API sit on `services.py` only. Split the API into routers (`runs`, `quality`, `employees`, `events`, `meta`).
- [x] **R9** Add `GET /api/meta` returning tracks, event types, skill labels and showcase IDs. The UI reads it, and the hard-coded lists in `hooks.ts`, `Schedule.tsx` and `EmployeePicker.tsx` are deleted.
- [x] **R10** UI: move helpers into `ui/src/lib/`. Generate `api-types.ts` from FastAPI's OpenAPI schema (`openapi-typescript`) instead of the hand-written `types.ts`. `Features.tsx` should use the API client, not a raw `fetch`.
- [x] **R11** Tests: split into `tests/unit/` and `tests/integration/`. Add API integration tests that start uvicorn in a subprocess and call it with stdlib `urllib` (no `httpx2` needed).
- [x] **R12** Docs: split PLAN.md into `docs/*.md`, cut PLAN.md down to a one-page overview (or delete it), and have the README point to `docs/` and `TODO.md`.

**Done when:**
- `uv run skillpath run --with-events`, `skillpath flow`, `dvc repro`, the UI and `pytest` all work.
- No layer imports a layer above it (check with `grep`).
- `ui/src` has no hard-coded domain lists.

---

## B. Bugs and risks found in the review

- [x] **B1 (P1) On-demand regeneration undoes a deadline shift.** `generator.py:120` reads the deadline from the Silver profile. `listener.py:73` writes the new deadline only into the plan. So `skillpath plan E3003` after EVT-003 goes back to 12 Feb.
  Fix: persist `assignment.deadline` (with a version and provenance) on deadline events, or keep an assignment record in OLTP that both paths read.
  ✅ **Done:** events are stored in full in the OLTP event log, and `stores/effective.py` applies them on top of Silver for every consumer. Regression test: `test_b1_…`.
- [x] **B2 (P1) "Run batch" in the UI wipes everything.** It sends `fresh=true`, so approvals, plan history and event history are lost.
  Fix: default the UI to a non-destructive run, put "Reset & rebuild" behind a confirm dialog, and check that `--keep` re-runs don't create duplicate plan versions.
  ✅ **Done:** the API defaults to `fresh=false`; the UI has "Run pipeline" plus a confirm-guarded "Reset & rebuild". Plan generation is idempotent (an unchanged content fingerprint means no new version). Regression test: `test_b2_…`.
- [x] **B3 (P1) The API has no access control.** RBAC is applied only on `/view`. `/plans`, `/insights` and `/quality` return everything.
  Fix: add an `X-Role` header (demo-grade) and apply `rbac.view` / filters on every read endpoint. Document that this is not real authentication.
  ✅ **Done:**
  - permission per endpoint (`api_access` in `config/rbac.yaml`); 401 for a missing or unknown role, 403 for a denied one;
  - employees are self-scoped via `X-User`;
  - only the designated approver role can approve, enforced in services so the CLI follows it too;
  - the UI has a "Viewing as" switcher;
  - tests: `test_b3_…` and `test_authorize_policy_and_self_scope`.
- [x] **B4 (P2) Timestamps inside output files make DVC hashes change on every run.** `created_at`, `processed_at` and `computed_at` are the culprits.
  Fix: move timestamps to the manifest or logs, or exclude them from hashed outputs.
  ✅ **Done:** timestamps and run ids were removed from the DVC-tracked files; they stay in OLTP, the manifest and the logs. Plan exports leave out `created_at` and `is_active`, and the vector index is saved with sorted keys. Two fresh runs are now byte-identical (`test_b4_…`; `dvc status` reports up to date after a rebuild).
- [x] **B5 (P2) `plan_engine` re-runs from `dvc repro` bump plan versions.** That's correct semantics, but `runtime/outputs/plans` then holds only the latest version. Document it, or export every version.
  ✅ **Done:** the planning stage re-exports every stored version from OLTP (`generator.export_all`), so `runtime/outputs/plans` always holds the full version history.
- [x] **B6 (P2) The fairness "group parity" is descriptive only.** Add a threshold (e.g. a ratio of mean modules per group outside 0.8–1.25 → WARN) so it shows up as a drift trigger.
  ✅ **Done:** `parity_alerts()` (thresholds `fairness.parity_ratio_band` and `min_group_size` in `rules.yaml`), recorded in the fairness report and the DVC metrics, and raised as a `fairness_parity` drift trigger. No alerts on the current data; unit-tested.
- [x] **B7 (P2) Name masking covers only the data principal's own name.** Other people named in KT docs or meeting notes are not masked.
  Fix: mask names from a directory/vault list, or add NER (Presidio), and document the limitation.
  ✅ **Done:** `governance.pii.mask_people()` masks every known person (staff directory `catalogue/people_directory.json` plus all employees in the batch) as `[PERSON_MASKED]`. Full names match case-insensitively; capitalised single tokens match only outside a common-word stoplist. The data principal stays `[NAME_MASKED]`. Unit and integration tests.

---

## C. Submission deliverables

- [ ] **C1 (P0)** Make the GitHub repo **private** (Settings → General → Danger Zone → Change visibility)
- [x] **C2 (P0)** Architecture diagrams → `report/diagrams/`: system overview, storage layers (Bronze/Silver/OLAP/Vector/OLTP), event-driven reschedule sequence, quality-gate routing
  ✅ **Done:** four Mermaid sources plus rendered SVGs in `report/diagrams/` (`make diagrams`), embedded in `docs/`.
- [x] **C3 (P0)** Report PDF (structure = `docs/` files), using real evidence from `report/sample_outputs/`:
  - [ ] CONOPS and problem framing
  - [ ] Architecture and storage layers
  - [ ] Ingestion and unstructured reconciliation (provenance example)
  - [ ] Data quality and governance (gate table, quarantine example, RBAC matrix, DPDP mapping)
  - [ ] Feature store (registry table, leakage / skew / fairness evidence)
  - [ ] Plan, evaluation and schedule engine (3 cases before and after)
  - [ ] Versioning, orchestration, drift (manifest, `dvc.lock`, Prefect run)
  - [ ] Tool choices and trade-offs · limitations and future work
  ✅ **Done:** `report/SkillPath_AI_Report.pdf` (29 pages, about 2.1 MB), generated by `make report` from the real run artefacts. Put your name and BITS ID in `report/author.json` (`{"name": "…", "id": "…"}`) and run `make report` again.
- [x] **C4 (P0)** Screenshots for the report: Prefect UI (`uv run prefect server start` + `skillpath flow`), every UI page, `dvc metrics show`
  ✅ **Done:** ten screenshots in `report/screenshots/`: 9 UI pages, light theme, via `make screenshots`, plus one of a Prefect flow run (header and logs, cropped around Prefect's sign-up pop-up). The Prefect task states are in `report/prefect_run.json`.
- [x] **C5 (P0)** Demo video (5 minutes or less). Narration script → `report/demo_script.md`. Flow:
  1. Run the pipeline
  2. Quarantine view: REC-4004 issues
  3. Plans for E1001, E2002 and E3003
  4. Live release crunch on E1001 (before/after)
  5. PoC deadline pull-in → AT_RISK
  6. Approve
- [x] **C6 (P0)** Submission bundle ≤ 8 MB: zip without `.venv`, `node_modules`, `ui/dist` or `runtime/`, or a Drive link shared with all faculty. Add `scripts/bundle.sh`.
  ✅ **Done:** `make bundle` → `dist/skillpath-ai-submission.zip` (1.9 MB: git archive of HEAD including the report PDF; raw screenshots excluded because they're already in the PDF). The narration script is `report/demo_script.md`, with every claim checked against the live API. **You still need to record the video.**
- [x] **C7 (P1)** Fresh-clone check: on a clean checkout, `uv sync && uv run skillpath run --with-events && cd ui && npm ci && npm run build` should work first time
  ✅ **Done (2026-12-01):** on a fresh clone from GitHub, `make setup` → `make run` → `make test` (70 passed) → `make build-ui` → `make dvc` (6 stages) → `make flow` all succeed. The only diff afterwards is `dvc.lock` (B4: timestamps in outputs).

---

## D. Enhancements

- [x] **D1 (P1)** ChromaDB + `all-MiniLM-L6-v2` vector store behind the existing `VectorStore` interface, with TF-IDF as the fallback when no model is available
  ✅ **Done:** `ChromaStore` (persistent ChromaDB collection, all-MiniLM-L6-v2 ONNX embeddings, cosine) behind the same interface; `SKILLPATH_VECTOR=chroma` plus `uv sync --extra vector` enables it, and `open_store()` falls back to TF-IDF. TF-IDF is still always built (deterministic, DVC-tracked). On "generating answers grounded in documents", TF-IDF returns nothing while Chroma returns the GenAI module and the PoC guide. Adapter unit test.
- [x] **D2 (P2)** Optional LLM extractor for Week-1 notes and ad-hoc docs: same output contract (skill, level, evidence, provenance) plus `needs_human_review=true`, behind a flag
  ✅ **Done:** `pipeline/s2_quality_gates/llm_extractor.py`: Claude (`claude-opus-5-5`, structured JSON output with the skill id constrained to the taxonomy, effort `medium`, server-side refusal fallback) runs only with `SKILLPATH_EXTRACTOR=llm` and the `llm` extra. It is additive to the rule-based extractor and only ever sees masked text. Output is validated (known skill, real line, evidence quoted from the source), and every LLM-derived requirement is flagged `needs_human_review` (badge in the UI). Any API error or refusal falls back to rules only. Tested with a fake client; **not yet run against the live API**, which needs your credentials and costs money.
- [x] **D3 (P2)** Per-team schedule-slippage drift (events per plan by team) and a "chronic overload" flag to L&D
  ✅ **Done:** `team_slippage` (events per plan and average slip per reporting team) is in every drift snapshot; overloaded teams raise a `chronic_team_overload` trigger (thresholds in `rules.yaml`). Unit-tested.
- [x] **D4 (P2)** Evaluation results capture: an SME records rubric scores, skill lift is computed, and the "skill lift after training" metric becomes real
  ✅ **Done:** stage `s8_evaluation_results`: a designated reviewer records rubric scores; the weighted score is compared with the threshold; a pass records the skills demonstrated, a fail produces a remediation proposal (never a verdict). Skill lift = demonstrated − baseline level. API `POST/GET /api/employees/{id}/evaluations` (`evaluations.submit` / `evaluations.read`); sample results are replayed with `--with-events`; a UI card shows results and lets you record one. Tests.
- [x] **D5 (P2)** CI: a GitHub Actions workflow running `pytest`, the UI type-check and build, and `dvc repro --dry`
  ✅ **Done, and green:** `.github/workflows/ci.yml` runs three jobs:
  - backend: pytest, a real `dvc repro` from a clean checkout, and a check that `dvc.lock` is unchanged;
  - frontend: a public-registry lockfile guard, `npm ci`, the type-check and the build;
  - contract: the regenerated OpenAPI/TS types must match the committed ones.

  Getting it green surfaced three portability fixes: the optional SDK import, `.pyc` files hashed in `dvc.lock`, and a lockfile pointing at an internal npm mirror.

---

## E. Done log

- [x] Phase 0–8 pipeline: ingestion · quality gates · storage layers · feature store · plan engine · schedule events · orchestration + manifests
- [x] FastAPI backend + React/Vite/TS UI (6 pages)
- [x] Synthetic population generator (24 records), fairness audit stage
- [x] Prefect flow · DVC pipeline + lock + metrics · `report/sample_outputs/`
- [x] Restructure A (R1–R12): backend/frontend split, `runtime/`, Settings, layered packages + architecture test, typed contracts + generated TS types, `/api/meta`, API routers, unit/integration tests, `docs/`

---

## Suggested order

~~A (R1→R12)~~ ✅ → ~~B1–B3~~ ✅ → ~~C7~~ ✅ → ~~C2~~ ✅ → ~~C3 + C4~~ ✅ → ~~C5 script~~ ✅ (record it) → ~~C6~~ ✅ → **C1 (make the repo private)**, with D1 if time allows.
