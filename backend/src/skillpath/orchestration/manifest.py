"""Run manifests (reproducibility record of every run) and curated evidence export.

A manifest pins: git commit, config versions (rules / features / RBAC), sha256 of every input + config file,
per-stage status / duration / result, and a drift snapshot compared with the previous run.
"""

from __future__ import annotations

import shutil
import subprocess
from datetime import datetime, timezone

from skillpath.core import log, settings
from skillpath.core.io import read_json, sha256_file, write_json
from skillpath.stores import oltp


def _git_commit() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=settings.paths().root,
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        return None

def _input_hashes() -> dict:
    files = sorted(p for p in settings.paths().source.rglob("*") if p.is_file()) + sorted(settings.paths().config_dir.glob("*.yaml"))
    return {str(p.relative_to(settings.paths().root)): sha256_file(p)[:16] for p in files}

def _previous_manifest(current_run: str) -> dict | None:
    runs = sorted((p for p in settings.paths().runs_out.glob("*/manifest.json") if p.parent.name != current_run),
                  key=lambda p: p.parent.name)
    return read_json(runs[-1]) if runs else None

def new_manifest(orchestrator: str, fresh: bool) -> dict:
    """Start a run record. The caller resets derived state first when `fresh` (see runner.reset_derived)."""
    run_id = datetime.now(timezone.utc).strftime("run-%Y%m%dT%H%M%SZ")
    log.set_run_id(run_id)
    settings.ensure_dirs()
    log.event("orchestrator", "run started", run_id=run_id, fresh=fresh, orchestrator=orchestrator)
    return {"run_id": run_id, "orchestrator": orchestrator, "started_at": datetime.now(timezone.utc).isoformat(),
            "git_commit": _git_commit(),
            "versions": {"rules": settings.rules()["rules_version"],
                         "features": settings.feature_registry()["registry_version"],
                         "rbac": settings.rbac_policy()["rbac_version"]},
            "inputs_sha256": _input_hashes(), "stages": [], "status": "RUNNING"}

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
    run_dir = settings.paths().runs_out / manifest["run_id"]
    write_json(run_dir / "manifest.json", manifest)
    log_file = settings.paths().logs / "pipeline.jsonl"
    if log_file.exists():
        lines = [ln for ln in log_file.read_text().splitlines() if f'"run_id": "{manifest["run_id"]}"' in ln]
        (run_dir / "pipeline.jsonl").write_text("\n".join(lines) + "\n")
    log.event("orchestrator", "run finished", status=manifest["status"],
              drift_triggers=len(manifest.get("drift", {}).get("triggers", [])))
    return manifest

def showcase_employee_ids() -> list[str]:
    return settings.rules().get("demo", {}).get("showcase_employee_ids", [])


def export_samples(dest=None) -> list[str]:
    """Copy curated evidence (showcase plans + diffs, quarantine files, latest manifest & logs, fairness report)
    into report/sample_outputs/ so it is versioned in git for the report and evaluators."""
    dest = dest or settings.paths().samples
    if dest.exists():
        shutil.rmtree(dest)
    copied = []
    keys = {k for k in (oltp.key_for_employee(e) for e in showcase_employee_ids()) if k}
    for src_dir, sub in ((settings.paths().plans_out, "plans"), (settings.paths().diffs_out, "diffs")):
        for p in sorted(src_dir.glob("*")):
            if p.name.split("_")[0] in keys:
                (dest / sub).mkdir(parents=True, exist_ok=True)
                shutil.copy(p, dest / sub / p.name)
                copied.append(f"{sub}/{p.name}")
    for p in sorted(settings.paths().quarantine.glob("*.json")):
        (dest / "quarantine").mkdir(parents=True, exist_ok=True)
        shutil.copy(p, dest / "quarantine" / p.name)
        copied.append(f"quarantine/{p.name}")
    runs = sorted(settings.paths().runs_out.glob("*/manifest.json"), key=lambda p: p.parent.name)
    if runs:
        (dest / "run").mkdir(parents=True, exist_ok=True)
        for f in ("manifest.json", "pipeline.jsonl"):
            if (runs[-1].parent / f).exists():
                shutil.copy(runs[-1].parent / f, dest / "run" / f)
                copied.append(f"run/{f}")
    from skillpath.pipeline.s8_evaluation_results.results import EvaluationError, skill_lift
    for k in sorted(keys):
        try:
            write_json(dest / "evaluations" / f"{k}_skill_lift.json", skill_lift(k))
            copied.append(f"evaluations/{k}_skill_lift.json")
        except EvaluationError:
            pass
    gov = settings.paths().governance_out / "fairness_report.json"
    if gov.exists():
        shutil.copy(gov, dest / "fairness_report.json")
        copied.append("fairness_report.json")
    return copied
