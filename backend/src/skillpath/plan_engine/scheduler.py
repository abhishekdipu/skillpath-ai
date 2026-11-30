"""Capacity-aware, prerequisite-preserving timeline scheduler.

Learning time is modelled per working day (weekly hours / 5), in integer minutes. Calendar
windows (leave, release crunch, travel, shift duty) override the per-day capacity for their dates.
Modules run sequentially in topological order, so every module starts strictly after all of its
prerequisites end - this invariant is re-checked by `validate_prerequisites` after every reschedule.
"""

from __future__ import annotations

from datetime import date, timedelta

from skillpath.core import settings


def next_monday_after(d: date) -> date:
    return d + timedelta(days=7 - d.weekday())


def _is_workday(d: date) -> bool:
    return d.weekday() < 5


def add_working_days(d: date, n: int) -> date:
    while n > 0:
        d += timedelta(days=1)
        if _is_workday(d):
            n -= 1
    return d


def daily_minutes(day: date, baseline_hours: float, calendar: list[dict]) -> int:
    if not _is_workday(day):
        return 0
    hours = baseline_hours
    for c in calendar:
        if c.get("hours_per_week") is None:
            continue
        if date.fromisoformat(c["start"]) <= day <= date.fromisoformat(c["end"]):
            hours = min(hours, float(c["hours_per_week"]))
    return round(hours * 60 / 5)


def schedule(ordered: list[dict], start: date, baseline_hours: float, calendar: list[dict]) -> list[dict]:
    """ordered: [{"module_id", "hours", ...}] -> same dicts with start_date/end_date/eval checkpoint."""
    rules = settings.rules()["plan"]
    horizon = start + timedelta(days=rules["max_horizon_days"])
    buffer_days = rules["review_buffer_working_days"]
    day = start
    out = []
    for m in ordered:
        remaining = round(m["hours"] * 60)
        m_start = None
        while remaining > 0:
            if day > horizon:
                raise ValueError(f"cannot schedule {m['module_id']} within {rules['max_horizon_days']} days")
            cap = daily_minutes(day, baseline_hours, calendar)
            if cap > 0:
                m_start = m_start or day
                remaining -= cap
            if remaining > 0:
                day += timedelta(days=1)
        end = day
        out.append({**m, "start_date": m_start.isoformat(), "end_date": end.isoformat(),
                    "checkpoint_date": add_working_days(end, buffer_days).isoformat()})
        day = add_working_days(end, 1)  # next module starts the next working day
    return out


def validate_prerequisites(items: list[dict], modules: list[dict]) -> list[str]:
    by_id = {m["module_id"]: m for m in modules}
    pos = {i["module_id"]: i for i in items}
    errors = []
    for i in items:
        for p in by_id[i["module_id"]]["prerequisites"]:
            if p in pos and not pos[p]["end_date"] < i["start_date"]:
                errors.append(f"{i['module_id']} starts {i['start_date']} before prerequisite {p} ends {pos[p]['end_date']}")
    return errors


def hours_needed_for_deadline(ordered: list[dict], start: date, calendar: list[dict], deadline: date,
                              current: float, cap: float = 40.0) -> float | None:
    """Smallest weekly learning allocation (0.5 h steps) that lands the final checkpoint by `deadline`."""
    h = current
    while h <= cap:
        items = schedule([dict(m) for m in ordered], start, h, calendar)
        if date.fromisoformat(items[-1]["checkpoint_date"]) <= deadline:
            return h
        h += 0.5
    return None
