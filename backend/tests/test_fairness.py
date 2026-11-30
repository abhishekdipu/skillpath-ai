import copy
import json


def test_shift_and_leave_do_not_change_scores_or_modules(pipeline_root):
    root, _ = pipeline_root
    from skillpath.pipeline.s4_feature_store.definitions import compute_features
    from skillpath.domain.catalogue import select_modules
    jds = json.loads((root / "runtime/lake/silver/reference/jds.json").read_text())
    modules = json.loads((root / "runtime/lake/silver/reference/modules.json").read_text())
    for pf in (root / "runtime/lake/silver/profiles").glob("*.json"):
        p = json.loads(pf.read_text())
        sched = json.loads((root / f"runtime/lake/silver/schedules/{pf.name}").read_text())
        alt = copy.deepcopy(sched)
        alt["shift_pattern"] = "general" if sched["shift_pattern"] == "rotational" else "rotational"
        alt["calendar"] = alt["calendar"] + [{"type": "approved_leave", "start": "2026-12-07", "end": "2026-12-31",
                                              "hours_per_week": 0}]
        a, _ = compute_features(p, sched, jds, modules, p["as_of_date"])
        b, _ = compute_features(p, alt, jds, modules, p["as_of_date"])
        for k in ("jd_match_score", "skill_gaps", "improvement_severity", "feedback_strength", "requirements"):
            assert a[k] == b[k], k
        assert select_modules(a["requirements"], a["current_levels"], modules) == \
               select_modules(b["requirements"], b["current_levels"], modules)
