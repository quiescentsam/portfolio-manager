import { useState } from "react";
import { LineChart } from "./Charts";
import { filterRange, type Point, type Range } from "./logic";

const RANGES: Range[] = ["1W", "1M", "3M", "YTD", "1Y", "All"];

/** Value-over-time chart with range buttons. Used for all portfolios combined (Home) and for one portfolio. */
export function HomeChart({
  points,
  title = "Combined value",
  label = "Combined value of all portfolios",
}: {
  points: Point[];
  title?: string;
  label?: string;
}) {
  const [range, setRange] = useState<Range>("1M");
  const today = points.length ? points[points.length - 1].date : new Date().toISOString().slice(0, 10);
  const shown = filterRange(points, range, today).map((p) => ({ date: p.date, value: p.total }));

  return (
    <div className="card section">
      <div className="page-head" style={{ marginBottom: 8 }}>
        <h2 className="flush">{title}</h2>
        <div className="toolbar range-buttons" role="group" aria-label="Chart range">
          {RANGES.map((r) => (
            <button key={r} className={r === range ? "btn btn-secondary on" : "btn btn-secondary"} aria-pressed={r === range} onClick={() => setRange(r)}>
              {r}
            </button>
          ))}
        </div>
      </div>
      <LineChart points={shown} label={label} />
      <div className="subtle gap-top-sm">From stored daily snapshots. A portfolio counts from its start date.</div>
    </div>
  );
}
