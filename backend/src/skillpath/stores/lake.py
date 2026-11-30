"""Data-lake access layer: the ONLY module that knows where Bronze, Silver and Quarantine records live.

Stages read and write through these functions instead of building paths themselves, so the lake layout
(or its backend - local files today, object storage tomorrow) can change in one place.

    bronze/<category>/<stem>.json        immutable, enveloped source records
    silver/profiles/<employee_key>.json  clean, masked, pseudonymised profiles
    silver/schedules/<employee_key>.json capacity calendars (keyed by pseudonym)
    silver/adhoc/<doc_id>.json           masked ad-hoc documents with provenance
    silver/features/<employee_key>.json  materialised feature snapshot + guard report
    silver/reference/<name>.json         catalogue, rubrics, SME directory, JDs
    silver/_gate_report.json             last quality-gate summary
    quarantine/<record_id>.json          failed records (masked) + reasons
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from skillpath.core import settings
from skillpath.core.io import read_json, write_json


def _all(folder: Path) -> list[dict]:
    return [read_json(p) for p in sorted(folder.glob("*.json"))]


# ---------------- Bronze ----------------
def write_bronze(category: str, stem: str, envelope: dict) -> None:
    write_json(settings.paths().bronze / category / f"{stem}.json", envelope)


def bronze_records(category: str) -> list[dict]:
    return _all(settings.paths().bronze / category)


def bronze_payload(category: str, stem: str) -> Any:
    return read_json(settings.paths().bronze / category / f"{stem}.json")["payload"]


# ---------------- Silver: reference data ----------------
def write_reference(name: str, obj: Any) -> None:
    write_json(settings.paths().silver / "reference" / f"{name}.json", obj)


def reference(name: str) -> Any:
    return read_json(settings.paths().silver / "reference" / f"{name}.json")


# ---------------- Silver: profiles ----------------
def write_profile(profile: dict) -> None:
    write_json(settings.paths().silver / "profiles" / f"{profile['employee_key']}.json", profile)


def profile(employee_key: str) -> dict:
    return read_json(settings.paths().silver / "profiles" / f"{employee_key}.json")


def profiles() -> list[dict]:
    return _all(settings.paths().silver / "profiles")


def profile_keys() -> list[str]:
    return [p.stem for p in sorted((settings.paths().silver / "profiles").glob("*.json"))]


# ---------------- Silver: schedules ----------------
def write_schedule(schedule: dict) -> None:
    write_json(settings.paths().silver / "schedules" / f"{schedule['employee_key']}.json", schedule)


def schedule(employee_key: str) -> dict:
    return read_json(settings.paths().silver / "schedules" / f"{employee_key}.json")


def schedules() -> list[dict]:
    return _all(settings.paths().silver / "schedules")


# ---------------- Silver: ad-hoc documents ----------------
def write_adhoc(doc: dict) -> None:
    write_json(settings.paths().silver / "adhoc" / f"{doc['doc_id']}.json", doc)


def adhoc_docs() -> list[dict]:
    return _all(settings.paths().silver / "adhoc")


# ---------------- Silver: feature snapshots ----------------
def write_features(snapshot: dict) -> None:
    write_json(settings.paths().silver / "features" / f"{snapshot['employee_key']}.json", snapshot)


def features(employee_key: str) -> dict:
    return read_json(settings.paths().silver / "features" / f"{employee_key}.json")


def all_features() -> list[dict]:
    return _all(settings.paths().silver / "features")


# ---------------- gate report ----------------
def write_gate_report(report: dict) -> None:
    write_json(settings.paths().silver / "_gate_report.json", report)


def gate_report() -> dict | None:
    p = settings.paths().silver / "_gate_report.json"
    return read_json(p) if p.exists() else None


# ---------------- Quarantine ----------------
def write_quarantine(record_id: str, obj: dict) -> None:
    write_json(settings.paths().quarantine / f"{record_id}.json", obj)


def quarantined() -> list[dict]:
    return _all(settings.paths().quarantine)
