"""Structured JSON-lines logging + audit trail."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone

from skillpath.core import settings

_RUN_ID = "adhoc"


def set_run_id(run_id: str) -> None:
    global _RUN_ID
    _RUN_ID = run_id


def run_id() -> str:
    return _RUN_ID


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _write(file: str, entry: dict) -> None:
    settings.paths().logs.mkdir(parents=True, exist_ok=True)
    with open(settings.paths().logs / file, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, default=str) + "\n")


def event(stage: str, msg: str, level: str = "INFO", **fields) -> None:
    """Stage-level structured log line (logs/pipeline.jsonl) + concise console echo."""
    entry = {"ts": _now(), "run_id": _RUN_ID, "stage": stage, "level": level, "msg": msg, **fields}
    _write("pipeline.jsonl", entry)
    if level != "DEBUG":
        extra = " ".join(f"{k}={v}" for k, v in fields.items() if not isinstance(v, (dict, list)))
        print(f"[{level:<5}] {stage:<16} {msg} {extra}".rstrip(), file=sys.stderr)


def audit(action: str, actor: str, subject: str, **fields) -> None:
    """Append-only audit log (logs/audit.jsonl): who did what to which record."""
    _write("audit.jsonl", {"ts": _now(), "run_id": _RUN_ID, "action": action, "actor": actor,
                           "subject": subject, **fields})


logging.basicConfig(level=logging.WARNING)
