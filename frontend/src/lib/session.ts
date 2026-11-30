// Demo-grade caller identity: the role (and, for self-scoped roles, the employee id) sent as X-Role / X-User.
// This illustrates the backend's access policy (config/rbac.yaml -> api_access); it is NOT authentication.
const KEY = "skillpath.session";

export interface Session { role: string; user: string }

const DEFAULT: Session = { role: "ld_partner", user: "E1001" };

function load(): Session {
  try {
    const raw = window.localStorage.getItem(KEY);
    return raw ? { ...DEFAULT, ...JSON.parse(raw) } : DEFAULT;
  } catch {
    return DEFAULT;
  }
}

let current: Session = load();

export const getSession = (): Session => current;

export function setSession(next: Session): void {
  current = next;
  try { window.localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* storage unavailable: keep in memory */ }
}
