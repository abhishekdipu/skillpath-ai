import copy
import json

import pytest


SHOWCASE = {"onboarding": "REC-1001", "promotion": "REC-2002", "poc_shift": "REC-3003"}


def _silver(root, track):
    for p in (root / "runtime/lake/silver/profiles").glob("*.json"):
        d = json.loads(p.read_text())
        if d["record_id"] == SHOWCASE[track]:
            return d
    raise LookupError(track)


def _ref(root, name):
    return json.loads((root / f"runtime/lake/silver/reference/{name}.json").read_text())


def test_offline_online_no_skew(pipeline_root):
    _, manifest = pipeline_root
    fs = next(s for s in manifest["stages"] if s["stage"] == "feature_store")
    assert fs["result"]["skew_mismatches"] == {}


def test_future_outcomes_are_blocked(pipeline_root):
    root, _ = pipeline_root
    p = _silver(root, "promotion")
    from skillpath.pipeline.s4_feature_store.definitions import compute_fitment
    _, guard = compute_fitment(p, _ref(root, "jds"), _ref(root, "modules"), p["as_of_date"])
    assert "historical_outcomes" in guard["blocked_fields"]


def test_leakage_guard_raises_on_forbidden_input():
    from skillpath.pipeline.s4_feature_store.guards import LeakageError, assert_no_forbidden
    with pytest.raises(LeakageError):
        assert_no_forbidden({"evidence": [{"post_training_score": 80}]})


def test_future_evidence_is_dropped(pipeline_root):
    root, _ = pipeline_root
    p = copy.deepcopy(_silver(root, "promotion"))
    p["evidence"].append({"skill": "stakeholder_mgmt", "rating": 5, "date": "2027-06-01", "source": "360"})
    from skillpath.pipeline.s4_feature_store.definitions import compute_fitment
    f, guard = compute_fitment(p, _ref(root, "jds"), _ref(root, "modules"), p["as_of_date"])
    assert guard["dropped_future_evidence"] == 1
    assert f["current_levels"]["stakeholder_mgmt"] == 2


def test_unsaid_requirements_have_provenance(pipeline_root):
    root, _ = pipeline_root
    p = _silver(root, "onboarding")
    unsaid = {u["skill"]: u for u in p["unstructured"]["unsaid"]}
    assert {"ssis", "stakeholder_mgmt", "incident_mgmt"} <= set(unsaid)
    sources = {prov["source"] for prov in unsaid["ssis"]["provenance"]}
    assert "profile.week1_notes" in sources and "adhoc:KT-0042" in sources


def test_fairness_audit_passes_for_whole_population(pipeline_root):
    _, manifest = pipeline_root
    fa = next(s for s in manifest["stages"] if s["stage"] == "fairness_audit")["result"]
    assert fa["employees_checked"] >= 20
    assert fa["counterfactual_pass_rate"] == 1.0
    assert set(fa["group_parity"]["shift_pattern"]) >= {"general", "rotational"}
