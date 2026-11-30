import json
from datetime import date


def _plans(root):
    return {p.stem: json.loads(p.read_text()) for p in (root / "runtime/outputs/plans").glob("*.json")}


def test_three_tracks_have_v1_and_v2(pipeline_root):
    root, _ = pipeline_root
    plans = _plans(root)
    tracks_v1 = {p["track"] for p in plans.values() if p["version"] == 1}
    tracks_v2 = {p["track"] for p in plans.values() if p["version"] == 2}
    assert tracks_v1 == tracks_v2 == {"onboarding", "promotion", "poc_shift"}


def test_prerequisites_respected_in_every_version(pipeline_root):
    root, _ = pipeline_root
    from skillpath.pipeline.s5_planning.scheduler import validate_prerequisites
    modules = json.loads((root / "runtime/lake/silver/reference/modules.json").read_text())
    for p in _plans(root).values():
        assert validate_prerequisites(p["items"], modules) == []


def test_every_module_has_evaluation_with_reviewer(pipeline_root):
    root, _ = pipeline_root
    for p in _plans(root).values():
        assert p["status"] == "PENDING_APPROVAL"
        for i in p["items"]:
            e = i["evaluation"]
            assert e["pass_threshold"] > 0 and e["reviewers"] and e["sign_off_required"]
            assert e["checkpoint_date"] > i["end_date"]


def test_release_crunch_shifts_dates_not_content(pipeline_root):
    root, _ = pipeline_root
    diffs = {p.stem: json.loads(p.read_text()) for p in (root / "runtime/outputs/diffs").glob("*.json")}
    crunch = next(d for d in diffs.values() if d["event"]["type"] == "release_crunch")
    assert crunch["module_order_unchanged"]
    assert crunch["plan_slip_days"] > 0
    # modules that finished before the crunch keep their dates
    first = crunch["modules"][0]
    assert date.fromisoformat(first["end"][0]) < date.fromisoformat(crunch["event"]["start"])
    assert not first["changed"]


def test_deadline_pull_in_flags_at_risk_for_human(pipeline_root):
    root, _ = pipeline_root
    diffs = [json.loads(p.read_text()) for p in (root / "runtime/outputs/diffs").glob("*.json")]
    d = next(x for x in diffs if x["event"]["type"] == "poc_deadline_shift")
    assert d["timeline_status"] == ["ON_TRACK", "AT_RISK"]
    v2 = next(p for p in _plans(root).values() if p["track"] == "poc_shift" and p["version"] == 2)
    opts = v2["timeline_status"]["options_for_human"]
    assert opts["weekly_hours_needed_to_meet_deadline"] > v2["capacity"]["baseline_hours_per_week"]


def test_duplicate_event_is_idempotent(pipeline_root):
    root, _ = pipeline_root
    from skillpath.pipeline.s7_schedule_events.listener import process_event
    ev = json.loads((root / "data/synthetic/events/EVT-001_release_crunch_E1001.json").read_text())
    assert process_event(ev) is None
