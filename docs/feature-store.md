# Feature store (stage 4: `pipeline/s4_feature_store/`)

One function, `compute_features()`, is the only feature implementation:
- the **offline** batch path writes `feature_values_offline` in DuckDB (point-in-time, versioned, for analytics and backtests);
- the **online** on-demand path writes `online_features` in SQLite (latest values, for plan generation);
- `skew_check()` compares the two stores on every run. Mismatches: **0**.

Feature metadata (name, group, tracks, sources, formula, dtype, safeguards) lives in `config/feature_registry.yaml`
(`registry_version` is recorded in every plan and run manifest).

## Features

| Group | Feature | Formula (short) |
|---|---|---|
| Fitment | `jd_match_score` | Σ min(level, need) / Σ need over the formal requirements |
| Fitment | `skill_gaps`, `total_gap_points` | need − level per skill (JD + unsaid + note-raised levels) |
| Fitment | `feedback_strength` | mean evidence rating / 5 |
| Fitment | `improvement_severity` | mean gap / need over gap skills |
| Fitment | `unsaid_skills`, `unsaid_delta_count` | skills from notes/docs that are not in the formal JD |
| Fitment | `promotion_readiness_gap`, `appraisal_trend` | 1 − target-role match; latest − earliest appraisal |
| Fitment | `stack_delta` | PoC target stack − current stack |
| Capacity | `weekly_available_hours`, `high_load_windows` | HRMS feed; reduced-capacity windows in the next 12 weeks |
| Capacity | `estimated_training_hours`, `prerequisite_depth` | hours and longest prerequisite chain of the selected modules |
| Capacity | `ramp_urgency` | training hours / (weekly hours × weeks to deadline); > 1 means infeasible |

Current levels start from the self-declared or assessed base (resume, competency matrix or stack). Point-in-time
evidence (interview, 360) overrides them.

## Safeguards

| Risk | Safeguard | Evidence |
|---|---|---|
| **Data leakage** | `point_in_time()` drops evidence and appraisals dated after `as_of`, and removes `historical_outcomes` and committee inputs. `assert_no_forbidden()` raises if `promotion_outcome`, `post_training_score` or `poc_outcome` reaches inputs, even nested or as a `type` value. Case 2 deliberately carries future labels | `tests/unit/test_guards_and_models.py`, `tests/integration/test_features.py` |
| **Training-serving skew** | One compute function for both stores, plus a skew check every run | `skew_mismatches = 0` in every manifest |
| **Fairness bias** | Fitment features never read the schedule. Shift pattern and leave affect **dates only**, never scores or module selection. Stage 6 flips each employee's shift pattern and adds a long leave; scores and selections must not change | counterfactual pass rate **1.0 over 21 employees**; group parity in `fairness_report.json`; `make metrics` |
