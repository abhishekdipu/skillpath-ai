import { useState } from "react";
import { api } from "../api";
import { useAsync } from "../hooks";
import { Badge, Card, PageHead, Stat, State } from "../components/ui";
import { EmployeeCards, useEmployee } from "../components/EmployeePicker";

export default function Features() {
  const { id, emps, select } = useEmployee();
  const ins = useAsync(() => (id ? api.insights(id) : Promise.resolve(null)), [id]);
  const reg = useAsync(() => fetch("/api/registry").then((r) => r.json()));
  const [q, setQ] = useState("airflow production runbook");
  const [hits, setHits] = useState<{ doc_id: string; score: number; metadata: Record<string, string> }[]>([]);
  const d = ins.data;
  const meta: Record<string, any> = Object.fromEntries((reg.data?.features ?? []).map((f: any) => [f.name, f]));

  return (
    <>
      <PageHead title="Feature store" sub="One shared compute_features() writes the offline store (DuckDB) and the online store (SQLite); a skew check compares them every run. Point-in-time filtering and forbidden-input checks prevent leakage; protected attributes only affect scheduling." />
      <EmployeeCards emps={emps} id={id} select={select} />
      <State loading={ins.loading} error={ins.error} />
      {d && <>
        <div className="grid g4" style={{ marginBottom: 18 }}>
          <Stat k="Offline vs online skew" v={<Badge v={d.skew_mismatches.length ? "FAILED" : "PASS"}>{d.skew_mismatches.length ? `${d.skew_mismatches.length} mismatches` : "0 mismatches"}</Badge>} />
          <Stat k="Leakage guard" v={d.guard_report.blocked_fields.length} s={`blocked: ${d.guard_report.blocked_fields.join(", ") || "none"}`} />
          <Stat k="Future evidence dropped" v={d.guard_report.dropped_future_evidence + d.guard_report.dropped_future_appraisals} s={`as of ${d.guard_report.as_of}`} />
          <Stat k="Registry version" v={<code style={{ fontSize: 16 }}>{d.feature_version}</code>} />
        </div>
        <Card title="Feature values & metadata">
          <table>
            <thead><tr><th>Feature</th><th>Group</th><th>Value</th><th>Formula</th><th>Safeguards</th></tr></thead>
            <tbody>{Object.entries(d.features).filter(([k]) => meta[k]).map(([k, v]) => (
              <tr key={k}><td><code>{k}</code></td><td><Badge v={meta[k].group === "capacity" ? "WARN" : "b"}>{meta[k].group}</Badge></td>
                <td className="small"><code>{typeof v === "object" ? JSON.stringify(v) : String(v)}</code></td>
                <td className="small muted">{meta[k].formula}</td>
                <td className="small">{(meta[k].safeguards ?? []).join("; ") || "–"}</td></tr>
            ))}</tbody>
          </table>
        </Card>
      </>}
      <Card title="Vector / document store search">
        <div className="row"><input style={{ flex: 1 }} value={q} onChange={(e) => setQ(e.target.value)} />
          <button className="btn" onClick={async () => setHits(await api.search(q))}>Search</button></div>
        <table style={{ marginTop: 10 }}><tbody>{hits.map((h) => (
          <tr key={h.doc_id}><td><code>{h.doc_id}</code></td><td><Badge v="b">{h.metadata.kind}</Badge></td><td className="small muted">score {h.score}</td></tr>
        ))}</tbody></table>
      </Card>
    </>
  );
}
