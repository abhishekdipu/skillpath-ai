import json


def test_malformed_record_is_quarantined(pipeline_root):
    root, manifest = pipeline_root
    q = json.loads((root / "data/quarantine/REC-4004.json").read_text())
    checks = {i["check"] for i in q["issues"] if i["severity"] == "CRITICAL"}
    assert {"schema", "mandatory_fields", "feedback_conflict", "temporal"} <= checks
    silver_ids = {json.loads(p.read_text())["record_id"] for p in (root / "data/silver/profiles").glob("*.json")}
    assert "REC-4004" not in silver_ids
    report = json.loads((root / "data/silver/_gate_report.json").read_text())
    assert sorted(report["passed"]) == ["REC-1001", "REC-2002", "REC-3003"]


def test_quarantine_never_stores_raw_pii(pipeline_root):
    root, _ = pipeline_root
    text = (root / "data/quarantine/REC-4004.json").read_text()
    for raw in ("98765 43210", "2345 6789 0123", "ABCDE1234F", "test.candidate@example.com", "Test Candidate"):
        assert raw not in text


def test_silver_is_pseudonymised(pipeline_root):
    root, _ = pipeline_root
    blob = "".join(p.read_text() for p in (root / "data/silver").rglob("*.json"))
    for raw in ("Priya", "Rahul", "Meera", "@example.com", "+91", "E1001", "E2002", "E3003"):
        assert raw not in blob, raw


def test_rbac_hides_committee_notes():
    from skillpath.common.rbac import view
    rec = {"promotion_committee_notes": "x", "full_name": "y", "calendar": [{"start": "a", "end": "b", "type": "leave"}]}
    v = view(rec, "reporting_manager")
    assert v["promotion_committee_notes"].startswith("<redacted")
    assert v["full_name"].startswith("<redacted")
    assert v["calendar"] == [{"start": "a", "end": "b", "status": "busy"}]
    assert view(rec, "promotion_committee")["promotion_committee_notes"] == "x"
