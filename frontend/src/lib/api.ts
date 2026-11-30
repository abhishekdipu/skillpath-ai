import type { ApprovalRequest, ApprovalResult, Diff, Employee, EvaluationRequest, EvaluationResult, Insights, Manifest,
  Meta, Plan, Quality, ScheduleEvent, SearchHit, SkillLift } from "./types";
import { getSession } from "./session";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const { role, user } = getSession();
  const res = await fetch(`/api${path}`, {
    headers: { "content-type": "application/json", "X-Role": role, "X-User": user }, ...init });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = Array.isArray(body.detail) ? body.detail.map((d: { msg: string }) => d.msg).join("; ") : body.detail;
    const msg = detail ? String(detail) : `${res.status} ${res.statusText}`;
    throw new Error(res.status === 401 || res.status === 403 ? `Access denied: ${msg}` : msg);
  }
  return res.json() as Promise<T>;
}

const post = <T>(path: string, body?: unknown) =>
  req<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  health: () => req<{ ok: boolean; pipeline_ran: boolean }>("/health"),
  meta: () => req<Meta>("/meta"),
  registry: () => req<{ features: { name: string; group: string; formula: string; safeguards?: string[] }[] }>("/registry"),
  search: (q: string) => req<SearchHit[]>(`/search?q=${encodeURIComponent(q)}`),
  roles: () => req<string[]>("/roles"),
  run: (fresh: boolean, with_events: boolean) => post<Manifest>("/runs", { fresh, with_events }),
  latestRun: () => req<Manifest | null>("/runs/latest"),
  quality: () => req<Quality>("/quality"),
  employees: () => req<Employee[]>("/employees"),
  plans: (id: string) => req<Plan[]>(`/employees/${id}/plans`),
  onDemand: (id: string) => post<Plan>(`/employees/${id}/plan`),
  insights: (id: string) => req<Insights>(`/employees/${id}/insights`),
  view: (id: string, role: string) => req<Record<string, unknown>>(`/employees/${id}/view?role=${role}`),
  approve: (id: string, body: ApprovalRequest) => post<ApprovalResult>(`/employees/${id}/approvals`, body),
  evaluations: (id: string) => req<SkillLift>(`/employees/${id}/evaluations`),
  recordEvaluation: (id: string, body: EvaluationRequest) => post<EvaluationResult>(`/employees/${id}/evaluations`, body),
  diffs: (id?: string) => req<Diff[]>(`/diffs${id ? `?employee_id=${id}` : ""}`),
  event: (body: ScheduleEvent) => post<Diff>("/events", body),
};
