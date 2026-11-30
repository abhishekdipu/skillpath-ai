import pytest

from skillpath.domain.catalogue import formal_baseline, prerequisite_depth, select_modules, topo_order

M = [
    {"module_id": "A", "skills": {"python": 3}, "prerequisites": []},
    {"module_id": "B", "skills": {"airflow": 2}, "prerequisites": ["A"]},
    {"module_id": "C", "skills": {"airflow": 4}, "prerequisites": ["B"]},
    {"module_id": "D", "skills": {"sql": 3}, "prerequisites": []},
]


def test_selects_level_steps_and_unmet_prerequisites():
    sel = select_modules({"airflow": 4}, {"python": 1}, M)
    assert set(sel) == {"A", "B", "C"}
    assert sel["A"]["reason"].startswith("prerequisite of")


def test_skips_prerequisite_already_satisfied():
    sel = select_modules({"airflow": 2}, {"python": 3}, M)
    assert set(sel) == {"B"}


def test_flags_skill_no_module_can_reach():
    sel = select_modules({"sql": 5}, {}, M)
    assert sel["_uncovered"]["skills"] == ["sql"]


def test_topological_order_respects_prerequisites():
    order = topo_order(["C", "A", "B", "D"], M, {"D": 9})
    assert order.index("A") < order.index("B") < order.index("C")
    assert prerequisite_depth(["A", "B", "C"], M) == 3


def test_cycle_is_rejected():
    cyc = [{"module_id": "X", "skills": {}, "prerequisites": ["Y"]}, {"module_id": "Y", "skills": {}, "prerequisites": ["X"]}]
    with pytest.raises(ValueError):
        topo_order(["X", "Y"], cyc, {})


def test_formal_baseline_poc_vs_pinned_jd():
    jds = [{"role_id": "R", "version": "v1", "status": "superseded", "required_skills": {"a": 1}},
           {"role_id": "R", "version": "v2", "status": "current", "required_skills": {"a": 3}}]
    assert formal_baseline("onboarding", jds, "R", "v1") == {"a": 1}
    assert formal_baseline("onboarding", jds, "R") == {"a": 3}
    assert formal_baseline("poc_shift", jds, assignment={"target_stack": {"rag": 3}}) == {"rag": 3}
