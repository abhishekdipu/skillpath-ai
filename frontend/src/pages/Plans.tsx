import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { fmtDate } from "../lib/format";
import { useMeta } from "../lib/meta";
import { getSession } from "../lib/session";
import type { Plan } from "../lib/types";
import { Badge, Card, PageHead, Stat, State } from "../components/ui";
import { Gantt } from "../components/Gantt";
import { SkillBars } from "../components/SkillBars";
import { EmployeeCards, useEmployee } from "../components/EmployeePicker";

function Approval({ plan, empId, onDone }: { plan: Plan; empId: string; onDone: () => void }) {
  const [approver, setApprover] = useState("");
  const [comment, setComment] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const required = plan.approval_required_from;
  const { role } = getSession();
  const act = async (decision: "approve" | "reject") => {
    setErr(null);
    try { await api.approve(empId, { version: plan.version, decision, approver: approver || required.toUpperCase(), comment }); onDone(); }
    catch (e) { setErr((e as Error).message); }
  };
  if (plan.approval) {
    return <div className={`banner ${plan.approval.decision === "approve" ? "ok" : "bad"} small`}>
      <b>{plan.status}</b> by {plan.approval.by_role} <code>{plan.approval.by}</code>{plan.approval.comment && <> — “{plan.approval.comment}”</>}
    </div>;
  }
  if (role !== required) {
    return <div className="banner info small">🔒 Only the <b>{required.replace(/_/g, " ")}</b> may approve or reject this version.
      You are viewing as <b>{role.replace(/_/g, " ")}</b>; switch role in the sidebar to decide.</div>;
  }
  return (
    <div className="form">
      <label className="f">Approver id ({required.replace(/_/g, " ")})<input value={approver} placeholder="e.g. MGR-21" onChange={(e) => setApprover(e.target.value)} /></label>
      <label className="f" style={{ gridColumn: "span 2" }}>Comment<input value={comment} onChange={(e) => setComment(e.target.value)} /></label>
      <div className="row"><button className="btn ok" onClick={() => act("approve")}>Approve</button><button className="btn danger" onClick={() => act("reject")}>Reject</button></div>
      {err && <p className="err">{err}</p>}
    </div>
  );
}

export default function Plans() {
  const { id, emps, select } = useEmployee();
  const { skill } = useMeta();
  const plans = useAsync(() => (id ? api.plans(id) : Promise.resolve([])), [id]);
  const ins = useAsync(() => (id ? api.insights(id) : Promise.resolve(null)), [id]);
  const [ver, setVer] = useState<number | null>(null);
  const [compare, setCompare] = useState(false);
  useEffect(() => { setVer(null); }, [id]);

  const all = plans.data ?? [];
  const plan = all.find((p) => p.version === ver) ?? all.find((p) => p.is_active) ?? all[all.length - 1];
  const prev = plan && all.find((p) => p.version === plan.parent_version);
  const f = ins.data?.features as Record<string, any> | undefined;

  return (
    <>
      <PageHead title="Plans & evaluation criteria" sub="Prerequisite-ordered, capacity-aware training plan per employee, with a post-training evaluation (task, rubric, pass threshold, named reviewers) attached to every module. Every version needs human approval." />
      <EmployeeCards emps={emps} id={id} select={select} />
      <State loading={plans.loading} error={plans.error} />
      {plan && <>
        <div className="row" style={{ marginBottom: 14 }}>
          <b>{plan.plan_id}</b>
          <select value={plan.version} onChange={(e) => setVer(Number(e.target.value))}>
            {all.map((p) => <option key={p.version} value={p.version}>v{p.version} · {p.trigger}{p.is_active ? " (active)" : ""}</option>)}
          </select>
          <Badge v={plan.status} /> <Badge v={plan.timeline_status.status} />
          {prev && <label className="row small"><input type="checkbox" checked={compare} onChange={(e) => setCompare(e.target.checked)} /> compare with v{prev.version}</label>}
          <span className="spacer" />
          <span className="small muted">rules <code>{plan.versions.rules}</code> · features <code>{plan.versions.features}</code> · catalogue <code>{plan.versions.catalogue}</code></span>
        </div>
        {plan.timeline_status.status === "AT_RISK" && plan.timeline_status.options_for_human && (
          <div className="banner bad">
            <b>⚠ At risk:</b> final checkpoint {plan.summary.final_checkpoint} is after the deadline {plan.deadline}. Options for the {plan.approval_required_from}:
            <ul style={{ margin: "6px 0 0" }}>
              <li>Raise learning allocation to <b>{plan.timeline_status.options_for_human.weekly_hours_needed_to_meet_deadline ?? "n/a"} h/week</b> (currently {plan.capacity.baseline_hours_per_week})</li>
              <li>Defer supplementary modules: {plan.timeline_status.options_for_human.deferrable_supplementary_modules.join(", ") || "none"}</li>
            </ul>
            <div className="small muted" style={{ marginTop: 6 }}>{plan.timeline_status.options_for_human.note}</div>
          </div>
        )}
        <div className="grid g4" style={{ marginBottom: 18 }}>
          <Stat k="JD / target match" v={`${Math.round(plan.gap_summary.jd_match_score * 100)}%`} s={plan.target} />
          <Stat k="Modules" v={plan.summary.modules} s={`${plan.summary.total_hours} h total`} />
          <Stat k="Capacity" v={`${plan.capacity.baseline_hours_per_week} h/wk`} s={plan.capacity.fallback_used ? "fallback default" : "HRMS feed"} />
          <Stat k="Final checkpoint" v={fmtDate(plan.summary.final_checkpoint)} s={plan.deadline ? `deadline ${fmtDate(plan.deadline)}` : `starts ${fmtDate(plan.plan_start)}`} />
        </div>
        <Card title="Timeline">
          <Gantt items={plan.items} ghost={compare && prev ? prev.items : undefined} windows={plan.capacity.calendar} deadline={plan.deadline} />
        </Card>
        <div className="grid g2">
          <Card title="Skill gaps (current vs required)">
            {f && <SkillBars levels={f.current_levels} req={f.requirements} source={f.requirement_source} />}
            {plan.gap_summary.uncovered_skills.length > 0 && <p className="err small">Not coverable by catalogue: {plan.gap_summary.uncovered_skills.map(skill).join(", ")}</p>}
          </Card>
          <Card title={<>Unsaid requirements <span className="muted small">(found in notes / docs, not in the JD)</span></>}>
            {!ins.data?.unstructured.unsaid.length && <p className="muted">None found.</p>}
            {ins.data?.unstructured.unsaid.map((u) => (
              <div key={u.skill} style={{ marginBottom: 12 }}>
                <div className="row"><b>{skill(u.skill)}</b><Badge v="unsaid">required level {u.level}</Badge></div>
                {u.evidence.map((ev, i) => (
                  <div key={i} className="small muted" style={{ marginTop: 3 }}>“{ev}” <code>{u.provenance[i].source}:L{u.provenance[i].line}</code></div>
                ))}
              </div>
            ))}
          </Card>
        </div>
        <Card title="Modules & evaluation criteria">
          <table>
            <thead><tr><th>#</th><th>Module</th><th>Why</th><th>Dates</th><th>Evaluation</th><th>Pass ≥</th><th>Reviewers</th></tr></thead>
            <tbody>{plan.items.map((i) => (
              <tr key={i.module_id}>
                <td>{i.seq}</td>
                <td><b>{i.module_id}</b> {i.title}<div className="small"><Badge v={i.priority} /> {i.hours} h{i.prerequisites.length > 0 && <span className="muted"> · needs {i.prerequisites.join(", ")}</span>}</div></td>
                <td className="small muted">{i.reason}</td>
                <td className="small">{fmtDate(i.start_date)} → {fmtDate(i.end_date)}<div className="muted">check {fmtDate(i.evaluation.checkpoint_date)}</div></td>
                <td className="small"><b>{i.evaluation.evaluation_type.replace(/_/g, " ")}</b> <span className="muted">({i.evaluation.rubric_id} v{i.evaluation.rubric_version})</span>
                  <div>{i.evaluation.task}</div>
                  <div className="muted">{i.evaluation.criteria.map((c) => `${c.name} ${Math.round(c.weight * 100)}%`).join(" · ")}</div></td>
                <td><b>{i.evaluation.pass_threshold}</b></td>
                <td className="small">{i.evaluation.reviewers.map((r, n) => <div key={n}>{r.role.replace(/_/g, " ")} <code>{r.id}</code>{r.mode && <span className="muted"> ({r.mode})</span>}</div>)}</td>
              </tr>
            ))}</tbody>
          </table>
        </Card>
        <div className="grid g2">
          <Card title="Human approval"><Approval plan={plan} empId={id!} onDone={plans.reload} /></Card>
          <Card title="Reference documents (vector store)">
            {plan.references.map((r) => <div key={r.doc_id} className="row small" style={{ marginBottom: 6 }}><code>{r.doc_id}</code><Badge v="b">{r.metadata.kind}</Badge><span className="spacer" /><span className="muted">score {r.score}</span></div>)}
          </Card>
        </div>
      </>}
    </>
  );
}
