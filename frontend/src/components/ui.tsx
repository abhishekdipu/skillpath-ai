import type { ReactNode } from "react";

const tone: Record<string, string> = {
  PASS: "b-ok", SUCCESS: "b-ok", ON_TRACK: "b-ok", APPROVED: "b-ok", FIXED: "b-info",
  QUARANTINED: "b-bad", CRITICAL: "b-bad", FAILED: "b-bad", AT_RISK: "b-bad", REJECTED: "b-bad",
  WARN: "b-warn", PENDING_APPROVAL: "b-warn", core: "b-brand", supplementary: "b-muted",
  onboarding: "b-info", promotion: "b-brand", poc_shift: "b-warn", unsaid: "b-warn", formal: "b-muted",
};

export function Badge({ v, children }: { v: string; children?: ReactNode }) {
  return <span className={`badge ${tone[v] ?? "b-muted"}`}><span className="dot" />{children ?? v.replace(/_/g, " ")}</span>;
}

export function Card({ title, right, children }: { title?: ReactNode; right?: ReactNode; children: ReactNode }) {
  return (
    <section className="card">
      {(title || right) && <h2>{title}<span className="spacer" />{right}</h2>}
      {children}
    </section>
  );
}

export function Stat({ k, v, s }: { k: string; v: ReactNode; s?: ReactNode }) {
  return <div className="stat"><div className="k">{k}</div><div className="v">{v}</div>{s && <div className="s">{s}</div>}</div>;
}

export function PageHead({ title, sub, right }: { title: string; sub: string; right?: ReactNode }) {
  return <div className="page-head"><div><h1>{title}</h1><p>{sub}</p></div>{right}</div>;
}

export function State({ loading, error, empty }: { loading?: boolean; error?: string | null; empty?: string }) {
  if (loading) return <p className="muted">Loading…</p>;
  if (error?.startsWith("Access denied"))
    return <div className="banner info">🔒 <b>{error}</b>. Switch the <i>Viewing as</i> role in the sidebar to see this page.</div>;
  if (error) return <div className="banner bad"><span className="err">Error:</span> {error}. Is the API running (<code>make api</code>) and has the pipeline been run?</div>;
  if (empty) return <p className="muted">{empty}</p>;
  return null;
}

export function Json({ value }: { value: unknown }) {
  return <pre className="json">{JSON.stringify(value, null, 2)}</pre>;
}
