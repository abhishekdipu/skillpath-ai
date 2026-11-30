"""Plan repository: the one place plans and timeline diffs are persisted and read back.

    OLTP (SQLite)  system of record: every plan version, the active pointer, timeline items, approvals, events
    OLAP (DuckDB)  history for analytics (plan_history, schedule_events)
    files          runtime/outputs/{plans,diffs}/ - JSON + Markdown exports for humans, the report and DVC
"""

from __future__ import annotations

import json

from skillpath.core import settings
from skillpath.core.io import read_json, write_json
from skillpath.stores import olap, oltp


# Version bookkeeping that varies run-to-run; kept in OLTP, left out of the (DVC-tracked) file exports so
# identical inputs produce byte-identical outputs.
VOLATILE = {"created_at", "is_active"}


def save(plan: dict, markdown: str) -> None:
    oltp.save_plan(plan)
    olap.record_plan(plan)
    export(plan, markdown)


def export(plan: dict, markdown: str) -> None:
    """Deterministic JSON + Markdown export of one plan version."""
    stem = f"{plan['employee_key']}_v{plan['version']}"
    write_json(settings.paths().plans_out / f"{stem}.json", {k: v for k, v in plan.items() if k not in VOLATILE})
    (settings.paths().plans_out / f"{stem}.md").write_text(markdown, encoding="utf-8")


def all_versions() -> list[dict]:
    """Every stored plan version (all employees), from the OLTP system of record."""
    with oltp.connect() as con:
        rows = con.execute("SELECT plan_json FROM plans ORDER BY employee_key, version").fetchall()
    return [json.loads(r["plan_json"]) for r in rows]


def active(employee_key: str) -> dict | None:
    return oltp.active_plan(employee_key)


def versions(employee_key: str) -> list[dict]:
    with oltp.connect() as con:
        rows = con.execute("SELECT plan_json FROM plans WHERE employee_key=? ORDER BY version", (employee_key,)).fetchall()
        act = con.execute("SELECT version FROM active_plan WHERE employee_key=?", (employee_key,)).fetchone()
    plans = [json.loads(r["plan_json"]) for r in rows]
    for p in plans:
        p["is_active"] = bool(act and act["version"] == p["version"])
    return plans


def diff_stem(employee_key: str, v_from: int, v_to: int) -> str:
    return f"{employee_key}_v{v_from}_to_v{v_to}"


def save_diff(diff: dict, markdown: str) -> None:
    key = diff["plan_id"].removeprefix("PLAN-")
    stem = diff_stem(key, diff["from_version"], diff["to_version"])
    write_json(settings.paths().diffs_out / f"{stem}.json", diff)
    (settings.paths().diffs_out / f"{stem}.md").write_text(markdown, encoding="utf-8")


def diffs(employee_key: str | None = None) -> list[dict]:
    files = sorted(settings.paths().diffs_out.glob("*.json"))
    return [read_json(p) for p in files if employee_key is None or p.name.startswith(employee_key + "_")]


def diff_markdown(employee_key: str, v_from: int, v_to: int) -> str:
    return (settings.paths().diffs_out / f"{diff_stem(employee_key, v_from, v_to)}.md").read_text()


def plan_markdown(employee_key: str, version: int) -> str:
    return (settings.paths().plans_out / f"{employee_key}_v{version}.md").read_text()
