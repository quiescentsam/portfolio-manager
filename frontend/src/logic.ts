export interface Point {
  date: string;
  total: number;
}

export interface PortfolioSeries {
  start: string;
  snapshots: Point[];
}

/** Combined value per date. Each portfolio counts from its start date, carrying its latest value forward. */
export function combineSnapshots(series: PortfolioSeries[]): Point[] {
  const dates = [...new Set(series.flatMap((s) => s.snapshots.map((p) => p.date)))].sort();
  const out: Point[] = [];
  for (const d of dates) {
    let total = 0;
    for (const s of series) {
      if (s.start > d) continue;
      const latest = s.snapshots.filter((p) => p.date <= d).sort((a, b) => (a.date < b.date ? -1 : 1)).pop();
      if (latest) total += latest.total;
    }
    out.push({ date: d, total });
  }
  return out;
}

export type Range = "1D" | "1W" | "1M" | "3M" | "YTD" | "1Y" | "5Y" | "All";

const RANGE_DAYS: Record<Range, number | null> = {
  "1D": 1,
  "1W": 7,
  "1M": 31,
  "3M": 92,
  YTD: null,
  "1Y": 366,
  "5Y": 1827,
  All: null,
};

/** Keep points inside the chosen range, measured back from `today` (YYYY-MM-DD). */
export function filterRange(points: Point[], range: Range, today: string): Point[] {
  if (range === "All") return points;
  let cutoff: string;
  if (range === "YTD") {
    cutoff = `${today.slice(0, 4)}-01-01`;
  } else {
    const d = new Date(`${today}T00:00:00Z`);
    d.setUTCDate(d.getUTCDate() - (RANGE_DAYS[range] as number));
    cutoff = d.toISOString().slice(0, 10);
  }
  return points.filter((p) => p.date >= cutoff && p.date <= today);
}
