"""Command-line entry point: `uv run skillpath <command>`."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from skillpath import config


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="skillpath", description="SkillPath AI pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="batch mode: full end-to-end pipeline")
    r.add_argument("--keep", action="store_true", help="do not reset derived layers first")
    r.add_argument("--with-events", action="store_true", help="also replay sample schedule-change events")

    p = sub.add_parser("plan", help="on-demand mode: (re)generate the plan for one employee")
    p.add_argument("employee_id")

    e = sub.add_parser("event", help="event-driven mode: submit one schedule-change event file and process it")
    e.add_argument("file", type=Path)

    li = sub.add_parser("listen", help="event-driven mode: poll the inbox for events")
    li.add_argument("--once", action="store_true")

    a = sub.add_parser("approve", help="human-in-the-loop: approve or reject a plan version")
    a.add_argument("employee_id")
    a.add_argument("--version", type=int, required=True)
    a.add_argument("--as-role", default="reporting_manager")
    a.add_argument("--approver", required=True)
    a.add_argument("--reject", action="store_true")
    a.add_argument("--comment", default="")

    v = sub.add_parser("view", help="RBAC demo: show a Silver profile as a given role sees it")
    v.add_argument("employee_id")
    v.add_argument("--as-role", required=True)

    s = sub.add_parser("search", help="query the vector/document store")
    s.add_argument("query")

    args = ap.parse_args(argv)
    config.ensure_dirs()

    if args.cmd == "run":
        from skillpath.orchestration.pipeline import run
        m = run(fresh=not args.keep, with_events=args.with_events)
        print(json.dumps({"run_id": m["run_id"], "status": m["status"],
                          "stages": [(s["stage"], s["status"], s["duration_ms"]) for s in m["stages"]],
                          "drift_triggers": m.get("drift", {}).get("triggers")}, indent=2, default=str))
        return 0 if m["status"] == "SUCCESS" else 1

    from skillpath.storage import oltp

    def key(emp: str) -> str:
        k = oltp.key_for_employee(emp)
        if not k:
            raise SystemExit(f"{emp}: not found (quarantined or pipeline not run)")
        return k

    if args.cmd == "plan":
        from skillpath.features.store import materialize
        from skillpath.plan_engine.generator import generate
        materialize()
        plan = generate(key(args.employee_id), trigger="on_demand")
        print((config.PLANS_OUT / f"{plan['employee_key']}_v{plan['version']}.md").read_text())
    elif args.cmd == "event":
        from skillpath.schedule_events.listener import drain_inbox
        shutil.copy(args.file, config.EVENT_INBOX / args.file.name)
        for d in drain_inbox():
            stem = f"{d['plan_id'].removeprefix('PLAN-')}_v{d['from_version']}_to_v{d['to_version']}"
            print((config.DIFFS_OUT / f"{stem}.md").read_text())
    elif args.cmd == "listen":
        from skillpath.schedule_events.listener import drain_inbox, listen
        drain_inbox() if args.once else listen()
    elif args.cmd == "approve":
        k = key(args.employee_id)
        oltp.record_approval(f"PLAN-{k}", args.version, args.as_role, args.approver,
                             "reject" if args.reject else "approve", args.comment)
        print(f"PLAN-{k} v{args.version}: {'REJECTED' if args.reject else 'APPROVED'} by {args.as_role}:{args.approver}")
    elif args.cmd == "view":
        from skillpath.common.io import read_json
        from skillpath.common.rbac import view
        k = key(args.employee_id)
        prof = read_json(config.SILVER / "profiles" / f"{k}.json")
        sched = read_json(config.SILVER / "schedules" / f"{k}.json")
        with oltp.connect() as con:
            pii = dict(con.execute("SELECT full_name, email, phone FROM pii_vault WHERE employee_key=?", (k,)).fetchone())
        rec = {**pii, "employee_key": k, "track": prof["track"],
               "interview_feedback": prof["evidence"] if prof["track"] == "onboarding" else None,
               "feedback_360": prof["evidence"] if prof["track"] == "promotion" else None,
               "appraisals": prof["appraisals"],
               "promotion_committee_notes": prof["restricted"].get("promotion_committee_notes"),
               "calendar": sched["calendar"], "plan": oltp.active_plan(k) and f"PLAN-{k} (active)"}
        print(json.dumps(view({k2: v2 for k2, v2 in rec.items() if v2 is not None}, args.as_role), indent=2))
    elif args.cmd == "search":
        from skillpath.storage.vector import VectorStore
        for h in VectorStore.load().search(args.query, k=5):
            print(f"{h['score']:.3f}  {h['doc_id']}  {h['metadata']}")
    return 0
