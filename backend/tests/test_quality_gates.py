import json


def test_malformed_record_is_quarantined(pipeline_root):
    root, manifest = pipeline_root
    q = json.loads((root / "runtime/lake/quarantine/REC-4004.json").read_text())
    checks = {i["check"] for i in q["issues"] if i["severity"] == "CRITICAL"}
    assert {"schema", "mandatory_fields", "feedback_conflict", "temporal"} <= checks
    silver_ids = {json.loads(p.read_text())["record_id"] for p in (root / "runtime/lake/silver/profiles").glob("*.json")}
    assert "REC-4004" not in silver_ids
    report = json.loads((root / "runtime/lake/silver/_gate_report.json").read_text())
    assert {"REC-1001", "REC-2002", "REC-3003"} <= set(report["passed"])
    assert {q["record_id"] for q in report["quarantined"]} == {"REC-4004", "REC-5901", "REC-5902"}


def test_superseded_jd_is_repinned_with_warning(pipeline_root):
    root, _ = pipeline_root
    prof = next(json.loads(p.read_text()) for p in (root / "runtime/lake/silver/profiles").glob("*.json")
                if json.loads(p.read_text())["record_id"] == "REC-5008")
    assert prof["target_jd_version"] == "v3"
    assert any(f["check"] == "jd_version" and f["severity"] == "WARN" for f in prof["quality_flags"])


def test_missing_schedule_feed_uses_fallback(pipeline_root):
    root, _ = pipeline_root
    fallback = [json.loads(p.read_text()) for p in (root / "runtime/lake/silver/schedules").glob("*.json")]
    assert sum(1 for s in fallback if s["fallback"]) == 2


def test_quarantine_never_stores_raw_pii(pipeline_root):
    root, _ = pipeline_root
    text = (root / "runtime/lake/quarantine/REC-4004.json").read_text()
    for raw in ("98765 43210", "2345 6789 0123", "ABCDE1234F", "example.com", "Test Candidate"):
        assert raw not in text


def test_silver_is_pseudonymised(pipeline_root):
    root, _ = pipeline_root
    import re
    blob = "".join(p.read_text() for p in (root / "runtime/lake/silver").rglob("*.json"))
    for raw in ("@example.com", "+91", "E1001", "E2002", "E3003"):
        assert raw not in blob, raw
    for prof in (root / "data/synthetic/profiles").glob("*.json"):
        rec = json.loads(prof.read_text())
        if rec["record_id"] in {"REC-4004", "REC-5901", "REC-5902"}:
            continue
        for token in rec["full_name"].split():
            assert not re.search(rf"\b{token}\b", blob), token


def test_rbac_hides_committee_notes():
    from skillpath.governance.rbac import view
    rec = {"promotion_committee_notes": "x", "full_name": "y", "calendar": [{"start": "a", "end": "b", "type": "leave"}]}
    v = view(rec, "reporting_manager")
    assert v["promotion_committee_notes"].startswith("<redacted")
    assert v["full_name"].startswith("<redacted")
    assert v["calendar"] == [{"start": "a", "end": "b", "status": "busy"}]
    assert view(rec, "promotion_committee")["promotion_committee_notes"] == "x"
