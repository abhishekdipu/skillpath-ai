import { NavLink, Navigate, Route, Routes } from "react-router-dom";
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

export default function App() {
  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">S</span>SkillPath AI</div>
        <nav className="nav">
          {NAV.map(([to, label], i) => (
            <NavLink key={to} to={to}><span className="num">{i + 1}</span>{label}</NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          AI recommends · humans approve.<br />
          All employee data is synthetic and pseudonymised.
        </div>
      </aside>
      <main>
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
