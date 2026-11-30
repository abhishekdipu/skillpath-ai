"""Human-readable Markdown rendering of a plan (used for file exports, the report and the CLI)."""

from __future__ import annotations

from skillpath.domain.taxonomy import label


def plan_markdown(plan: dict) -> str:
    g = plan["gap_summary"]
    lines = [f"# Learning plan {plan['plan_id']} v{plan['version']} - {plan['track_label']}",
             "",
             f"- **Employee key:** `{plan['employee_key']}` (pseudonymised)  ",
             f"- **Target:** {plan['target']}  |  **Status:** {plan['status']} (approval by {plan['approval_required_from']})  ",
             f"- **Trigger:** {plan['trigger']}  |  **Plan start:** {plan['plan_start']}  |  "
             f"**Capacity:** {plan['capacity']['baseline_hours_per_week']} h/week  ",
             f"- **JD match:** {g['jd_match_score']}  |  **Gaps:** " + ", ".join(f"{label(s)} +{v}" for s, v in g["skill_gaps"].items()) + "  ",
             f"- **Unsaid (not in JD):** {', '.join(label(s) for s in g['unsaid_skills']) or '-'}  ",
             f"- **Not coverable by catalogue (flag to L&D):** {', '.join(label(s) for s in g['uncovered_skills']) or '-'}  ",
             f"- **Timeline:** {plan['timeline_status']['status']}"
             + (f" (deadline {plan['deadline']})" if plan.get("deadline") else ""),
             "",
             "| # | Module | Priority | Hours | Start | End | Evaluation | Pass ≥ | Reviewers | Checkpoint |",
             "|---|--------|----------|------:|-------|-----|------------|-------:|-----------|------------|"]
    for i in plan["items"]:
        e = i["evaluation"]
        rev = ", ".join(f"{r['role']}:{r['id']}" for r in e["reviewers"])
        lines.append(f"| {i['seq']} | {i['module_id']} {i['title']} | {i['priority']} | {i['hours']} | {i['start_date']} | "
                     f"{i['end_date']} | {e['evaluation_type']} ({e['rubric_id']} v{e['rubric_version']}) | "
                     f"{e['pass_threshold']} | {rev} | {e['checkpoint_date']} |")
    opts = plan["timeline_status"].get("options_for_human")
    if opts:
        lines += ["", "**⚠ At risk - options for the PoC manager:**",
                  f"- Increase learning allocation to {opts['weekly_hours_needed_to_meet_deadline']} h/week",
                  f"- Defer supplementary modules: {', '.join(opts['deferrable_supplementary_modules']) or 'none'}",
                  f"- {opts['note']}"]
    lines += ["", "**Evaluation tasks**", ""]
    lines += [f"- **{i['module_id']}**: {i['evaluation']['task']}" for i in plan["items"]]
    return "\n".join(lines) + "\n"
