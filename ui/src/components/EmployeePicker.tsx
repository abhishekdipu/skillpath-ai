import { useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import { TRACK_LABEL, fmtDate, useAsync } from "../hooks";
import type { Employee } from "../types";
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
  if (emps.loading || emps.error) return <State loading={emps.loading} error={emps.error} />;
  if (!emps.data?.length) return <State empty="No employees yet - run the pipeline first." />;
  return (
    <div className="emp-cards">
      {emps.data.map((e) => (
        <button key={e.employee_id} className={`emp ${e.employee_id === id ? "sel" : ""}`} onClick={() => select(e.employee_id)}>
          <div className="row"><span className="t">{e.employee_id}</span><span className="spacer" /><Badge v={e.track}>{TRACK_LABEL[e.track]}</Badge></div>
          <div className="m">Target {e.target} · key <code>{e.employee_key}</code></div>
          <div className="m row" style={{ marginTop: 8 }}>
            v{e.active_version} {e.timeline_status && <Badge v={e.timeline_status} />}
            <span className="spacer" /> ends {fmtDate(e.final_checkpoint)}
          </div>
        </button>
      ))}
    </div>
  );
}
