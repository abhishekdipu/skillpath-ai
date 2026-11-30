import { createContext, useContext, type ReactNode } from "react";
import { api } from "./api";
import { useAsync } from "./hooks";
import type { Meta } from "./types";

/** Domain vocabulary from GET /api/meta - the UI never hard-codes tracks, event types, skills or roles. */
export interface MetaHelpers {
  meta: Meta;
  skill: (id: string) => string;
  trackLabel: (track: string) => string;
  eventKind: (type: string) => "capacity" | "deadline";
  isShowcase: (employeeId: string) => boolean;
}

const Ctx = createContext<MetaHelpers | null>(null);

export function MetaProvider({ children }: { children: ReactNode }) {
  const m = useAsync(api.meta);
  if (m.error) return <div className="banner bad" style={{ margin: 24 }}><b>API unreachable:</b> {m.error}. Start it with <code>make api</code>.</div>;
  if (!m.data) return <p className="muted" style={{ margin: 24 }}>Loading…</p>;
  const meta = m.data;
  const helpers: MetaHelpers = {
    meta,
    skill: (id) => meta.skills[id] ?? id,
    trackLabel: (t) => meta.tracks.find((x) => x.value === t)?.label ?? t,
    eventKind: (t) => meta.event_types.find((x) => x.value === t)?.kind ?? "capacity",
    isShowcase: (id) => meta.showcase_employee_ids.includes(id),
  };
  return <Ctx.Provider value={helpers}>{children}</Ctx.Provider>;
}

export function useMeta(): MetaHelpers {
  const v = useContext(Ctx);
  if (!v) throw new Error("useMeta outside MetaProvider");
  return v;
}
