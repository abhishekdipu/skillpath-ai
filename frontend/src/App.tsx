import { useState } from "react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useMeta } from "./lib/meta";
import { getSession, setSession, type Session } from "./lib/session";
import Pipeline from "./pages/Pipeline";
import Quality from "./pages/Quality";
import Plans from "./pages/Plans";
import Schedule from "./pages/Schedule";
import Roles from "./pages/Roles";
import Features from "./pages/Features";

const NAV = [
  ["/pipeline", "Pipeline run"],
  ["/quality", "Quality gates"],
  ["/plans", "Plans & evaluation"],
  ["/schedule", "Schedule change"],
  ["/roles", "Role-based view"],
  ["/features", "Feature store"],
];

function RolePicker({ session, onChange }: { session: Session; onChange: (s: Session) => void }) {
  const { meta } = useMeta();
  return (
    <div className="role-picker">
      <label className="f">Viewing as
        <select value={session.role} onChange={(e) => onChange({ ...session, role: e.target.value })}>
          {meta.roles.map((r) => <option key={r} value={r}>{r.replace(/_/g, " ")}</option>)}
        </select>
      </label>
      {session.role === "employee" && (
        <label className="f">Employee id
          <input value={session.user} onChange={(e) => onChange({ ...session, user: e.target.value.trim() })} />
        </label>
      )}
      <div className="small muted">Demo-grade role header, not authentication.</div>
    </div>
  );
}

export default function App() {
  const [session, setLocal] = useState<Session>(getSession());
  const change = (s: Session) => { setSession(s); setLocal(s); };
  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">S</span>SkillPath AI</div>
        <nav className="nav">
          {NAV.map(([to, label], i) => (
            <NavLink key={to} to={to}><span className="num">{i + 1}</span>{label}</NavLink>
          ))}
        </nav>
        <RolePicker session={session} onChange={change} />
        <div className="sidebar-foot">
          AI recommends · humans approve.<br />
          All employee data is synthetic and pseudonymised.
        </div>
      </aside>
      <main key={`${session.role}:${session.user}`}>
        <Routes>
          <Route path="/" element={<Navigate to="/pipeline" replace />} />
          <Route path="/pipeline" element={<Pipeline />} />
          <Route path="/quality" element={<Quality />} />
          <Route path="/plans" element={<Plans />} />
          <Route path="/schedule" element={<Schedule />} />
          <Route path="/roles" element={<Roles />} />
          <Route path="/features" element={<Features />} />
          <Route path="*" element={<Navigate to="/pipeline" replace />} />
        </Routes>
      </main>
    </div>
  );
}
