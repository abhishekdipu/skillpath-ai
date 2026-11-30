"""Runtime settings: every path the system reads or writes, resolved from ONE root.

Nothing is computed at import time, so tests (or a second deployment) only need to set SKILLPATH_ROOT.

    repo root
    ├── config/              versioned rules, feature registry, RBAC          (git)
    ├── data/synthetic/      source inputs                                     (git)
    └── runtime/             ALL generated state                               (git-ignored)
        ├── lake/{bronze,silver,quarantine}/
        ├── stores/{oltp.sqlite,warehouse.duckdb,vector.json}
        ├── events/{inbox,processed}/
        ├── outputs/{plans,diffs,governance,runs}/
        └── logs/
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

# backend/src/skillpath/core/settings.py -> parents[4] is the repo root
_DEFAULT_ROOT = Path(__file__).resolve().parents[4]


@dataclass(frozen=True)
class Paths:
    root: Path

    # --- versioned inputs ---
    @property
    def config_dir(self) -> Path: return self.root / "config"
    @property
    def source(self) -> Path: return self.root / "data" / "synthetic"

    # --- runtime (generated) ---
    @property
    def runtime(self) -> Path: return self.root / "runtime"
    @property
    def bronze(self) -> Path: return self.runtime / "lake" / "bronze"
    @property
    def silver(self) -> Path: return self.runtime / "lake" / "silver"
    @property
    def quarantine(self) -> Path: return self.runtime / "lake" / "quarantine"
    @property
    def stores(self) -> Path: return self.runtime / "stores"
    @property
    def oltp(self) -> Path: return self.stores / "oltp.sqlite"
    @property
    def warehouse(self) -> Path: return self.stores / "warehouse.duckdb"
    @property
    def vector(self) -> Path: return self.stores / "vector.json"
    @property
    def events(self) -> Path: return self.runtime / "events"
    @property
    def event_inbox(self) -> Path: return self.events / "inbox"
    @property
    def event_processed(self) -> Path: return self.events / "processed"
    @property
    def outputs(self) -> Path: return self.runtime / "outputs"
    @property
    def plans_out(self) -> Path: return self.outputs / "plans"
    @property
    def diffs_out(self) -> Path: return self.outputs / "diffs"
    @property
    def governance_out(self) -> Path: return self.outputs / "governance"
    @property
    def runs_out(self) -> Path: return self.outputs / "runs"
    @property
    def logs(self) -> Path: return self.runtime / "logs"

    # --- other project folders ---
    @property
    def frontend_dist(self) -> Path: return self.root / "frontend" / "dist"
    @property
    def samples(self) -> Path: return self.root / "report" / "sample_outputs"


def root() -> Path:
    return Path(os.environ.get("SKILLPATH_ROOT", _DEFAULT_ROOT)).resolve()


@lru_cache
def _paths(root_str: str) -> Paths:
    return Paths(Path(root_str))


def paths() -> Paths:
    return _paths(str(root()))


def salt() -> str:
    """Pseudonymisation salt. In production this lives in a secrets manager."""
    return os.environ.get("SKILLPATH_SALT", "dev-only-salt")


@lru_cache
def _yaml(root_str: str, name: str) -> dict:
    with open(Path(root_str) / "config" / name, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_yaml(name: str) -> dict:
    return _yaml(str(root()), name)


def rules() -> dict:
    return load_yaml("rules.yaml")


def feature_registry() -> dict:
    return load_yaml("feature_registry.yaml")


def rbac_policy() -> dict:
    return load_yaml("rbac.yaml")


def ensure_dirs() -> None:
    p = paths()
    for d in (p.bronze, p.silver, p.quarantine, p.stores, p.event_inbox, p.event_processed,
              p.plans_out, p.diffs_out, p.governance_out, p.runs_out, p.logs):
        d.mkdir(parents=True, exist_ok=True)
