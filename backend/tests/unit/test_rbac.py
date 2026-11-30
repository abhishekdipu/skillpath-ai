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


def test_authorize_policy_and_self_scope():
    import pytest
    from skillpath.governance.rbac import AccessDenied, UnknownRole, authorize
    authorize("ld_partner", "quality.read")
    authorize("employee", "plans.read", user="E1", subject_employee_id="E1")
    with pytest.raises(AccessDenied):
        authorize("sme_assessor", "quality.read")
    with pytest.raises(AccessDenied):
        authorize("employee", "plans.read", user="E1", subject_employee_id="E2")
    with pytest.raises(UnknownRole):
        authorize("intruder", "quality.read")
