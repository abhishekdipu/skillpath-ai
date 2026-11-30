"""Analytical warehouse (DuckDB): history, offline features, quality results, schedule events."""

from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime, timezone

import duckdb

from skillpath.core import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS dim_employee (employee_key VARCHAR, track VARCHAR, target_role_id VARCHAR,
  jd_version VARCHAR, as_of DATE, run_id VARCHAR);
CREATE TABLE IF NOT EXISTS fact_evidence (employee_key VARCHAR, skill VARCHAR, rating INTEGER, date DATE,
  source VARCHAR, run_id VARCHAR);
CREATE TABLE IF NOT EXISTS dim_module (module_id VARCHAR, title VARCHAR, hours DOUBLE, skills JSON,
  prerequisites JSON, rubric_id VARCHAR, catalogue_version VARCHAR);
CREATE TABLE IF NOT EXISTS dim_jd (role_id VARCHAR, version VARCHAR, status VARCHAR, skill VARCHAR, level INTEGER);
CREATE TABLE IF NOT EXISTS feature_values_offline (employee_key VARCHAR, feature_name VARCHAR, value_json VARCHAR,
  as_of DATE, feature_version VARCHAR, run_id VARCHAR, computed_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS quality_results (run_id VARCHAR, record_id VARCHAR, status VARCHAR, n_critical INTEGER,
  checked_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS plan_history (plan_id VARCHAR, version INTEGER, employee_key VARCHAR, track VARCHAR,
  n_modules INTEGER, total_hours DOUBLE, end_date DATE, status VARCHAR, trigger VARCHAR, created_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS schedule_events (event_id VARCHAR, employee_key VARCHAR, type VARCHAR, start_date DATE,
  end_date DATE, hours_per_week DOUBLE, slip_days INTEGER, latency_ms DOUBLE, processed_at TIMESTAMP);
"""


@contextmanager
def connect():
    settings.paths().stores.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(settings.paths().warehouse))
    con.execute(SCHEMA)
    try:
        yield con
    finally:
        con.close()


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def load_reference(modules: list[dict], jds: list[dict], catalogue_version: str) -> None:
    with connect() as con:
        con.execute("DELETE FROM dim_module")
        con.executemany("INSERT INTO dim_module VALUES (?,?,?,?,?,?,?)", [
            (m["module_id"], m["title"], m["hours"], json.dumps(m["skills"]), json.dumps(m["prerequisites"]),
             m["rubric_id"], catalogue_version) for m in modules])
        con.execute("DELETE FROM dim_jd")
        con.executemany("INSERT INTO dim_jd VALUES (?,?,?,?,?)", [
            (j["role_id"], j["version"], j["status"], s, lvl) for j in jds for s, lvl in j["required_skills"].items()])


def load_profiles(profiles: list[dict], run_id: str) -> None:
    with connect() as con:
        con.executemany("INSERT INTO dim_employee VALUES (?,?,?,?,?,?)", [
            (p["employee_key"], p["track"], p.get("target_role_id"), p.get("target_jd_version"), p["as_of_date"], run_id)
            for p in profiles])
        con.executemany("INSERT INTO fact_evidence VALUES (?,?,?,?,?,?)", [
            (p["employee_key"], e["skill"], e["rating"], e["date"], e["source"], run_id)
            for p in profiles for e in p["evidence"]])


def load_quality(report: dict, run_id: str) -> None:
    with connect() as con:
        rows = [(run_id, r, "PASS", 0, _now()) for r in report["passed"]]
        rows += [(run_id, q["record_id"], "QUARANTINED", len(q["critical"]), _now()) for q in report["quarantined"]]
        con.executemany("INSERT INTO quality_results VALUES (?,?,?,?,?)", rows)


def write_offline_features(employee_key: str, feats: dict, as_of: str, version: str, run_id: str) -> None:
    with connect() as con:
        con.execute("DELETE FROM feature_values_offline WHERE employee_key=? AND as_of=? AND feature_version=?",
                    (employee_key, as_of, version))
        con.executemany("INSERT INTO feature_values_offline VALUES (?,?,?,?,?,?,?)", [
            (employee_key, k, json.dumps(v, sort_keys=True, default=str), as_of, version, run_id, _now())
            for k, v in feats.items()])


def read_offline_features(employee_key: str, as_of: str, version: str) -> dict:
    with connect() as con:
        rows = con.execute("""SELECT feature_name, value_json FROM feature_values_offline
                              WHERE employee_key=? AND as_of=? AND feature_version=?""",
                           (employee_key, as_of, version)).fetchall()
        return {n: json.loads(v) for n, v in rows}


def record_plan(plan: dict) -> None:
    with connect() as con:
        con.execute("INSERT INTO plan_history VALUES (?,?,?,?,?,?,?,?,?,?)", (
            plan["plan_id"], plan["version"], plan["employee_key"], plan["track"], len(plan["items"]),
            plan["summary"]["total_hours"], plan["summary"]["final_checkpoint"], plan["status"], plan["trigger"], _now()))


def record_event(ev: dict, employee_key: str, slip_days: int, latency_ms: float) -> None:
    with connect() as con:
        con.execute("INSERT INTO schedule_events VALUES (?,?,?,?,?,?,?,?,?)", (
            ev["event_id"], employee_key, ev["type"], ev.get("start"), ev.get("end"), ev.get("hours_per_week"),
            slip_days, latency_ms, _now()))


def query(sql: str):
    with connect() as con:
        return con.execute(sql).fetchall()
