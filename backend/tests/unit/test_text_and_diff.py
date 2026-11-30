from skillpath.pipeline.s2_quality_gates.unstructured import merge, parse_text
from skillpath.pipeline.s7_schedule_events.diff import timeline_diff


def test_unsaid_vs_confirmed_with_provenance_and_ownership():
    text = "Intro line.\nNot in the JD, but she will own the SSIS legacy job.\nUses Git daily."
    r = parse_text(text, "profile.week1_notes", "REC-1", baseline={"git": 3})
    unsaid = {u["skill"]: u for u in r["unsaid"]}
    assert set(unsaid) == {"ssis"} and unsaid["ssis"]["level"] == 3            # ownership keyword -> level 3
    assert unsaid["ssis"]["provenance"] == [{"source": "profile.week1_notes", "record_id": "REC-1", "line": 2}]
    assert [c["skill"] for c in r["confirmed"]] == ["git"]


def test_merge_keeps_every_provenance():
    a = parse_text("must handle the on-call rota", "notes", "R", {})
    b = parse_text("on call escalation runbook", "adhoc:KT", "KT", {})
    [inc] = [u for u in merge(a, b)["unsaid"] if u["skill"] == "incident_mgmt"]
    assert {p["source"] for p in inc["provenance"]} == {"notes", "adhoc:KT"}


def _plan(version, end, cp, status="ON_TRACK"):
    return {"plan_id": "PLAN-K", "version": version, "trigger": "EVT", "timeline_status": {"status": status},
            "summary": {"final_checkpoint": cp},
            "items": [{"module_id": "A", "title": "A", "start_date": "2026-12-07", "end_date": end,
                       "evaluation": {"checkpoint_date": cp}}]}


def test_timeline_diff_reports_slip():
    d = timeline_diff(_plan(1, "2026-12-11", "2026-12-15"), _plan(2, "2026-12-18", "2026-12-22", "AT_RISK"))
    assert d["plan_slip_days"] == 7 and d["modules"][0]["changed"] and d["timeline_status"] == ["ON_TRACK", "AT_RISK"]
