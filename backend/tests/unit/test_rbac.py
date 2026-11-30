from skillpath.governance.rbac import view


def test_rbac_hides_committee_notes():
    rec = {"promotion_committee_notes": "x", "full_name": "y", "calendar": [{"start": "a", "end": "b", "type": "leave"}]}
    v = view(rec, "reporting_manager")
    assert v["promotion_committee_notes"].startswith("<redacted")
    assert v["full_name"].startswith("<redacted")
    assert v["calendar"] == [{"start": "a", "end": "b", "status": "busy"}]
    assert view(rec, "promotion_committee")["promotion_committee_notes"] == "x"


def test_unknown_role_is_rejected():
    import pytest
    with pytest.raises(PermissionError):
        view({}, "hacker")
