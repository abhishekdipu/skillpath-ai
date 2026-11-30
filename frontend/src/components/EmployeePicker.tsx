import { useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { fmtDate } from "../lib/format";
import { useMeta } from "../lib/meta";
import type { Employee } from "../lib/types";
import { Badge, State } from "./ui";

/** Employee cards; selection is kept in ?emp= so it survives page switches. */
export function useEmployee() {
  const [params, setParams] = useSearchParams();
  const emps = useAsync(api.employees);
  const id = params.get("emp") ?? emps.data?.[0]?.employee_id ?? null;
  useEffect(() => {
    if (!params.get("emp") && emps.data?.[0]) setParams({ emp: emps.data[0].employee_id }, { replace: true });
  }, [emps.data, params, setParams]);
  return { id, emps, select: (e: string) => setParams({ emp: e }) };
}

export function EmployeeCards({ emps, id, select }: { emps: { data: Employee[] | null; loading: boolean; error: string | null }; id: string | null; select: (id: string) => void }) {
  const { trackLabel, isShowcase } = useMeta();
  if (emps.loading || emps.error) return <State loading={emps.loading} error={emps.error} />;
  if (!emps.data?.length) return <State empty="No employees yet - run the pipeline first." />;
  const cards = emps.data.filter((e) => isShowcase(e.employee_id));
  const others = emps.data.filter((e) => !isShowcase(e.employee_id));
  const otherSelected = others.find((e) => e.employee_id === id);
  return (
    <div className="emp-cards">
      {cards.map((e) => (
        <button key={e.employee_id} className={`emp ${e.employee_id === id ? "sel" : ""}`} onClick={() => select(e.employee_id)}>
          <div className="row"><span className="t">{e.employee_id}</span><span className="spacer" /><Badge v={e.track}>{trackLabel(e.track)}</Badge></div>
          <div className="m">Target {e.target} · key <code>{e.employee_key}</code></div>
          <div className="m row" style={{ marginTop: 8 }}>
            v{e.active_version} {e.timeline_status && <Badge v={e.timeline_status} />}
            <span className="spacer" /> ends {fmtDate(e.final_checkpoint)}
          </div>
        </button>
      ))}
      {others.length > 0 && (
        <div className={`emp ${otherSelected ? "sel" : ""}`} style={{ cursor: "default" }}>
          <div className="row"><span className="t">Population</span><span className="spacer" /><span className="small muted">{others.length} more</span></div>
          <select style={{ width: "100%", marginTop: 8 }} value={otherSelected?.employee_id ?? ""} onChange={(ev) => ev.target.value && select(ev.target.value)}>
            <option value="">Select an employee…</option>
            {others.map((e) => <option key={e.employee_id} value={e.employee_id}>{e.employee_id} · {trackLabel(e.track)} · {e.timeline_status?.replace("_", " ")}</option>)}
          </select>
          {otherSelected && <div className="m row" style={{ marginTop: 8 }}><Badge v={otherSelected.track}>{trackLabel(otherSelected.track)}</Badge><span className="spacer" />v{otherSelected.active_version} · ends {fmtDate(otherSelected.final_checkpoint)}</div>}
        </div>
      )}
    </div>
  );
}
