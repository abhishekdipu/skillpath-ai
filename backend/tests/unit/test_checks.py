from skillpath.pipeline.s2_quality_gates.checks import (check_catalogue, check_feedback_conflict, check_jd_version,
                                                       check_mandatory, check_temporal)

JDS = [{"role_id": "R", "version": "v2", "status": "superseded"}, {"role_id": "R", "version": "v3", "status": "current"}]


def test_sharp_feedback_conflict_is_critical():
    rec = {"interview_feedback": [{"skill": "sql", "rating": 5}, {"skill": "sql", "rating": 1}]}
    [i] = check_feedback_conflict(rec)
    assert i["severity"] == "CRITICAL" and "sql" in i["detail"]


def test_mild_disagreement_passes():
    assert check_feedback_conflict({"interview_feedback": [{"skill": "sql", "rating": 4}, {"skill": "sql", "rating": 3}]}) == []


def test_missing_mandatory_field_per_track():
    rec = {"record_id": "R1", "employee_id": "E", "track": "onboarding", "as_of_date": "2026-11-30", "manager_id": "M"}
    missing = {i["detail"].split("'")[1] for i in check_mandatory(rec)}
    assert {"join_date", "target_jd_version", "resume"} <= missing


def test_superseded_jd_warns_with_fallback_and_unknown_is_critical():
    [w] = check_jd_version({"target_role_id": "R", "target_jd_version": "v2"}, JDS)
    assert w["severity"] == "WARN" and "v3" in w["fallback"]
    [c] = check_jd_version({"target_role_id": "R", "target_jd_version": "v9"}, JDS)
    assert c["severity"] == "CRITICAL"


def test_temporal_contradictions():
    rec = {"track": "onboarding", "as_of_date": "2026-11-30", "join_date": "2026-12-15",
           "week1_notes": {"date": "2026-11-20"}}
    assert len(check_temporal(rec)) == 2


def test_catalogue_cycle_and_bad_weights():
    mods = [{"module_id": "X", "skills": {"sql": 1}, "prerequisites": ["Y"], "rubric_id": "R"},
            {"module_id": "Y", "skills": {"sql": 1}, "prerequisites": ["X"], "rubric_id": "R"}]
    rubrics = [{"rubric_id": "R", "criteria": [{"name": "a", "weight": 0.5}]}]
    details = " ".join(i["detail"] for i in check_catalogue(mods, rubrics))
    assert "cycle" in details and "weights sum" in details
