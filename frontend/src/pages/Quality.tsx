import { useState } from "react";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { useMeta } from "../lib/meta";
import { Badge, Card, Json, PageHead, Stat, State } from "../components/ui";
import type { Issue } from "../lib/types";

function Issues({ issues }: { issues: Issue[] }) {
  if (!issues.length) return <p className="muted">No issues - clean record.</p>;
  return (
    <table>
      <thead><tr><th>Severity</th><th>Check</th><th>Detail</th><th>Fallback / routing</th></tr></thead>
      <tbody>{issues.map((i, n) => (
        <tr key={n}><td><Badge v={i.severity} /></td><td><code>{i.check}</code></td><td>{i.detail}</td><td className="muted">{i.fallback ?? "–"}</td></tr>
      ))}</tbody>
    </table>
  );
}

export default function Quality() {
  const q = useAsync(api.quality);
  const { trackLabel } = useMeta();
  const [sel, setSel] = useState<string | null>(null);
  if (!q.data) return <><PageHead title="Quality gates" sub="" /><State loading={q.loading} error={q.error} /></>;
  const rows = [
    ...q.data.quarantined.map((r) => ({ id: r.record_id, status: "QUARANTINED", track: String((r.record_masked as any).track ?? "–"), issues: r.issues, record: r })),
    ...q.data.passed.map((r) => ({ id: r.record_id, status: "PASS", track: r.track, issues: r.issues, record: r })),
  ];
  const current = rows.find((r) => r.id === (sel ?? rows[0]?.id));
  const count = (s: string) => rows.reduce((n, r) => n + r.issues.filter((i) => i.severity === s).length, 0);
  return (
    <>
      <PageHead title="Quality gates" sub="Every record is validated before it can reach the feature pipeline. CRITICAL → quarantine (routed to the L&D review queue); WARN → passes with a documented fallback; FIXED → auto-remediated (e.g. PII masked)." />
      <div className="grid g4" style={{ marginBottom: 18 }}>
        <Stat k="Passed" v={q.data.passed.length} s="→ Silver (clean, pseudonymised)" />
        <Stat k="Quarantined" v={q.data.quarantined.length} s="→ L&D review queue" />
        <Stat k="Critical issues" v={count("CRITICAL")} />
        <Stat k="PII auto-masked" v={count("FIXED")} s="records with masked free text" />
      </div>
      <div className="grid g2">
        <Card title="Records">
          <table>
            <thead><tr><th>Record</th><th>Track</th><th>Status</th><th>Issues</th></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.id} className={`click ${current?.id === r.id ? "sel" : ""}`} onClick={() => setSel(r.id)}>
                <td><b>{r.id}</b></td><td>{trackLabel(r.track)}</td><td><Badge v={r.status} /></td>
                <td className="small">{r.issues.length ? r.issues.map((i) => i.severity[0]).join(" ") : "–"}</td>
              </tr>
            ))}</tbody>
          </table>
        </Card>
        {current && (
          <Card title={<>{current.id} <Badge v={current.status} /></>}>
            {current.status === "QUARANTINED"
              ? <div className="banner bad small">Blocked from the feature pipeline. Routed to <b>{(current.record as any).routed_to}</b>. Raw PII is never stored, even in quarantine.</div>
              : <div className="banner ok small">Promoted to Silver as <code>{(current.record as any).employee_key}</code>. Direct identifiers moved to the restricted PII vault.</div>}
            <Issues issues={current.issues} />
            <h3>Lineage</h3>
            <div className="kv">
              <div>ingest_id</div><div><code>{(current.record as any).lineage?.ingest_id}</code></div>
              <div>source_sha256</div><div><code>{String((current.record as any).lineage?.source_sha256 ?? "").slice(0, 24)}…</code></div>
            </div>
            {current.status === "QUARANTINED" && <><h3>Stored record (masked)</h3><Json value={(current.record as any).record_masked} /></>}
          </Card>
        )}
      </div>
    </>
  );
}
