"""Paths and configuration loading."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("SKILLPATH_ROOT", Path(__file__).resolve().parents[2]))
CONFIG_DIR = ROOT / "config"
DATA = ROOT / "data"
SYNTHETIC = DATA / "synthetic"
BRONZE = DATA / "bronze"
SILVER = DATA / "silver"
QUARANTINE = DATA / "quarantine"
WAREHOUSE = DATA / "warehouse" / "skillpath.duckdb"
OLTP = DATA / "oltp" / "skillpath.sqlite"
VECTOR = DATA / "vector" / "index.json"
EVENT_INBOX = DATA / "events" / "inbox"
EVENT_PROCESSED = DATA / "events" / "processed"
LOGS = ROOT / "logs"
OUTPUTS = ROOT / "outputs"
PLANS_OUT = OUTPUTS / "plans"
DIFFS_OUT = OUTPUTS / "diffs"
RUNS_OUT = OUTPUTS / "runs"

# Pseudonymisation salt. In production this lives in a secrets manager.
PSEUDO_SALT = os.environ.get("SKILLPATH_SALT", "dev-only-salt")


@lru_cache
def load_yaml(name: str) -> dict:
    with open(CONFIG_DIR / name, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def rules() -> dict:
    return load_yaml("rules.yaml")


def feature_registry() -> dict:
    return load_yaml("feature_registry.yaml")


def rbac_policy() -> dict:
    return load_yaml("rbac.yaml")


def ensure_dirs() -> None:
    for p in (BRONZE, SILVER, QUARANTINE, WAREHOUSE.parent, OLTP.parent, VECTOR.parent,
              EVENT_INBOX, EVENT_PROCESSED, LOGS, PLANS_OUT, DIFFS_OUT, RUNS_OUT):
        p.mkdir(parents=True, exist_ok=True)
