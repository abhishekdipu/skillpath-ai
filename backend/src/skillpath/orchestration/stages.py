"""The stage registry - the single list of pipeline stages, in run order.

Used by every orchestrator: the plain runner (runner.py), the Prefect flow (prefect_flow.py) and DVC
(`skillpath stage <name>` in dvc.yaml). Stage modules are imported lazily so `--help` stays fast.
"""

from __future__ import annotations

import shutil
from typing import Callable

from skillpath.core import settings
from skillpath.core.io import write_json


def _ingestion():
    from skillpath.pipeline.s1_ingestion import ingest
    return ingest.run()

def _quality_gates():
    from skillpath.pipeline.s2_quality_gates import gate
    return gate.run()

def _storage():
    from skillpath.pipeline.s3_storage import loader
    return loader.run()

def _feature_store():
    from skillpath.pipeline.s4_feature_store import store
    return store.materialize()

def _plan_engine():
    from skillpath.pipeline.s5_planning import generator
    out = [{"plan": p["plan_id"], "v": p["version"], "end": p["summary"]["final_checkpoint"],
            "status": p["timeline_status"]["status"]} for p in generator.run_batch()]
    generator.export_all()
    return out


def _fairness_audit():
    from skillpath.pipeline.s6_fairness_audit.audit import audit
    result = audit()
    write_json(settings.paths().governance_out / "fairness_report.json", result)
    write_json(settings.paths().governance_out / "fairness_summary.json", {   # DVC metrics
        "employees_checked": result["employees_checked"],
        "counterfactual_pass_rate": result["counterfactual_pass_rate"],
        "parity_alerts": len(result["parity_alerts"]),
        **{f"{dim}.{grp}.mean_modules": v["mean_modules"] for dim, g in result["group_parity"].items() for grp, v in g.items()}})
    if result["status"] != "PASS":
        raise RuntimeError(f"fairness counterfactual violations: {result['counterfactual_violations']}")
    return result

def _schedule_events():
    from skillpath.pipeline.s7_schedule_events import listener
    for src in sorted((settings.paths().source / "events").glob("*.json")):
        shutil.copy(src, settings.paths().event_inbox / src.name)
    return [{"plan": d["plan_id"], "slip_days": d["plan_slip_days"], "status": d["timeline_status"]}
            for d in listener.drain_inbox()]


def _evaluation_results():
    from skillpath.pipeline.s8_evaluation_results.results import replay_samples
    return replay_samples()


STAGES: dict[str, Callable[[], object]] = {
    "ingestion": _ingestion,
    "quality_gates": _quality_gates,
    "storage": _storage,
    "feature_store": _feature_store,
    "plan_engine": _plan_engine,
    "fairness_audit": _fairness_audit,
    "schedule_events": _schedule_events,
    "evaluation_results": _evaluation_results,
}

CORE = ["ingestion", "quality_gates", "storage", "feature_store", "plan_engine", "fairness_audit"]
