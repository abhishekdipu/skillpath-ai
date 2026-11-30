"""Command-line entry point: `uv run skillpath <command>`."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from skillpath.core import settings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="skillpath", description="SkillPath AI pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="batch mode: full end-to-end pipeline")
    r.add_argument("--keep", action="store_true", help="do not reset derived layers first")
    r.add_argument("--with-events", action="store_true", help="also replay sample schedule-change events")

    st = sub.add_parser("stage", help="run a single pipeline stage (used by dvc.yaml)")
    st.add_argument("name")

    sub.add_parser("export-samples", help="copy curated evidence into report/sample_outputs/")

    pf = sub.add_parser("flow", help="run the pipeline as a Prefect flow")
    pf.add_argument("--with-events", action="store_true")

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
    settings.ensure_dirs()

    if args.cmd == "run":
        from skillpath.orchestration.runner import run
        m = run(fresh=not args.keep, with_events=args.with_events)
        print(json.dumps({"run_id": m["run_id"], "status": m["status"],
                          "stages": [(s["stage"], s["status"], s["duration_ms"]) for s in m["stages"]],
                          "drift_triggers": m.get("drift", {}).get("triggers")}, indent=2, default=str))
        return 0 if m["status"] == "SUCCESS" else 1

    if args.cmd == "stage":
        from skillpath.core import log
        from skillpath.orchestration.runner import run_stage
        from skillpath.orchestration.stages import STAGES
        if args.name not in STAGES:
            raise SystemExit(f"unknown stage {args.name}; choose from {list(STAGES)}")
        log.set_run_id(f"stage-{args.name}")
        entry = run_stage(args.name)
        print(json.dumps({k: v for k, v in entry.items() if k != "result"}, default=str))
        return 0 if entry["status"] == "SUCCESS" else 1
    if args.cmd == "export-samples":
        from skillpath.orchestration.manifest import export_samples
        files = export_samples()
        print(f"exported {len(files)} files to report/sample_outputs/")
        return 0
    if args.cmd == "flow":
        from skillpath.orchestration.prefect_flow import skillpath_flow
        m = skillpath_flow(with_events=args.with_events)
        print(json.dumps({"run_id": m["run_id"], "status": m["status"]}, indent=2))
        return 0 if m["status"] == "SUCCESS" else 1

    from skillpath.interfaces import services

    try:
        if args.cmd == "plan":
            plan = services.on_demand_plan(args.employee_id)
            print(services.plan_markdown(args.employee_id, plan["version"]))
        elif args.cmd == "event":
            from skillpath.core.io import read_json
            diff = services.submit_event(read_json(args.file))
            print(services.diff_markdown(diff) if diff else "event already processed (idempotent)")
        elif args.cmd == "listen":
            from skillpath.pipeline.s7_schedule_events.listener import drain_inbox, listen
            drain_inbox() if args.once else listen()
        elif args.cmd == "approve":
            decision = "reject" if args.reject else "approve"
            r = services.approve(args.employee_id, args.version, args.as_role, args.approver, decision, args.comment)
            print(f"{r['plan_id']} v{r['version']}: {'REJECTED' if args.reject else 'APPROVED'} by {args.as_role}:{args.approver}")
        elif args.cmd == "view":
            print(json.dumps(services.role_view(args.employee_id, args.as_role), indent=2))
        elif args.cmd == "search":
            for h in services.search(args.query):
                print(f"{h['score']:.3f}  {h['doc_id']}  {h['metadata']}")
    except services.NotFound as exc:
        raise SystemExit(str(exc)) from exc
    return 0
