"""Command-line entry point: `uv run skillpath <command>`."""

from __future__ import annotations

import argparse
import json
import shutil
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
        from skillpath.orchestration.runner import STAGES, run_stage
        if args.name not in STAGES:
            raise SystemExit(f"unknown stage {args.name}; choose from {list(STAGES)}")
        log.set_run_id(f"stage-{args.name}")
        entry = run_stage(args.name)
        print(json.dumps({k: v for k, v in entry.items() if k != "result"}, default=str))
        return 0 if entry["status"] == "SUCCESS" else 1
    if args.cmd == "export-samples":
        from skillpath.orchestration.runner import export_samples
        files = export_samples()
        print(f"exported {len(files)} files to report/sample_outputs/")
        return 0
    if args.cmd == "flow":
        from skillpath.orchestration.prefect_flow import skillpath_flow
        m = skillpath_flow(with_events=args.with_events)
        print(json.dumps({"run_id": m["run_id"], "status": m["status"]}, indent=2))
        return 0 if m["status"] == "SUCCESS" else 1

    from skillpath.stores import oltp

    def key(emp: str) -> str:
        k = oltp.key_for_employee(emp)
        if not k:
            raise SystemExit(f"{emp}: not found (quarantined or pipeline not run)")
        return k

    if args.cmd == "plan":
        from skillpath.pipeline.s4_feature_store.store import materialize
        from skillpath.pipeline.s5_planning.generator import generate
        materialize()
        plan = generate(key(args.employee_id), trigger="on_demand")
        print((settings.paths().plans_out / f"{plan['employee_key']}_v{plan['version']}.md").read_text())
    elif args.cmd == "event":
        from skillpath.pipeline.s7_schedule_events.listener import drain_inbox
        shutil.copy(args.file, settings.paths().event_inbox / args.file.name)
        for d in drain_inbox():
            stem = f"{d['plan_id'].removeprefix('PLAN-')}_v{d['from_version']}_to_v{d['to_version']}"
            print((settings.paths().diffs_out / f"{stem}.md").read_text())
    elif args.cmd == "listen":
        from skillpath.pipeline.s7_schedule_events.listener import drain_inbox, listen
        drain_inbox() if args.once else listen()
    elif args.cmd == "approve":
        k = key(args.employee_id)
        oltp.record_approval(f"PLAN-{k}", args.version, args.as_role, args.approver,
                             "reject" if args.reject else "approve", args.comment)
        print(f"PLAN-{k} v{args.version}: {'REJECTED' if args.reject else 'APPROVED'} by {args.as_role}:{args.approver}")
    elif args.cmd == "view":
        from skillpath.interfaces.services import role_view
        print(json.dumps(role_view(args.employee_id, args.as_role), indent=2))
    elif args.cmd == "search":
        from skillpath.stores.vector import VectorStore
        for h in VectorStore.load().search(args.query, k=5):
            print(f"{h['score']:.3f}  {h['doc_id']}  {h['metadata']}")
    return 0
