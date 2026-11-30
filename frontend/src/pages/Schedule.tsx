import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { fmtDate } from "../lib/format";
import { useMeta } from "../lib/meta";
import type { Diff, Plan, ScheduleEvent } from "../lib/types";
import { Badge, Card, PageHead, Stat, State } from "../components/ui";
import { Gantt } from "../components/Gantt";
import { EmployeeCards, useEmployee } from "../components/EmployeePicker";

// Demo convenience only: pre-fill the form for the three showcase employees with their sample events.
type EventForm = { type?: string; start?: string; end?: string; hours_per_week?: number | string; new_deadline?: string; note?: string };
const PRESETS: Record<string, EventForm> = {
  E1001: { type: "release_crunch", start: "2026-12-14", end: "2026-12-27", hours_per_week: 1.5, note: "Two-week release crunch: 6 → 1.5 h/week" },
  E2002: { type: "client_travel", start: "2026-12-21", end: "2027-01-03", hours_per_week: 1, note: "Client on-site visit" },
  E3003: { type: "poc_deadline_shift", new_deadline: "2027-01-08", note: "Client pulled the demo forward to 8 Jan" },
};

export default function Schedule() {
  const { id, emps, select } = useEmployee();
  const { meta, eventKind } = useMeta();
  const [form, setForm] = useState<EventForm>({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [result, setResult] = useState<Diff | null>(null);
  const plans = useAsync(() => (id ? api.plans(id) : Promise.resolve([] as Plan[])), [id, result]);
  const history = useAsync(() => (id ? api.diffs(id) : Promise.resolve([] as Diff[])), [id, result]);

  useEffect(() => { setResult(null); setErr(null); setForm({ type: meta.event_types[0]?.value, ...(id ? PRESETS[id] : {}) }); }, [id, meta]);

  const all = plans.data ?? [];
  const shown = result ? all.find((p) => p.version === result.to_version) : all.find((p) => p.is_active);
  const prev = shown && all.find((p) => p.version === shown.parent_version);
  const diff = result ?? history.data?.find((d) => d.to_version === shown?.version);
  const isDeadline = !!form.type && eventKind(form.type) === "deadline";

  const submit = async () => {
    if (!id) return;
    setBusy(true); setErr(null);
    const base = { event_id: `UI-${Date.now()}`, employee_id: id, type: form.type as ScheduleEvent["type"], source: "ui", note: form.note ?? "" };
    const body: ScheduleEvent = isDeadline
      ? { ...base, new_deadline: form.new_deadline }
      : { ...base, start: form.start, end: form.end, hours_per_week: Number(form.hours_per_week) };
    try { setResult(await api.event(body)); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const set = (k: keyof EventForm) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <>
      <PageHead title="Schedule change (event-driven)" sub="Submit a work-schedule change event. The listener updates capacity, re-schedules the active plan with the same module order, re-checks prerequisites, and stores a new plan version with a timeline diff." />
      <EmployeeCards emps={emps} id={id} select={select} />
      <Card title="New schedule-change event" right={<span className="small muted">POST /api/events</span>}>
        <div className="form">
          <label className="f">Event type<select value={form.type ?? ""} onChange={set("type")}>{meta.event_types.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}</select></label>
          {isDeadline
            ? <label className="f">New deadline<input type="date" value={form.new_deadline ?? ""} onChange={set("new_deadline")} /></label>
            : <>
              <label className="f">Start<input type="date" value={form.start ?? ""} onChange={set("start")} /></label>
              <label className="f">End<input type="date" value={form.end ?? ""} onChange={set("end")} /></label>
              <label className="f">Learning h/week during window<input type="number" min={0} max={40} step={0.5} value={form.hours_per_week ?? ""} onChange={set("hours_per_week")} /></label>
            </>}
          <label className="f" style={{ gridColumn: "span 2" }}>Note<input value={form.note ?? ""} onChange={set("note")} /></label>
          <button className="btn primary" disabled={busy || !form.type} onClick={submit}>{busy ? "Recalculating…" : "Apply event & recalculate"}</button>
        </div>
        {err && <p className="err">{err}</p>}
      </Card>
      <State loading={plans.loading} error={plans.error} />
      {diff && shown && prev ? <>
        <div className={`banner ${diff.timeline_status[1] === "AT_RISK" ? "bad" : "info"}`}>
          <b>{diff.plan_id}: v{diff.from_version} → v{diff.to_version}</b> (trigger <code>{diff.trigger}</code>
          {diff.latency_ms !== undefined && <>, recalculated in <b>{diff.latency_ms} ms</b></>}).
          Final checkpoint {fmtDate(diff.final_checkpoint[0])} → <b>{fmtDate(diff.final_checkpoint[1])}</b> ({diff.plan_slip_days >= 0 ? "+" : ""}{diff.plan_slip_days} days).
          Module order unchanged & prerequisites intact: <b>{String(diff.module_order_unchanged)}</b>.
        </div>
        <div className="grid g4" style={{ marginBottom: 18 }}>
          <Stat k="Plan slip" v={`${diff.plan_slip_days >= 0 ? "+" : ""}${diff.plan_slip_days} d`} />
          <Stat k="Modules moved" v={`${diff.modules.filter((m) => m.changed).length} / ${diff.modules.length}`} />
          <Stat k="Timeline status" v={<Badge v={diff.timeline_status[1]} />} s={`was ${diff.timeline_status[0].replace("_", " ")}`} />
          <Stat k="New version status" v={<Badge v={shown.status} />} s="manager re-approval" />
        </div>
        <Card title={`Before (dashed, v${prev.version}) vs after (solid, v${shown.version})`}>
          <Gantt items={shown.items} ghost={prev.items} windows={shown.capacity.calendar} deadline={shown.deadline} />
        </Card>
        <Card title="Timeline diff">
          <table>
            <thead><tr><th>Module</th><th>Start</th><th>End</th><th>Checkpoint</th><th>Shift</th></tr></thead>
            <tbody>{diff.modules.map((r) => (
              <tr key={r.module_id} style={{ opacity: r.changed ? 1 : 0.55 }}>
                <td><b>{r.module_id}</b> {r.title}{!r.changed && <span className="muted small"> (unchanged)</span>}</td>
                <td className="small">{fmtDate(r.start[0])} → {fmtDate(r.start[1])}</td>
                <td className="small">{fmtDate(r.end[0])} → {fmtDate(r.end[1])}</td>
                <td className="small">{fmtDate(r.checkpoint[0])} → {fmtDate(r.checkpoint[1])}</td>
                <td><Badge v={r.shift_days > 0 ? "WARN" : "PASS"}>{r.shift_days >= 0 ? "+" : ""}{r.shift_days} d</Badge></td>
              </tr>
            ))}</tbody>
          </table>
        </Card>
      </> : shown && <Card title={`Current plan v${shown.version}`}><Gantt items={shown.items} windows={shown.capacity.calendar} deadline={shown.deadline} /></Card>}
      {!!history.data?.length && (
        <Card title="Event history">
          <table><thead><tr><th>Versions</th><th>Trigger</th><th>Slip</th><th>Status</th><th>Latency</th></tr></thead>
            <tbody>{history.data.map((d) => (
              <tr key={`${d.from_version}-${d.to_version}`}><td>v{d.from_version} → v{d.to_version}</td><td><code>{d.trigger}</code></td>
                <td>{d.plan_slip_days >= 0 ? "+" : ""}{d.plan_slip_days} d</td><td><Badge v={d.timeline_status[1]} /></td><td className="small">{d.latency_ms ?? "–"} ms</td></tr>
            ))}</tbody></table>
        </Card>
      )}
    </>
  );
}
