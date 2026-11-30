"""Effective state = Silver base + the durable event log.

Silver is rebuilt from the source systems on every run, but schedule-change events are facts that happened
AFTER ingestion. They live in the OLTP event log (`events_processed`) and are applied on top of Silver
whenever a stage needs the CURRENT picture. Every consumer (features, planning, fairness audit, the
listener, the API) reads through here, so a re-run, an on-demand regeneration and an event-driven
reschedule all see the same schedule and the same deadline.
"""

from __future__ import annotations

from copy import deepcopy

from skillpath.domain.enums import CAPACITY_EVENTS, DEADLINE_EVENTS
from skillpath.stores import lake, oltp


def window(event: dict) -> dict:
    """Calendar window for a capacity event."""
    return {"type": event["type"], "start": event["start"], "end": event["end"],
            "hours_per_week": event["hours_per_week"], "source": event.get("source") or "event",
            "event_id": event["event_id"]}


def schedule(employee_key: str) -> dict:
    sched = deepcopy(lake.schedule(employee_key))
    known = {c.get("event_id") for c in sched["calendar"]}
    applied = 0
    for ev in oltp.processed_events(employee_key):
        if ev["type"] in CAPACITY_EVENTS and ev["event_id"] not in known:
            sched["calendar"].append(window(ev))
            applied += 1
    sched["schedule_version"] = 1 + applied
    return sched


def profile(employee_key: str) -> dict:
    prof = deepcopy(lake.profile(employee_key))
    deadlines = [ev for ev in oltp.processed_events(employee_key) if ev["type"] in DEADLINE_EVENTS]
    if deadlines and prof.get("assignment"):
        latest = deadlines[-1]
        prof["assignment"] = {**prof["assignment"], "deadline": latest["new_deadline"],
                              "deadline_source": latest["event_id"],
                              "original_deadline": prof["assignment"]["deadline"]}
    return prof


def profiles() -> list[dict]:
    return [profile(k) for k in lake.profile_keys()]
