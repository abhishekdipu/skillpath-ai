"""Low-latency operational store (SQLite): active plans, timelines, online features, PII vault."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from skillpath.core import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS pii_vault (
  employee_key TEXT PRIMARY KEY, employee_id TEXT UNIQUE, full_name TEXT, email TEXT, phone TEXT);
CREATE TABLE IF NOT EXISTS plans (
  plan_id TEXT, version INTEGER, parent_version INTEGER, employee_key TEXT, track TEXT, status TEXT,
  created_at TEXT, trigger TEXT, rules_version TEXT, feature_version TEXT, catalogue_version TEXT,
  plan_json TEXT, PRIMARY KEY (plan_id, version));
CREATE TABLE IF NOT EXISTS active_plan (
  employee_key TEXT PRIMARY KEY, plan_id TEXT, version INTEGER);
CREATE TABLE IF NOT EXISTS timeline_items (
  plan_id TEXT, version INTEGER, seq INTEGER, module_id TEXT, start_date TEXT, end_date TEXT, eval_date TEXT,
  PRIMARY KEY (plan_id, version, seq));
CREATE TABLE IF NOT EXISTS online_features (
  employee_key TEXT, feature_name TEXT, value_json TEXT, as_of TEXT, feature_version TEXT,
  PRIMARY KEY (employee_key, feature_name));
CREATE TABLE IF NOT EXISTS events_processed (
  event_id TEXT PRIMARY KEY, employee_key TEXT, type TEXT, processed_at TEXT, latency_ms REAL,
  from_version INTEGER, to_version INTEGER, event_json TEXT);
CREATE TABLE IF NOT EXISTS evaluation_results (
  plan_id TEXT, version INTEGER, module_id TEXT, reviewer_id TEXT, reviewer_role TEXT, passed INTEGER,
  weighted_score REAL, result_json TEXT, recorded_at TEXT, PRIMARY KEY (plan_id, module_id, reviewer_id));
CREATE TABLE IF NOT EXISTS approvals (
  plan_id TEXT, version INTEGER, approver_role TEXT, approver_id TEXT, decision TEXT, comment TEXT, ts TEXT);
"""


@contextmanager
def connect():
    settings.paths().stores.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(settings.paths().oltp)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    _migrate(con)
    try:
        yield con
        con.commit()
    finally:
        con.close()


def _migrate(con: sqlite3.Connection) -> None:
    """Additive, idempotent schema migrations for stores created by older versions."""
    cols = {r["name"] for r in con.execute("PRAGMA table_info(events_processed)")}
    if "event_json" not in cols:
        con.execute("ALTER TABLE events_processed ADD COLUMN event_json TEXT")


def upsert_vault(rows: list[dict]) -> None:
    with connect() as con:
        con.executemany("INSERT OR REPLACE INTO pii_vault VALUES (:employee_key,:employee_id,:full_name,:email,:phone)",
                        [{"phone": None, "email": None, "full_name": None, **r} for r in rows])


def key_for_employee(employee_id: str) -> str | None:
    with connect() as con:
        row = con.execute("SELECT employee_key FROM pii_vault WHERE employee_id=?", (employee_id,)).fetchone()
        return row["employee_key"] if row else None


def vault_index() -> list[tuple[str, str]]:
    """(employee_id, employee_key) pairs - the only join between real ids and pseudonyms."""
    with connect() as con:
        return [(r["employee_id"], r["employee_key"])
                for r in con.execute("SELECT employee_id, employee_key FROM pii_vault ORDER BY employee_id")]


def pii_row(employee_key: str) -> dict:
    """Direct identifiers for one data principal (callers must apply RBAC before showing them)."""
    with connect() as con:
        row = con.execute("SELECT full_name, email, phone FROM pii_vault WHERE employee_key=?", (employee_key,)).fetchone()
        return dict(row) if row else {}


def save_plan(plan: dict, activate: bool = True) -> None:
    with connect() as con:
        con.execute("INSERT OR REPLACE INTO plans VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
            plan["plan_id"], plan["version"], plan.get("parent_version"), plan["employee_key"], plan["track"],
            plan["status"], plan["created_at"], plan["trigger"], plan["versions"]["rules"],
            plan["versions"]["features"], plan["versions"]["catalogue"], json.dumps(plan, default=str)))
        con.execute("DELETE FROM timeline_items WHERE plan_id=? AND version=?", (plan["plan_id"], plan["version"]))
        con.executemany("INSERT INTO timeline_items VALUES (?,?,?,?,?,?,?)", [
            (plan["plan_id"], plan["version"], i["seq"], i["module_id"], i["start_date"], i["end_date"],
             i["evaluation"]["checkpoint_date"]) for i in plan["items"]])
        if activate:
            con.execute("INSERT OR REPLACE INTO active_plan VALUES (?,?,?)",
                        (plan["employee_key"], plan["plan_id"], plan["version"]))


def active_plan(employee_key: str) -> dict | None:
    with connect() as con:
        row = con.execute("""SELECT p.plan_json FROM active_plan a JOIN plans p
                             ON p.plan_id=a.plan_id AND p.version=a.version WHERE a.employee_key=?""",
                          (employee_key,)).fetchone()
        return json.loads(row["plan_json"]) if row else None


def record_event(event: dict, employee_key: str, latency_ms: float, v_from: int, v_to: int) -> None:
    """Durable event log: the system of record for schedule changes (Silver is rebuilt from sources)."""
    with connect() as con:
        con.execute("INSERT OR REPLACE INTO events_processed VALUES (?,?,?,?,?,?,?,?)",
                    (event["event_id"], employee_key, event["type"], datetime.now(timezone.utc).isoformat(),
                     latency_ms, v_from, v_to, json.dumps(event, default=str)))


def processed_events(employee_key: str) -> list[dict]:
    """Every processed schedule event for one employee, in processing order."""
    with connect() as con:
        rows = con.execute("SELECT event_json FROM events_processed WHERE employee_key=? AND event_json IS NOT NULL "
                           "ORDER BY processed_at, rowid", (employee_key,)).fetchall()
        return [json.loads(r["event_json"]) for r in rows]


def event_seen(event_id: str) -> bool:
    with connect() as con:
        return con.execute("SELECT 1 FROM events_processed WHERE event_id=?", (event_id,)).fetchone() is not None


def record_approval(plan_id: str, version: int, role: str, approver_id: str, decision: str, comment: str) -> None:
    with connect() as con:
        con.execute("INSERT INTO approvals VALUES (?,?,?,?,?,?,?)",
                    (plan_id, version, role, approver_id, decision, comment, datetime.now(timezone.utc).isoformat()))
        status = {"approve": "APPROVED", "reject": "REJECTED"}[decision]
        row = con.execute("SELECT plan_json FROM plans WHERE plan_id=? AND version=?", (plan_id, version)).fetchone()
        if row is None:
            raise KeyError(f"plan {plan_id} v{version} not found")
        plan = json.loads(row["plan_json"])
        plan["status"] = status
        plan["approval"] = {"by_role": role, "by": approver_id, "decision": decision, "comment": comment}
        con.execute("UPDATE plans SET status=?, plan_json=? WHERE plan_id=? AND version=?",
                    (status, json.dumps(plan, default=str), plan_id, version))


def record_evaluation(result: dict) -> None:
    with connect() as con:
        con.execute("INSERT OR REPLACE INTO evaluation_results VALUES (?,?,?,?,?,?,?,?,?)", (
            result["plan_id"], result["version"], result["module_id"], result["reviewer_id"], result["reviewer_role"],
            int(result["passed"]), result["weighted_score"], json.dumps(result, default=str),
            datetime.now(timezone.utc).isoformat()))


def evaluation_results(plan_id: str | None = None) -> list[dict]:
    with connect() as con:
        q = "SELECT result_json FROM evaluation_results" + (" WHERE plan_id=?" if plan_id else "") + " ORDER BY recorded_at, rowid"
        rows = con.execute(q, (plan_id,) if plan_id else ()).fetchall()
        return [json.loads(r["result_json"]) for r in rows]


def write_online_features(employee_key: str, feats: dict, as_of: str, version: str) -> None:
    with connect() as con:
        con.executemany("INSERT OR REPLACE INTO online_features VALUES (?,?,?,?,?)", [
            (employee_key, k, json.dumps(v, sort_keys=True, default=str), as_of, version) for k, v in feats.items()])


def read_online_features(employee_key: str) -> dict:
    with connect() as con:
        rows = con.execute("SELECT feature_name, value_json FROM online_features WHERE employee_key=?",
                           (employee_key,)).fetchall()
        return {r["feature_name"]: json.loads(r["value_json"]) for r in rows}
