"""B4: identical inputs must produce byte-identical DVC-tracked outputs (no timestamps / unordered dicts)."""

import hashlib
import os
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TRACKED = ["runtime/lake/bronze", "runtime/lake/silver", "runtime/lake/quarantine", "runtime/stores/vector.json",
           "runtime/outputs/plans", "runtime/outputs/governance/fairness_report.json"]


def _digest(root: Path) -> dict[str, str]:
    out = {}
    for rel in TRACKED:
        p = root / rel
        files = sorted(p.rglob("*")) if p.is_dir() else [p]
        for f in files:
            if f.is_file():
                out[str(f.relative_to(root))] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def test_b4_fresh_runs_are_byte_identical(tmp_path):
    shutil.copytree(REPO / "data" / "synthetic", tmp_path / "data" / "synthetic")
    shutil.copytree(REPO / "config", tmp_path / "config")
    previous = os.environ.get("SKILLPATH_ROOT")
    os.environ["SKILLPATH_ROOT"] = str(tmp_path)
    try:
        from skillpath.orchestration.runner import run
        assert run(fresh=True)["status"] == "SUCCESS"
        first = _digest(tmp_path)
        assert run(fresh=True)["status"] == "SUCCESS"
        second = _digest(tmp_path)
    finally:
        if previous is None:
            os.environ.pop("SKILLPATH_ROOT", None)
        else:
            os.environ["SKILLPATH_ROOT"] = previous
    assert len(first) > 50
    changed = sorted(k for k in first if first[k] != second.get(k))
    assert not changed, changed
