"""Stage 7 - End-to-end orchestration with stage-level logging, failure handling and run manifests.

Ingestion -> Quality Gates -> Storage -> Feature Store -> Plan & Evaluation -> (Schedule Event Listener)

Each stage is timed and logged. A failing stage stops downstream stages (they depend on it) and the
run manifest records exactly which stage failed and why. Record-level problems never fail a stage -
they are quarantined instead.
"""

from __future__ import annotations

import shutil
import subprocess
import time
import traceback
from datetime import datetime, timezone

from skillpath import config
from skillpath.common import log
from skillpath.common.io import read_json, sha256_file, write_json
from skillpath.features import store
from skillpath.ingestion import ingest
from skillpath.orchestration import drift
from skillpath.plan_engine import generator
from skillpath.quality_gates import gate
from skillpath.schedule_events import listener
from skillpath.storage import loader

DERIVED = [config.BRONZE, config.SILVER, config.QUARANTINE, config.WAREHOUSE.parent, config.OLTP.parent,
           config.VECTOR.parent, config.PLANS_OUT, config.DIFFS_OUT, config.EVENT_INBOX.parent]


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


def run(fresh: bool = True, with_events: bool = False) -> dict:
    run_id = datetime.now(timezone.utc).strftime("run-%Y%m%dT%H%M%SZ")
    log.set_run_id(run_id)
    if fresh:
        reset_derived()
    config.ensure_dirs()
    manifest = {"run_id": run_id, "started_at": datetime.now(timezone.utc).isoformat(), "git_commit": _git_commit(),
                "versions": {"rules": config.rules()["rules_version"],
                             "features": config.feature_registry()["registry_version"],
                             "rbac": config.rbac_policy()["rbac_version"]},
                "inputs_sha256": _input_hashes(), "stages": [], "status": "RUNNING"}
    log.event("orchestrator", "run started", run_id=run_id, fresh=fresh)

    ctx: dict = {}
    stages = [
        ("ingestion", lambda: ingest.run()),
        ("quality_gates", lambda: ctx.setdefault("gate", gate.run())["report"]),
        ("storage", lambda: loader.run(ctx["gate"])),
        ("feature_store", lambda: store.materialize()),
        ("plan_engine", lambda: [{"plan": p["plan_id"], "v": p["version"], "end": p["summary"]["final_checkpoint"]}
                                 for p in generator.run_batch()]),
    ]
    if with_events:
        def events():
            for src in sorted((config.SYNTHETIC / "events").glob("*.json")):
                shutil.copy(src, config.EVENT_INBOX / src.name)
            return [{"plan": d["plan_id"], "slip_days": d["plan_slip_days"], "status": d["timeline_status"]}
                    for d in listener.drain_inbox()]
        stages.append(("schedule_events", events))

    for name, fn in stages:
        t0 = time.perf_counter()
        try:
            result = fn()
            entry = {"stage": name, "status": "SUCCESS", "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
                     "result": result}
        except Exception as exc:
            entry = {"stage": name, "status": "FAILED", "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
                     "error": str(exc), "traceback": traceback.format_exc(limit=3)}
            manifest["stages"].append(entry)
            manifest["status"] = "FAILED"
            log.event("orchestrator", f"stage {name} FAILED - downstream stages skipped", level="ERROR", error=str(exc))
            break
        manifest["stages"].append(entry)
        log.event("orchestrator", f"stage {name} ok", duration_ms=entry["duration_ms"])
    else:
        manifest["status"] = "SUCCESS"

    if manifest["status"] == "SUCCESS":
        snap = drift.snapshot()
        prev = _previous_manifest(run_id)
        manifest["drift"] = {"snapshot": snap, "triggers": drift.evaluate(snap, (prev or {}).get("drift", {}).get("snapshot"))}
    manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
    write_json(config.RUNS_OUT / run_id / "manifest.json", manifest)
    log_file = config.LOGS / "pipeline.jsonl"
    if log_file.exists():
        lines = [ln for ln in log_file.read_text().splitlines() if f'"run_id": "{run_id}"' in ln]
        (config.RUNS_OUT / run_id / "pipeline.jsonl").write_text("\n".join(lines) + "\n")
    log.event("orchestrator", "run finished", status=manifest["status"],
              drift_triggers=len(manifest.get("drift", {}).get("triggers", [])))
    return manifest
