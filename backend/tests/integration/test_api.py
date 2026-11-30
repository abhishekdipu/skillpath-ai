"""HTTP API integration tests against a REAL uvicorn server (subprocess) on the isolated test data.

Uses only the standard library (urllib) - no extra HTTP client dependency.
"""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def api(pipeline_root):
    root, _ = pipeline_root
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "skillpath.interfaces.api.app:app", "--port", str(port), "--log-level", "warning"],
        env={**os.environ, "SKILLPATH_ROOT": str(root)}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}/api"
    for _ in range(100):
        try:
            urllib.request.urlopen(f"{base}/health", timeout=0.5)
            break
        except OSError:
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.fail(f"API did not start: {proc.stdout.read().decode()[-2000:]}")
    yield base
    proc.terminate()
    proc.wait(timeout=5)


def call(base, path, method="GET", body=None, role="ld_partner", user=None):
    headers = {"content-type": "application/json"}
    if role:
        headers["X-Role"] = role
    if user:
        headers["X-User"] = user
    req = urllib.request.Request(f"{base}{path}", method=method,
                                 data=None if body is None else json.dumps(body).encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or "null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or "null")


def test_meta_is_the_single_source_of_truth(api):
    code, meta = call(api, "/meta")
    assert code == 200
    assert {t["value"] for t in meta["tracks"]} == {"onboarding", "promotion", "poc_shift"}
    assert {e["kind"] for e in meta["event_types"]} == {"capacity", "deadline"}
    assert meta["showcase_employee_ids"] == ["E1001", "E2002", "E3003"]


def test_quality_report_lists_passed_and_quarantined(api):
    code, q = call(api, "/quality")
    assert code == 200 and len(q["passed"]) == 21
    assert {r["record_id"] for r in q["quarantined"]} == {"REC-4004", "REC-5901", "REC-5902"}


def test_plans_are_typed_and_versioned(api):
    code, plans = call(api, "/employees/E1001/plans")
    assert code == 200 and [p["version"] for p in plans] == [1, 2]
    assert sum(p["is_active"] for p in plans) == 1
    assert all(i["evaluation"]["reviewers"] for p in plans for i in p["items"])


def test_quarantined_employee_is_404(api):
    assert call(api, "/employees/E4004/plans")[0] == 404


def test_rbac_view_as_redacts_and_rejects_unknown_role(api):
    code, v = call(api, "/employees/E2002/view?role=reporting_manager")
    assert code == 200 and v["promotion_committee_notes"].startswith("<redacted")
    assert call(api, "/employees/E2002/view?role=hacker")[0] == 400


def test_event_webhook_reschedules_rejects_bad_input_and_is_idempotent(api):
    ev = {"event_id": "API-LEAVE-1", "employee_id": "E2002", "type": "approved_leave",
          "start": "2027-01-11", "end": "2027-01-15", "hours_per_week": 0, "source": "test"}
    code, diff = call(api, "/events", "POST", ev)
    assert code == 200 and diff["module_order_unchanged"] and diff["plan_slip_days"] >= 0
    assert call(api, "/events", "POST", ev)[0] == 409                                    # duplicate
    assert call(api, "/events", "POST", {**ev, "event_id": "X", "end": "2027-01-01"})[0] == 422   # end < start
    assert call(api, "/events", "POST", {**ev, "event_id": "Y", "type": "party"})[0] == 422


def test_approval_flow(api):
    body = {"version": 2, "decision": "approve", "approver": "MGR-21"}
    assert call(api, "/employees/E1001/approvals", "POST", body, role="poc_manager")[0] == 403   # not the designated approver
    assert call(api, "/employees/E1001/approvals", "POST", body, role="ld_partner")[0] == 403    # may not approve at all
    code, r = call(api, "/employees/E1001/approvals", "POST", body, role="reporting_manager")
    assert code == 200 and r["decision"] == "approve"
    _, plans = call(api, "/employees/E1001/plans")
    assert next(p for p in plans if p["version"] == 2)["status"] == "APPROVED"


def test_b3_requests_without_a_role_are_rejected_but_meta_is_public(api):
    assert call(api, "/quality", role=None)[0] == 401
    assert call(api, "/quality", role="intruder")[0] == 401
    assert call(api, "/meta", role=None)[0] == 200


def test_b3_permissions_per_role(api):
    assert call(api, "/quality", role="sme_assessor")[0] == 403          # no quality-queue access
    assert call(api, "/quality", role="dpo")[0] == 200
    assert call(api, "/employees/E2002/insights", role="sme_assessor")[0] == 403
    assert call(api, "/employees/E2002/view?role=dpo", role="reporting_manager")[0] == 403   # view-as is governance-only
    assert call(api, "/runs", "POST", {"with_events": False}, role="employee", user="E1001")[0] == 403


def test_b3_employees_only_see_their_own_records(api):
    code, rows = call(api, "/employees", role="employee", user="E1001")
    assert code == 200 and [r["employee_id"] for r in rows] == ["E1001"]
    assert call(api, "/employees/E1001/plans", role="employee", user="E1001")[0] == 200
    assert call(api, "/employees/E2002/plans", role="employee", user="E1001")[0] == 403
    code, diffs = call(api, "/diffs", role="employee", user="E1001")
    assert code == 200 and all(d["plan_id"].endswith(diffs[0]["plan_id"][-10:]) for d in diffs)


def test_d4_evaluation_results_and_skill_lift(api):
    scores = {"Functional correctness": 90, "Code / artefact quality": 80,
              "Operational readiness (tests, logging, runbook)": 80, "Explains design choices": 70}
    body = {"module_id": "M05", "scores": scores, "reviewer_id": "SME-DATA-03"}
    assert call(api, "/employees/E1001/evaluations", "POST", body, role="ld_partner")[0] == 403        # no permission
    assert call(api, "/employees/E1001/evaluations", "POST", body, role="poc_manager")[0] == 403       # not a reviewer of M05
    assert call(api, "/employees/E1001/evaluations", "POST", {**body, "scores": {"x": 1}}, role="sme_assessor")[0] == 422
    code, r = call(api, "/employees/E1001/evaluations", "POST", body, role="sme_assessor")
    assert code == 200 and r["passed"] and r["weighted_score"] == 82.0 and r["skills_demonstrated"] == {"airflow": 2}
    code, lift = call(api, "/employees/E1001/evaluations", role="reporting_manager")
    assert code == 200 and lift["modules_passed"] >= 1 and lift["per_skill"]["airflow"]["after"] == 2
    assert lift["lift_points"] >= 1
