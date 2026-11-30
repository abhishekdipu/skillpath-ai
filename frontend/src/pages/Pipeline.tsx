import { useState } from "react";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import type { Manifest } from "../lib/types";
import { Badge, Card, Json, PageHead, Stat, State } from "../components/ui";

const LABEL: Record<string, string> = {
  ingestion: "Ingestion", quality_gates: "Quality gates", storage: "Storage", feature_store: "Feature store",
  plan_engine: "Plans & evaluation", fairness_audit: "Fairness audit", schedule_events: "Schedule events",
};

export default function Pipeline() {
  const latest = useAsync(api.latestRun);
  const [running, setRunning] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const m: Manifest | null = latest.data;

  const run = async (fresh: boolean) => {
    if (fresh && !window.confirm("Reset & rebuild deletes all runtime state - plan history, approvals and processed events - and rebuilds from the source data, then replays the sample events. Continue?")) return;
    setRunning(fresh ? "reset" : "run"); setErr(null);
    try { latest.setData(await api.run(fresh, fresh)); } catch (e) { setErr((e as Error).message); } finally { setRunning(null); }
  };

  const res = (name: string) => m?.stages.find((s) => s.stage === name)?.result as Record<string, any> | undefined;
  const ing = res("ingestion"), gate = res("quality_gates"), plans = res("plan_engine") as unknown as any[] | undefined;

  return (
    <>
      <PageHead title="Pipeline run" sub="Batch mode: Ingestion → Quality gates → Storage (OLAP · Vector · OLTP) → Feature store → Planning → Fairness audit. Re-runs are non-destructive: unchanged plans get no new version, and approvals and processed events are kept."
        right={<div className="row">
          <button className="btn primary" disabled={!!running} onClick={() => run(false)} title="Re-ingest sources and recompute; keeps plan history, approvals and processed events">{running === "run" ? "Running…" : "Run pipeline"}</button>
          <button className="btn danger" disabled={!!running} onClick={() => run(true)} title="Delete all runtime state and rebuild from sources">{running === "reset" ? "Rebuilding…" : "Reset & rebuild"}</button>
        </div>} />
      {err && <div className="banner bad"><span className="err">Run failed:</span> {err}</div>}
      <State loading={latest.loading} error={latest.error} empty={!latest.loading && !m ? "No runs yet - click Run." : undefined} />
      {m && <>
        <div className="grid g4" style={{ marginBottom: 18 }}>
          <Stat k="Run status" v={<Badge v={m.status} />} s={<code>{m.run_id}</code>} />
          <Stat k="Records ingested" v={ing?.ingested ?? "–"} s={ing && `${ing.failed} failed`} />
          <Stat k="Quality gates" v={gate ? `${gate.passed.length} / ${gate.passed.length + gate.quarantined.length}` : "–"} s={gate && `${gate.quarantined.length} quarantined`} />
          <Stat k="Plans generated" v={plans?.length ?? "–"} s={`git ${m.git_commit ?? "n/a"}`} />
        </div>
        <Card title="Stages">
          <div className="stage-line">
            {m.stages.map((s) => (
              <div key={s.stage} className={`stage ${s.status}`}>{LABEL[s.stage] ?? s.stage}<span className="d">{s.status} · {s.duration_ms} ms</span></div>
            ))}
          </div>
          {m.stages.filter((s) => s.error).map((s) => <p key={s.stage} className="err">{s.stage}: {s.error}</p>)}
        </Card>
        <div className="grid g2">
          <Card title="Versions (reproducibility)">
            <div className="kv">
              {Object.entries(m.versions).map(([k, v]) => [<div key={k}>{k}</div>, <div key={k + "v"}><code>{v}</code></div>])}
              <div>git commit</div><div><code>{m.git_commit ?? "n/a"}</code></div>
              <div>input files hashed</div><div>{Object.keys(m.inputs_sha256).length}</div>
            </div>
          </Card>
          <Card title="Drift monitoring" right={m.drift && <Badge v={m.drift.triggers.length ? "WARN" : "PASS"}>{m.drift.triggers.length} triggers</Badge>}>
            {m.drift && <>
              <div className="kv">
                {Object.entries(m.drift.snapshot).map(([k, v]) => [<div key={k}>{k}</div>, <div key={k + "v"}>{typeof v === "object" ? JSON.stringify(v) : String(v)}</div>])}
              </div>
              {m.drift.triggers.map((t, i) => <div key={i} className="banner info small" style={{ marginTop: 10 }}><b>{t.type}</b>: {t.action}</div>)}
            </>}
          </Card>
        </div>
        <Card title="Run manifest"><details><summary>Show raw manifest JSON</summary><Json value={m} /></details></Card>
      </>}
    </>
  );
}
