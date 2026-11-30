"""Plain-Python orchestrator: Ingestion -> Quality Gates -> Storage -> Feature Store -> Planning ->
Fairness audit -> (Schedule events), with stage-level logging, fail-fast and a run manifest.

A failing stage stops downstream stages (they depend on it); record-level problems never fail a stage -
they are quarantined instead. The same stage functions are run by the Prefect flow and by DVC.
"""

from __future__ import annotations

import shutil
import time
import traceback

from skillpath.core import log, settings
from skillpath.orchestration.manifest import finish_manifest, new_manifest
from skillpath.orchestration.stages import CORE, STAGES


def _derived() -> list:
    """Runtime folders rebuilt by a fresh run. Run manifests and logs are kept (drift compares runs)."""
    p = settings.paths()
    return [p.runtime / "lake", p.stores, p.events, p.plans_out, p.diffs_out, p.governance_out]

def reset_derived() -> None:
    for d in _derived():
        if d.exists():
            shutil.rmtree(d)
    settings.ensure_dirs()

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

def run(fresh: bool = True, with_events: bool = False) -> dict:
    if fresh:
        reset_derived()
    manifest = new_manifest("python", fresh)
    for name in CORE + (["schedule_events", "evaluation_results"] if with_events else []):
        entry = run_stage(name)
        manifest["stages"].append(entry)
        if entry["status"] == "FAILED":
            manifest["status"] = "FAILED"
            break
    return finish_manifest(manifest)
