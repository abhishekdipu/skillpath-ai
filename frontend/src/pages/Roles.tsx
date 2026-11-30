import { useState } from "react";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { Card, PageHead, State } from "../components/ui";
import { EmployeeCards, useEmployee } from "../components/EmployeePicker";

function Value({ v }: { v: unknown }) {
  if (typeof v === "string" && v.startsWith("<redacted")) return <span className="redacted">🔒 {v.slice(10, -1).replace(/_/g, " ")}</span>;
  if (Array.isArray(v)) return <span className="small">{v.length} item(s): <code>{JSON.stringify(v).slice(0, 140)}{JSON.stringify(v).length > 140 ? "…" : ""}</code></span>;
  if (v && typeof v === "object") return <code className="small">{JSON.stringify(v)}</code>;
  return <span>{String(v)}</span>;
}

function RoleView({ emp, role }: { emp: string; role: string }) {
  const v = useAsync(() => api.view(emp, role), [emp, role]);
  if (!v.data) return <State loading={v.loading} error={v.error} />;
  return <div className="kv">{Object.entries(v.data).map(([k, val]) => [<div key={k}>{k}</div>, <div key={k + "v"}><Value v={val} /></div>])}</div>;
}

export default function Roles() {
  const { id, emps, select } = useEmployee();
  const roles = useAsync(api.roles);
  const [a, setA] = useState("reporting_manager");
  const [b, setB] = useState("promotion_committee");
  return (
    <>
      <PageHead title="Role-based view (RBAC · DPDP)" sub="The same employee record as different roles see it. Purpose limitation and data minimisation: identity PII only for the DPO, interview notes only for the hiring manager, committee inputs only for the committee, calendars as busy/free only." />
      <EmployeeCards emps={emps} id={id} select={select} />
      {id && roles.data && (
        <div className="grid g2">
          {[[a, setA], [b, setB]].map(([role, setRole], n) => (
            <Card key={n} title={<select value={role as string} onChange={(e) => (setRole as (s: string) => void)(e.target.value)}>
              {roles.data!.map((r) => <option key={r}>{r}</option>)}</select>}>
              <RoleView emp={id} role={role as string} />
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
