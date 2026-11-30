import type { Diff, Employee, Insights, Manifest, Plan, Quality } from "./types";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, { headers: { "content-type": "application/json" }, ...init });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ? String(body.detail) : `${res.status} ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => req<{ ok: boolean; pipeline_ran: boolean }>("/health"),
  run: (with_events: boolean) => req<Manifest>("/runs", { method: "POST", body: JSON.stringify({ with_events, fresh: true }) }),
  latestRun: () => req<Manifest | Record<string, never>>("/runs/latest"),
  quality: () => req<Quality>("/quality"),
  employees: () => req<Employee[]>("/employees"),
  plans: (id: string) => req<Plan[]>(`/employees/${id}/plans`),
  onDemand: (id: string) => req<Plan>(`/employees/${id}/plan`, { method: "POST" }),
  insights: (id: string) => req<Insights>(`/employees/${id}/insights`),
  view: (id: string, role: string) => req<Record<string, unknown>>(`/employees/${id}/view?role=${role}`),
  roles: () => req<string[]>("/roles"),
  approve: (id: string, body: { version: number; decision: "approve" | "reject"; role: string; approver: string; comment: string }) =>
    req(`/employees/${id}/approvals`, { method: "POST", body: JSON.stringify(body) }),
  diffs: (id?: string) => req<Diff[]>(`/diffs${id ? `?employee_id=${id}` : ""}`),
  event: (body: Record<string, unknown>) => req<Diff>("/events", { method: "POST", body: JSON.stringify(body) }),
  search: (q: string) => req<{ doc_id: string; score: number; metadata: Record<string, string> }[]>(`/search?q=${encodeURIComponent(q)}`),
};
