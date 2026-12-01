import { useEffect, useState } from "react";
import { api } from "./api";
import { LineChart } from "./Charts";
import { combineSnapshots, filterRange, type Range } from "./logic";
import type { PortfolioSummary } from "./types";

const RANGES: Range[] = ["1W", "1M", "3M", "YTD", "1Y", "All"];

/** Combined value of all portfolios over time, from their stored daily snapshots. */
export function HomeChart({ portfolios }: { portfolios: PortfolioSummary[] }) {
  const [points, setPoints] = useState<{ date: string; total: number }[]>([]);
  const [range, setRange] = useState<Range>("1M");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all(portfolios.map((p) => api.getPortfolio(p.id).then((d) => ({ start: p.start_date, snapshots: d.snapshots.map((s) => ({ date: s.date, total: s.total_value })) }))))
      .then((series) => {
        if (active) setPoints(combineSnapshots(series));
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load history");
      });
    return () => {
      active = false;
    };
  }, [portfolios]);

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
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <LineChart points={shown} label="Combined value of all portfolios" />
      <div className="subtle" style={{ marginTop: 6 }}>From stored daily snapshots. A portfolio counts from its start date.</div>
    </div>
  );
}
