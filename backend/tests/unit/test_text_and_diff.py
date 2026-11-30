from skillpath.pipeline.s2_quality_gates.unstructured import merge, parse_text
from skillpath.pipeline.s7_schedule_events.diff import timeline_diff


def test_unsaid_vs_confirmed_with_provenance_and_ownership():
    text = "Intro line.\nNot in the JD, but she will own the SSIS legacy job.\nUses Git daily."
    r = parse_text(text, "profile.week1_notes", "REC-1", baseline={"git": 3})
    unsaid = {u["skill"]: u for u in r["unsaid"]}
    assert set(unsaid) == {"ssis"} and unsaid["ssis"]["level"] == 3            # ownership keyword -> level 3
    assert unsaid["ssis"]["provenance"] == [{"source": "profile.week1_notes", "record_id": "REC-1", "line": 2, "extractor": "rules"}]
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


def test_b6_parity_alerts_respect_band_and_min_group_size():
    from skillpath.pipeline.s6_fairness_audit.audit import parity_alerts
    rows = lambda *m: [{"modules": x} for x in m]  # noqa: E731
    groups = {"shift_pattern": {"general": rows(6, 6, 6, 6), "rotational": rows(2, 2, 2), "tiny": rows(1)}}
    alerts = parity_alerts(groups, (0.8, 1.25), 3)
    # population mean = 31/8 = 3.875 -> general 1.55x and rotational 0.52x are outside the band; tiny (n=1) is ignored
    assert [(a["group"], a["n"]) for a in alerts] == [("general", 4), ("rotational", 3)]


def test_d3_overloaded_teams():
    from skillpath.orchestration.drift import overloaded_teams
    th = {"team_min_plans": 1, "team_events_per_plan": 1.0, "team_avg_slip_days": 21}
    stats = {"MGR-1": {"plans": 2, "events": 5, "events_per_plan": 2.5, "avg_slip_days": 4},
             "MGR-2": {"plans": 3, "events": 1, "events_per_plan": 0.333, "avg_slip_days": 30},
             "MGR-3": {"plans": 4, "events": 1, "events_per_plan": 0.25, "avg_slip_days": 5}}
    assert overloaded_teams(stats, th) == ["MGR-1", "MGR-2"]


def test_d1_chroma_store_matches_the_vector_store_interface(tmp_path, monkeypatch):
    """Adapter logic with a tiny deterministic embedding function (no model download in unit tests)."""
    import pytest
    pytest.importorskip("chromadb")
    from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

    class Bag(EmbeddingFunction):
        VOCAB = ["airflow", "dag", "bedrock", "rag", "retrieval", "sql"]

        def __init__(self):
            pass

        def __call__(self, input: Documents) -> Embeddings:
            return [[float(t.lower().count(w)) + 0.01 for w in self.VOCAB] for t in input]

        @staticmethod
        def name() -> str:
            return "bag-test"

    monkeypatch.setenv("SKILLPATH_ROOT", str(tmp_path))
    from skillpath.stores.vector import ChromaStore
    cs = ChromaStore(embedding_function=Bag())
    cs.add("MODULE:M05", "Airflow DAG fundamentals", {"kind": "module", "employee_key": None})
    cs.add("DOC:POC", "Bedrock RAG retrieval guide", {"kind": "poc_guide", "employee_key": "EK-1"})
    cs.build()
    hits = cs.search("rag retrieval", k=2)
    assert hits[0]["doc_id"] == "DOC:POC" and hits[0]["metadata"]["employee_key"] == "EK-1"
    assert cs.search("airflow", k=1, where={"kind": "module"})[0]["metadata"]["employee_key"] is None


def test_d2_llm_extractor_is_additive_validated_and_flagged(monkeypatch):
    """Fake Anthropic client: no network, no spend. Checks validation, additivity and the review flag."""
    import json as _json
    from types import SimpleNamespace as NS
    from skillpath.pipeline.s2_quality_gates import llm_extractor, unstructured

    reply = {"requirements": [
        {"skill": "stakeholder_mgmt", "level": 3, "line": 2, "evidence": "paraphrase"},   # new -> added, flagged
        {"skill": "ssis", "level": 3, "line": 1, "evidence": "dup"},                      # rules found it -> skipped
        {"skill": "kubernetes", "level": 2, "line": 1, "evidence": "x"},                  # not in taxonomy -> dropped
        {"skill": "git", "level": 2, "line": 99, "evidence": "x"},                        # no such line -> dropped
    ]}

    class FakeMessages:
        def create(self, **kw):
            assert kw["output_config"]["format"]["type"] == "json_schema" and kw["fallbacks"] == "default"
            return NS(stop_reason="end_turn", model=kw["model"], content=[NS(type="text", text=_json.dumps(reply))])

    monkeypatch.setattr(llm_extractor, "_client", lambda: NS(beta=NS(messages=FakeMessages())))
    monkeypatch.setenv("SKILLPATH_EXTRACTOR", "llm")
    text = "She will own the nightly SSIS job.\nShe chairs the weekly sync with the Finance leads."
    r = unstructured.parse_text(text, "profile.week1_notes", "REC-1", baseline={})
    items = {u["skill"]: u for u in r["unsaid"]}
    assert set(items) == {"ssis", "stakeholder_mgmt"}
    assert items["stakeholder_mgmt"]["needs_human_review"] and not items["ssis"]["needs_human_review"]
    assert items["stakeholder_mgmt"]["evidence"] == ["She chairs the weekly sync with the Finance leads."]   # source quote
    assert items["stakeholder_mgmt"]["provenance"][0]["extractor"] == "llm"


def test_d2_llm_extractor_falls_back_on_refusal(monkeypatch):
    from types import SimpleNamespace as NS
    from skillpath.pipeline.s2_quality_gates import llm_extractor
    fake = NS(beta=NS(messages=NS(create=lambda **kw: NS(stop_reason="refusal", content=[], model="m"))))
    assert llm_extractor.extract("anything", "s", "r", client=fake) == []
