"""Stage 6 - Event-driven schedule recalculation.

A work-schedule change event (release crunch, leave, travel, shift duty, PoC deadline shift) is
dropped into data/events/inbox/. The listener validates it, updates the Silver schedule, re-schedules
the ACTIVE plan with the SAME module order (content never changes because of capacity), re-validates
prerequisites, stores a new plan version and writes a versioned timeline diff.
"""

from __future__ import annotations

import shutil
import time
from copy import deepcopy
from datetime import date, datetime, timezone

from skillpath.core import settings
from skillpath.core import log
from skillpath.core.io import read_json, write_json
from skillpath.pipeline.s5_planning.generator import finalise
from skillpath.pipeline.s5_planning.scheduler import schedule, validate_prerequisites
from skillpath.pipeline.s7_schedule_events.diff import render_md, timeline_diff
from skillpath.stores import oltp
from skillpath.stores import olap
from skillpath.pipeline.s3_storage.loader import reference

STAGE = "schedule_events"
CAPACITY_TYPES = {"release_crunch", "approved_leave", "client_travel", "shift_duty", "quarter_end_close", "audit"}
DEADLINE_TYPES = {"poc_deadline_shift"}


class EventError(ValueError):
    pass


def validate_event(ev: dict) -> None:
    for f in ("event_id", "employee_id", "type"):
        if not ev.get(f):
            raise EventError(f"event missing '{f}'")
    if ev["type"] not in CAPACITY_TYPES | DEADLINE_TYPES:
        raise EventError(f"unsupported event type {ev['type']}")
    if ev["type"] in CAPACITY_TYPES:
        s, e = date.fromisoformat(ev["start"]), date.fromisoformat(ev["end"])
        if e < s:
            raise EventError("event end before start")
        if not 0 <= float(ev["hours_per_week"]) <= 40:
            raise EventError("hours_per_week out of range")
    else:
        date.fromisoformat(ev["new_deadline"])


def process_event(ev: dict) -> dict | None:
    t0 = time.perf_counter()
    validate_event(ev)
    if oltp.event_seen(ev["event_id"]):
        log.event(STAGE, "duplicate event ignored (idempotent)", event_id=ev["event_id"])
        return None
    key = oltp.key_for_employee(ev["employee_id"])
    if not key:
        raise EventError(f"no pseudonymised employee for {ev['employee_id']} (quarantined or unknown)")
    old = oltp.active_plan(key)
    if not old:
        raise EventError(f"no active plan for {key}")

    sched_path = settings.paths().silver / "schedules" / f"{key}.json"
    sched = read_json(sched_path)
    new = deepcopy(old)
    if ev["type"] in CAPACITY_TYPES:
        sched["calendar"].append({"type": ev["type"], "start": ev["start"], "end": ev["end"],
                                  "hours_per_week": ev["hours_per_week"], "source": ev.get("source", "event"),
                                  "event_id": ev["event_id"]})
        sched["schedule_version"] = sched.get("schedule_version", 1) + 1
        write_json(sched_path, sched)
    else:
        new["deadline"] = ev["new_deadline"]

    modules = reference("modules")
    by_id = {m["module_id"]: m for m in modules}
    ordered = [dict(by_id[i["module_id"]]) for i in old["items"]]
    rescheduled = schedule(ordered, date.fromisoformat(old["plan_start"]),
                           sched["baseline_learning_hours_per_week"], sched["calendar"])
    for item, r in zip(new["items"], rescheduled):
        item["start_date"], item["end_date"] = r["start_date"], r["end_date"]
        item["evaluation"]["checkpoint_date"] = r["checkpoint_date"]
    errors = validate_prerequisites(new["items"], modules)
    if errors:
        raise EventError(f"reschedule would break prerequisites: {errors}")

    new.update({"version": old["version"] + 1, "parent_version": old["version"], "trigger": ev["event_id"],
                "created_at": datetime.now(timezone.utc).isoformat(), "status": "PENDING_APPROVAL",
                "capacity": {**old["capacity"], "calendar": sched["calendar"]}})
    new.pop("approval", None)
    finalise(new, modules)

    d = timeline_diff(old, new)
    latency = round((time.perf_counter() - t0) * 1000, 2)
    d["latency_ms"] = latency
    stem = f"{key}_v{old['version']}_to_v{new['version']}"
    write_json(settings.paths().diffs_out / f"{stem}.json", {"event": ev, **d})
    (settings.paths().diffs_out / f"{stem}.md").write_text(render_md(d, ev), encoding="utf-8")
    oltp.record_event(ev["event_id"], key, ev["type"], latency, old["version"], new["version"])
    olap.record_event(ev, key, d["plan_slip_days"], latency)
    log.audit("reschedule", actor="schedule_listener", subject=new["plan_id"], event_id=ev["event_id"],
              from_version=old["version"], to_version=new["version"])
    log.event(STAGE, "plan rescheduled", event_id=ev["event_id"], employee_key=key,
              version=f"v{old['version']}->v{new['version']}", slip_days=d["plan_slip_days"],
              status=new["timeline_status"]["status"], latency_ms=latency)
    return d


def drain_inbox() -> list[dict]:
    """Process every event currently in the inbox (event-driven mode, one pass)."""
    results = []
    failed_dir = settings.paths().event_inbox / "failed"
    for path in sorted(settings.paths().event_inbox.glob("*.json")):
        try:
            res = process_event(read_json(path))
            if res:
                results.append(res)
            shutil.move(str(path), settings.paths().event_processed / path.name)
        except Exception as exc:
            failed_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), failed_dir / path.name)
            log.event(STAGE, "event failed", level="ERROR", file=path.name, error=str(exc))
    return results


def listen(poll_seconds: float = 2.0, max_loops: int | None = None) -> None:
    """Simple polling listener. In production: Kafka / EventBridge / webhook consumer."""
    loops = 0
    log.event(STAGE, "listening for schedule events", inbox=str(settings.paths().event_inbox))
    while max_loops is None or loops < max_loops:
        drain_inbox()
        loops += 1
        time.sleep(poll_seconds)
