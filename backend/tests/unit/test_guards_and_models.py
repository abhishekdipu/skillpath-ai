import pytest

from skillpath.domain.models import Plan, ScheduleEvent, contract
from skillpath.pipeline.s4_feature_store.guards import LeakageError, assert_no_forbidden, point_in_time, skew_diff


def test_point_in_time_drops_future_and_blocks_labels():
    prof = {"evidence": [{"date": "2026-10-01"}, {"date": "2027-01-01"}], "appraisals": [{"date": "2027-03-31"}],
            "historical_outcomes": [{"type": "promotion_outcome"}], "restricted": {"x": 1}}
    p, rep = point_in_time(prof, "2026-11-30")
    assert len(p["evidence"]) == 1 and p["appraisals"] == []
    assert rep["dropped_future_evidence"] == 1 and set(rep["blocked_fields"]) == {"historical_outcomes", "restricted"}
    assert "historical_outcomes" not in p


def test_forbidden_input_raises_even_when_nested_or_as_type():
    with pytest.raises(LeakageError):
        assert_no_forbidden({"a": [{"post_training_score": 1}]})
    with pytest.raises(LeakageError):
        assert_no_forbidden({"rows": [{"type": "promotion_outcome", "value": "promoted"}]})


def test_skew_diff():
    assert skew_diff({"a": 1, "b": 2}, {"a": 1, "b": 3}) == ["b"]


@pytest.mark.parametrize("bad", [
    {"type": "release_crunch", "start": "2026-12-10", "end": "2026-12-01", "hours_per_week": 1},   # end < start
    {"type": "release_crunch", "start": "2026-12-01", "end": "2026-12-10"},                       # no hours
    {"type": "release_crunch", "start": "2026-12-01", "end": "2026-12-10", "hours_per_week": 99}, # out of range
    {"type": "poc_deadline_shift"},                                                              # no new_deadline
    {"type": "party"},                                                                           # unknown type
])
def test_schedule_event_contract_rejects_bad_shapes(bad):
    with pytest.raises(ValueError):
        ScheduleEvent.model_validate({"event_id": "E", "employee_id": "X", **bad})


def test_contract_forbids_unknown_fields():
    with pytest.raises(ValueError):
        contract(Plan, {"plan_id": "P", "surprise": True})


def test_d4_rubric_scoring():
    import pytest
    from skillpath.pipeline.s8_evaluation_results.results import EvaluationError, score
    rubric = {"pass_threshold": 70, "criteria": [{"name": "a", "weight": 0.6}, {"name": "b", "weight": 0.4}]}
    assert score(rubric, {"a": 80, "b": 60}) == (72.0, True)
    assert score(rubric, {"a": 60, "b": 70}) == (64.0, False)
    with pytest.raises(EvaluationError):
        score(rubric, {"a": 80})                      # missing criterion
    with pytest.raises(EvaluationError):
        score(rubric, {"a": 120, "b": 50})            # out of range
