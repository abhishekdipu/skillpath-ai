"""Prefect flow wrapping the SAME stage functions as the plain orchestrator (orchestration/pipeline.py).

Why Prefect: task-level retries, a run UI with per-task state/timings/logs (screenshots for the report),
and a path to scheduling (cron for batch sweeps) without changing stage code.

    uv sync --extra orchestration
    uv run skillpath flow --with-events          # ephemeral local Prefect API
    uv run prefect server start                  # optional: UI at http://127.0.0.1:4200
"""

from __future__ import annotations

from prefect import flow, get_run_logger, task

from skillpath.orchestration.manifest import finish_manifest, new_manifest
from skillpath.orchestration.runner import reset_derived
from skillpath.orchestration.stages import CORE, STAGES

# Ingestion reads external sources -> retry; downstream stages are deterministic -> no retry.
RETRIES = {"ingestion": 2}


def _make_task(name: str):
    @task(name=name, retries=RETRIES.get(name, 0), retry_delay_seconds=1)
    def _run() -> dict:
        from skillpath.orchestration.runner import run_stage
        entry = run_stage(name)
        if entry["status"] == "FAILED":
            raise RuntimeError(entry["error"])
        return entry
    return _run


TASKS = {name: _make_task(name) for name in STAGES}


@flow(name="skillpath-pipeline", log_prints=True)
def skillpath_flow(with_events: bool = False, fresh: bool = True) -> dict:
    logger = get_run_logger()
    if fresh:
        reset_derived()
    manifest = new_manifest("prefect", fresh)
    for name in CORE + (["schedule_events", "evaluation_results"] if with_events else []):
        try:
            entry = TASKS[name]()
        except Exception as exc:  # task exhausted its retries
            manifest["stages"].append({"stage": name, "status": "FAILED", "error": str(exc)})
            manifest["status"] = "FAILED"
            logger.error("stage %s failed: %s - downstream stages skipped", name, exc)
            break
        manifest["stages"].append(entry)
        logger.info("stage %s ok in %s ms", name, entry["duration_ms"])
    return finish_manifest(manifest)


if __name__ == "__main__":
    skillpath_flow(with_events=True)
