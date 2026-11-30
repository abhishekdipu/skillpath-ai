"""Stage 1 - Ingestion: copy source data into the Bronze layer as immutable, enveloped records.

Every Bronze record is wrapped in an envelope with source path, content hash, ingest time and
category, so lineage is never lost. Reads go through a retry wrapper (exponential back-off);
permanent failures are logged and the batch continues.
"""

from __future__ import annotations

import os
import random
import time
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

from skillpath.core import settings
from skillpath.common import log
from skillpath.common.io import parse_front_matter, read_json, sha256_bytes, write_json

STAGE = "ingestion"

# category -> (source glob, parser)
SOURCES = {
    "profiles":  ("profiles/*.json", "json"),
    "catalogue": ("catalogue/*.json", "json"),
    "roles":     ("roles/*.json", "json"),
    "schedules": ("schedules/*.json", "json"),
    "adhoc":     ("adhoc/*.md", "markdown"),
}


class TransientSourceError(IOError):
    """Retryable error (network blip, locked file...)."""


def with_retries(max_attempts: int = 3, base_delay: float = 0.05):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                try:
                    return fn(*args, **kwargs)
                except TransientSourceError as exc:
                    if attempt == max_attempts:
                        raise
                    delay = base_delay * 2 ** (attempt - 1)
                    log.event(STAGE, "transient error, retrying", level="WARN",
                              attempt=attempt, delay_s=delay, error=str(exc))
                    time.sleep(delay)
        return wrapper
    return deco


def _maybe_flaky(path: Path) -> None:
    """Fault injection for demos: SKILLPATH_FLAKY=0.3 makes ~30% of first reads fail transiently."""
    rate = float(os.environ.get("SKILLPATH_FLAKY", "0"))
    if rate and random.random() < rate:
        raise TransientSourceError(f"simulated transient failure reading {path.name}")


@with_retries()
def _read_source(path: Path) -> bytes:
    _maybe_flaky(path)
    return path.read_bytes()


def _envelope(category: str, path: Path, raw: bytes, kind: str) -> dict:
    if kind == "json":
        payload = read_json(path)
    else:
        meta, body = parse_front_matter(raw.decode("utf-8"))
        payload = {"meta": meta, "body": body}
    return {
        "ingest_id": f"{category}:{path.stem}",
        "category": category,
        "source_path": str(path.relative_to(settings.paths().root)),
        "source_sha256": sha256_bytes(raw),
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "run_id": log.run_id(),
        "payload": payload,
    }


def run(source_root: Path | None = None) -> dict:
    """Ingest all source categories into data/bronze/<category>/. Returns a summary."""
    source_root = source_root or settings.paths().source
    summary = {"ingested": 0, "failed": 0, "by_category": {}}
    for category, (pattern, kind) in SOURCES.items():
        ok = 0
        for path in sorted(source_root.glob(pattern)):
            try:
                raw = _read_source(path)
                env = _envelope(category, path, raw, kind)
                write_json(settings.paths().bronze / category / f"{path.stem}.json", env)
                log.audit("ingest", actor="pipeline", subject=env["ingest_id"], sha256=env["source_sha256"])
                ok += 1
            except Exception as exc:  # permanent failure: record and continue
                summary["failed"] += 1
                log.event(STAGE, "ingest failed", level="ERROR", source=str(path), error=str(exc))
        summary["by_category"][category] = ok
        summary["ingested"] += ok
    # Schedule feed presence is checked per employee by the quality gates.
    log.event(STAGE, "ingestion complete", **{k: v for k, v in summary.items() if k != "by_category"},
              by_category=summary["by_category"])
    return summary
