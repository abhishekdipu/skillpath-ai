import type { CalendarWindow, PlanItem } from "../lib/types";
import { fmtDate } from "../lib/format";

const DAY = 86_400_000;
const t = (d: string) => new Date(d + "T00:00:00").getTime();

interface Props {
  items: PlanItem[];
  ghost?: PlanItem[];               // previous version, drawn dashed underneath
  windows?: CalendarWindow[];       // reduced-capacity windows (leave, crunch, travel)
  deadline?: string | null;
}

export function Gantt({ items, ghost, windows = [], deadline }: Props) {
  const dates = [...items, ...(ghost ?? [])].flatMap((i) => [t(i.start_date), t(i.evaluation.checkpoint_date)]);
  if (deadline) dates.push(t(deadline));
  if (!dates.length) return null;
  const min = Math.min(...dates) - 2 * DAY;
  const max = Math.max(...dates) + 3 * DAY;
  const pct = (ms: number) => `${((ms - min) / (max - min)) * 100}%`;
  const width = (a: number, b: number) => `${Math.max(((b - a + DAY) / (max - min)) * 100, 0.6)}%`;
  const ghostBy = Object.fromEntries((ghost ?? []).map((g) => [g.module_id, g]));

  const ticks: number[] = [];
  const first = new Date(min);
  first.setDate(first.getDate() + ((8 - first.getDay()) % 7)); // next Monday
  for (let d = first.getTime(); d < max; d += 7 * DAY) ticks.push(d);

  const shownWindows = windows.filter((w) => w.hours_per_week !== null && t(w.end) >= min && t(w.start) <= max);

  return (
    <div>
      <div className="gantt">
        <div className="g-axis">
          <div />
          <div className="g-ticks">
            {ticks.map((d) => <span key={d} className="g-tick" style={{ left: pct(d) }}>{fmtDate(new Date(d).toISOString().slice(0, 10))}</span>)}
          </div>
        </div>
        <div className="g-layer">
          {shownWindows.map((w, i) => (
            <div key={i} className="g-win" style={{ left: pct(Math.max(t(w.start), min)), width: width(Math.max(t(w.start), min), Math.min(t(w.end), max)) }}
                 title={`${w.type} ${w.start} → ${w.end}: ${w.hours_per_week} h/week`} />
          ))}
          {deadline && <div className="g-deadline" style={{ left: pct(t(deadline)) }} title={`Deadline ${deadline}`} />}
        </div>
        {items.map((i) => {
          const g = ghostBy[i.module_id];
          return (
            <div className="g-row" key={i.module_id}>
              <div className="g-label" title={i.title}><span className="mid">{i.module_id}</span>{i.title}</div>
              <div className="g-track">
                {g && <div className="g-ghost" style={{ left: pct(t(g.start_date)), width: width(t(g.start_date), t(g.end_date)) }}
                           title={`previous: ${g.start_date} → ${g.end_date}`} />}
                <div className={`g-bar ${i.priority}`} style={{ left: pct(t(i.start_date)), width: width(t(i.start_date), t(i.end_date)) }}
                     title={`${i.title}: ${i.start_date} → ${i.end_date} (${i.hours} h)`} />
                <div className="g-cp" style={{ left: pct(t(i.evaluation.checkpoint_date) + DAY / 2) }}
                     title={`Evaluation checkpoint ${i.evaluation.checkpoint_date}`} />
              </div>
            </div>
          );
        })}
      </div>
      <div className="legend">
        <span><i style={{ background: "var(--core)" }} />core module</span>
        <span><i style={{ background: "var(--supp)" }} />supplementary</span>
        <span><i style={{ background: "var(--warn)", transform: "rotate(45deg)", width: 9, height: 9 }} />evaluation checkpoint</span>
        <span><i style={{ background: "var(--window)", border: "1px solid rgba(247,144,9,.6)" }} />reduced capacity (leave / crunch / travel)</span>
        {ghost && <span><i style={{ background: "var(--ghost)", border: "1.5px dashed var(--muted)" }} />previous version</span>}
        {deadline && <span><i style={{ background: "var(--bad)", width: 3 }} />deadline</span>}
      </div>
    </div>
  );
}
