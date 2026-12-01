import { useState } from "react";
import { LineChart } from "./Charts";
import { filterRange, type Point, type Range } from "./logic";

const RANGES: Range[] = ["1W", "1M", "3M", "YTD", "1Y", "All"];

/** Combined value chart. Takes points already combined from the portfolios' snapshots. */
export function HomeChart({ points }: { points: Point[] }) {
  const [range, setRange] = useState<Range>("1M");
  const today = points.length ? points[points.length - 1].date : new Date().toISOString().slice(0, 10);
  const shown = filterRange(points, range, today).map((p) => ({ date: p.date, value: p.total }));

  return (
    <div className="card section">
      <div className="page-head" style={{ marginBottom: 8 }}>
        <h2 style={{ margin: 0 }}>Combined value</h2>
        <div className="toolbar range-buttons" role="group" aria-label="Chart range">
          {RANGES.map((r) => (
            <button key={r} className={r === range ? "btn on" : "btn btn-secondary"} aria-pressed={r === range} onClick={() => setRange(r)}>
              {r}
            </button>
          ))}
        </div>
      </div>
      <LineChart points={shown} label="Combined value of all portfolios" />
      <div className="subtle" style={{ marginTop: 6 }}>From stored daily snapshots. A portfolio counts from its start date.</div>
    </div>
  );
}
