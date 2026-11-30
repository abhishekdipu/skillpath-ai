import { useMeta } from "../lib/meta";
import { Badge } from "./ui";

export function SkillBars({ levels, req, source }: { levels: Record<string, number>; req: Record<string, number>; source: Record<string, string> }) {
  const { skill } = useMeta();
  const skills = Object.keys(req).sort((a, b) => (req[b] - (levels[b] ?? 0)) - (req[a] - (levels[a] ?? 0)));
  return (
    <div>
      {skills.map((s) => {
        const have = levels[s] ?? 0, need = req[s];
        return (
          <div className="sk" key={s}>
            <div>{skill(s)}</div>
            <div className="bar" title={`current ${have} / required ${need} (scale 0–5)`}>
              {need > have && <div className="gap" style={{ left: `${(have / 5) * 100}%`, width: `${((need - have) / 5) * 100}%` }} />}
              <div className="have" style={{ width: `${(Math.min(have, 5) / 5) * 100}%` }} />
              <div className="need" style={{ left: `${(need / 5) * 100}%` }} />
            </div>
            <div className="small">
              {have}/{need}{" "}
              {source[s] === "unsaid" ? <Badge v="unsaid">unsaid</Badge> : source[s]?.includes("raised") ? <Badge v="WARN">raised</Badge> : null}
            </div>
          </div>
        );
      })}
      <div className="legend">
        <span><i style={{ background: "var(--ok)" }} />current level (evidence-adjusted)</span>
        <span><i style={{ background: "var(--text)", width: 3 }} />required level</span>
        <span><i style={{ background: "var(--bad-soft)", border: "1px solid var(--bad)" }} />gap</span>
      </div>
    </div>
  );
}
