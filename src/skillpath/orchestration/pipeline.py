"""Stage 7 - End-to-end orchestration with stage-level logging, failure handling and run manifests.

Ingestion -> Quality Gates -> Storage -> Feature Store -> Plan & Evaluation -> Fairness audit -> (Schedule events)

`STAGES` is the single registry of stage functions. It is used by:
  * this module's `run()` (plain Python orchestrator, zero extra dependencies)
  * `orchestration/prefect_flow.py` (Prefect flow - same functions wrapped as tasks)
  * `dvc.yaml` (each stage runnable alone via `skillpath stage <name>`)
A failing stage stops downstream stages; record-level problems never fail a stage (they are quarantined).
"""

from __future__ import annotations

import shutil
import subprocess
import time
import traceback
from datetime import datetime, timezone
from typing import Callable

from skillpath import config
from skillpath.common import log
from skillpath.common.io import read_json, sha256_file, write_json


def _ingestion():
    from skillpath.ingestion import ingest
    return ingest.run()


def _quality_gates():
    from skillpath.quality_gates import gate
    return gate.run()


def _storage():
    from skillpath.storage import loader
    return loader.run()


def _feature_store():
    from skillpath.features import store
    return store.materialize()


def _plan_engine():
    from skillpath.plan_engine import generator
    return [{"plan": p["plan_id"], "v": p["version"], "end": p["summary"]["final_checkpoint"],
             "status": p["timeline_status"]["status"]} for p in generator.run_batch()]


def _fairness_audit():
    from skillpath.features.fairness import audit
    result = audit()
    write_json(config.OUTPUTS / "governance" / "fairness_report.json", result)
    write_json(config.OUTPUTS / "governance" / "fairness_summary.json", {   # DVC metrics
        "employees_checked": result["employees_checked"],
        "counterfactual_pass_rate": result["counterfactual_pass_rate"],
        **{f"{dim}.{grp}.mean_modules": v["mean_modules"] for dim, g in result["group_parity"].items() for grp, v in g.items()}})
    if result["status"] != "PASS":
        raise RuntimeError(f"fairness counterfactual violations: {result['counterfactual_violations']}")
    return result


def _schedule_events():
    from skillpath.schedule_events import listener
    for src in sorted((config.SYNTHETIC / "events").glob("*.json")):
        shutil.copy(src, config.EVENT_INBOX / src.name)
    return [{"plan": d["plan_id"], "slip_days": d["plan_slip_days"], "status": d["timeline_status"]}
            for d in listener.drain_inbox()]


STAGES: dict[str, Callable[[], object]] = {
    "ingestion": _ingestion,
    "quality_gates": _quality_gates,
    "storage": _storage,
    "feature_store": _feature_store,
    "plan_engine": _plan_engine,
    "fairness_audit": _fairness_audit,
    "schedule_events": _schedule_events,
}
CORE = ["ingestion", "quality_gates", "storage", "feature_store", "plan_engine", "fairness_audit"]

DERIVED = [config.BRONZE, config.SILVER, config.QUARANTINE, config.WAREHOUSE.parent, config.OLTP.parent,
           config.VECTOR.parent, config.PLANS_OUT, config.DIFFS_OUT, config.EVENT_INBOX.parent,
           config.OUTPUTS / "governance"]


def reset_derived() -> None:
    for d in DERIVED:
        if not d.exists():
            continue
        for child in d.iterdir():
            if child.name == ".gitkeep":
                continue
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    config.ensure_dirs()


def _git_commit() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=config.ROOT,
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        return None


def _input_hashes() -> dict:
    files = sorted(p for p in config.SYNTHETIC.rglob("*") if p.is_file()) + sorted(config.CONFIG_DIR.glob("*.yaml"))
    return {str(p.relative_to(config.ROOT)): sha256_file(p)[:16] for p in files}


def _previous_manifest(current_run: str) -> dict | None:
    runs = sorted((p for p in config.RUNS_OUT.glob("*/manifest.json") if p.parent.name != current_run),
                  key=lambda p: p.parent.name)
    return read_json(runs[-1]) if runs else None


def new_manifest(orchestrator: str, fresh: bool) -> dict:
    run_id = datetime.now(timezone.utc).strftime("run-%Y%m%dT%H%M%SZ")
    log.set_run_id(run_id)
    if fresh:
        reset_derived()
    config.ensure_dirs()
    log.event("orchestrator", "run started", run_id=run_id, fresh=fresh, orchestrator=orchestrator)
    return {"run_id": run_id, "orchestrator": orchestrator, "started_at": datetime.now(timezone.utc).isoformat(),
            "git_commit": _git_commit(),
            "versions": {"rules": config.rules()["rules_version"],
                         "features": config.feature_registry()["registry_version"],
                         "rbac": config.rbac_policy()["rbac_version"]},
            "inputs_sha256": _input_hashes(), "stages": [], "status": "RUNNING"}


def run_stage(name: str) -> dict:
    """Run one stage with timing + logging; returns a manifest stage entry (never raises)."""
    t0 = time.perf_counter()
    try:
        result = STAGES[name]()
        entry = {"stage": name, "status": "SUCCESS", "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
                 "result": result}
        log.event("orchestrator", f"stage {name} ok", duration_ms=entry["duration_ms"])
    except Exception as exc:
        entry = {"stage": name, "status": "FAILED", "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
                 "error": str(exc), "traceback": traceback.format_exc(limit=3)}
        log.event("orchestrator", f"stage {name} FAILED - downstream stages skipped", level="ERROR", error=str(exc))
    return entry


def finish_manifest(manifest: dict) -> dict:
    if manifest["status"] == "RUNNING":
        manifest["status"] = "SUCCESS" if all(s["status"] == "SUCCESS" for s in manifest["stages"]) else "FAILED"
    if manifest["status"] == "SUCCESS":
        from skillpath.orchestration import drift
        snap = drift.snapshot()
        prev = _previous_manifest(manifest["run_id"])
        manifest["drift"] = {"snapshot": snap,
                             "triggers": drift.evaluate(snap, (prev or {}).get("drift", {}).get("snapshot"))}
    manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
    run_dir = config.RUNS_OUT / manifest["run_id"]
    write_json(run_dir / "manifest.json", manifest)
    log_file = config.LOGS / "pipeline.jsonl"
    if log_file.exists():
        lines = [ln for ln in log_file.read_text().splitlines() if f'"run_id": "{manifest["run_id"]}"' in ln]
        (run_dir / "pipeline.jsonl").write_text("\n".join(lines) + "\n")
    log.event("orchestrator", "run finished", status=manifest["status"],
              drift_triggers=len(manifest.get("drift", {}).get("triggers", [])))
    return manifest


def run(fresh: bool = True, with_events: bool = False) -> dict:
    manifest = new_manifest("python", fresh)
    for name in CORE + (["schedule_events"] if with_events else []):
        entry = run_stage(name)
        manifest["stages"].append(entry)
        if entry["status"] == "FAILED":
            manifest["status"] = "FAILED"
            break
    return finish_manifest(manifest)


SHOWCASE = {"REC-1001", "REC-2002", "REC-3003"}


def export_samples(dest=None) -> list[str]:
    """Copy curated evidence (showcase plans + diffs, quarantine files, latest manifest & logs, fairness report)
    into report/sample_outputs/ so it is versioned in git for the report and evaluators."""
    dest = dest or (config.ROOT / "report" / "sample_outputs")
    if dest.exists():
        shutil.rmtree(dest)
    copied = []
    keys = set()
    for p in config.PLANS_OUT.glob("*.json"):
        plan = read_json(p)
        if plan["record_id"] in SHOWCASE:
            keys.add(plan["employee_key"])
    for src_dir, sub in ((config.PLANS_OUT, "plans"), (config.DIFFS_OUT, "diffs")):
        for p in sorted(src_dir.glob("*")):
            if p.name.split("_")[0] in keys:
                (dest / sub).mkdir(parents=True, exist_ok=True)
                shutil.copy(p, dest / sub / p.name)
                copied.append(f"{sub}/{p.name}")
    for p in sorted(config.QUARANTINE.glob("*.json")):
        (dest / "quarantine").mkdir(parents=True, exist_ok=True)
        shutil.copy(p, dest / "quarantine" / p.name)
        copied.append(f"quarantine/{p.name}")
    runs = sorted(config.RUNS_OUT.glob("*/manifest.json"), key=lambda p: p.parent.name)
    if runs:
        (dest / "run").mkdir(parents=True, exist_ok=True)
        for f in ("manifest.json", "pipeline.jsonl"):
            if (runs[-1].parent / f).exists():
                shutil.copy(runs[-1].parent / f, dest / "run" / f)
                copied.append(f"run/{f}")
    gov = config.OUTPUTS / "governance" / "fairness_report.json"
    if gov.exists():
        shutil.copy(gov, dest / "fairness_report.json")
        copied.append("fairness_report.json")
    return copied
