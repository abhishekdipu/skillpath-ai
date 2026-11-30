"""Versioned timeline diff between two plan versions."""

from __future__ import annotations

from datetime import date


def _days(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def timeline_diff(old: dict, new: dict) -> dict:
    old_by = {i["module_id"]: i for i in old["items"]}
    rows = []
    for i in new["items"]:
        o = old_by[i["module_id"]]
        rows.append({
            "module_id": i["module_id"], "title": i["title"],
            "start": [o["start_date"], i["start_date"]], "end": [o["end_date"], i["end_date"]],
            "checkpoint": [o["evaluation"]["checkpoint_date"], i["evaluation"]["checkpoint_date"]],
            "shift_days": _days(o["end_date"], i["end_date"]),
            "changed": o["start_date"] != i["start_date"] or o["end_date"] != i["end_date"],
        })
    return {
        "plan_id": new["plan_id"], "from_version": old["version"], "to_version": new["version"],
        "trigger": new["trigger"],
        "module_order_unchanged": [i["module_id"] for i in old["items"]] == [i["module_id"] for i in new["items"]],
        "final_checkpoint": [old["summary"]["final_checkpoint"], new["summary"]["final_checkpoint"]],
        "plan_slip_days": _days(old["summary"]["final_checkpoint"], new["summary"]["final_checkpoint"]),
        "timeline_status": [old["timeline_status"]["status"], new["timeline_status"]["status"]],
        "modules": rows,
    }


def render_md(d: dict, event: dict) -> str:
    lines = [f"# Timeline diff {d['plan_id']}: v{d['from_version']} → v{d['to_version']}", "",
             f"- **Event:** {event['event_id']} `{event['type']}` {event.get('start') or ''} → {event.get('end') or ''}"
             + (f", {event['hours_per_week']} h/week" if event.get("hours_per_week") is not None else "")
             + (f", new deadline {event['new_deadline']}" if event.get("new_deadline") else ""),
             f"- **Note:** {event.get('note', '')}",
             f"- **Final checkpoint:** {d['final_checkpoint'][0]} → {d['final_checkpoint'][1]} "
             f"(**{d['plan_slip_days']:+d} days**)",
             f"- **Timeline status:** {d['timeline_status'][0]} → {d['timeline_status'][1]}",
             f"- **Module order unchanged / prerequisites intact:** {d['module_order_unchanged']}", "",
             "| Module | Start (v_old → v_new) | End (v_old → v_new) | Checkpoint (v_old → v_new) | Shift |",
             "|--------|-----------------------|---------------------|----------------------------|------:|"]
    for r in d["modules"]:
        mark = "" if r["changed"] else " (unchanged)"
        lines.append(f"| {r['module_id']} {r['title']}{mark} | {r['start'][0]} → {r['start'][1]} | "
                     f"{r['end'][0]} → {r['end'][1]} | {r['checkpoint'][0]} → {r['checkpoint'][1]} | {r['shift_days']:+d}d |")
    return "\n".join(lines) + "\n"
