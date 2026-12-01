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
export function filterRange<T extends { date: string }>(points: T[], range: Range, today: string): T[] {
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

// ---------- Holdings table and Home panels ----------

/** Currency from the listing suffix. Real security metadata (Phase 2d) will replace this. */
export function currencyOf(symbol: string): "CAD" | "USD" {
  return symbol.endsWith(".TO") ? "CAD" : "USD";
}

export function countryOf(symbol: string): "Canada" | "United States" {
  return symbol.endsWith(".TO") ? "Canada" : "United States";
}

export interface HoldingRow {
  symbol: string;
  quantity: number;
  avg_cost: number;
  price: number;
  value: number;
  unrealized_pnl: number;
  realized_pnl: number;
}

export type SortKey = "symbol" | "quantity" | "price" | "value" | "unrealized_pnl" | "realized_pnl";

/** Returns a sorted copy. dir: 1 ascending, -1 descending. */
export function sortHoldings<T extends HoldingRow>(rows: T[], key: SortKey, dir: 1 | -1): T[] {
  return [...rows].sort((a, b) => {
    const x = a[key];
    const y = b[key];
    const cmp = typeof x === "string" && typeof y === "string" ? x.localeCompare(y) : (x as number) - (y as number);
    return cmp * dir;
  });
}

export type GroupBy = "none" | "currency" | "country";

export function groupHoldings<T extends HoldingRow>(rows: T[], by: GroupBy): { label: string; rows: T[] }[] {
  if (by === "none") return [{ label: "All holdings", rows }];
  const label = (r: T) => (by === "currency" ? currencyOf(r.symbol) : countryOf(r.symbol));
  const groups = new Map<string, T[]>();
  for (const r of rows) {
    const k = label(r);
    groups.set(k, [...(groups.get(k) ?? []), r]);
  }
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => ({ label: k, rows: v }));
}

/** Holding values summed in native currency. CAD and USD are never added together. */
export function allocationByCurrency(rows: HoldingRow[]): { label: string; value: number }[] {
  const totals = new Map<string, number>();
  for (const r of rows) totals.set(currencyOf(r.symbol), (totals.get(currencyOf(r.symbol)) ?? 0) + r.value);
  return [...totals.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([label, value]) => ({ label, value }));
}

export function allocationByCountry(rows: HoldingRow[]): { label: string; value: number }[] {
  const totals = new Map<string, number>();
  for (const r of rows) totals.set(countryOf(r.symbol), (totals.get(countryOf(r.symbol)) ?? 0) + r.value);
  return [...totals.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([label, value]) => ({ label, value }));
}

export interface TradeLike {
  date: string;
  side: "BUY" | "SELL";
  symbol: string;
  quantity: number;
  price: number;
}

export interface ActivityItem extends TradeLike {
  portfolio: string;
}

/** Newest trades across portfolios. */
export function recentActivity(sources: { portfolio: string; trades: TradeLike[] }[], limit: number): ActivityItem[] {
  return sources
    .flatMap((s) => s.trades.map((t) => ({ ...t, portfolio: s.portfolio })))
    .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0))
    .slice(0, limit);
}

export type DisplayCurrency = "CAD" | "USD" | "Native";

const money2 = (n: number, ccy: string) => `${n.toLocaleString("en-CA", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${ccy}`;

/**
 * Totals shown in one currency. A conversion needs an FX rate, which arrives in Phase 3,
 * so when a rate would be needed the result says so instead of converting.
 */
export function currencyView(
  rows: HoldingRow[],
  cashCad: number,
  view: DisplayCurrency,
  usdCad?: number, // CAD per 1 USD on the day, from the FX store; undefined when no rate is stored
): { lines: string[]; needsFx: boolean } {
  const cad = rows.filter((r) => currencyOf(r.symbol) === "CAD").reduce((s, r) => s + r.value, 0);
  const usd = rows.filter((r) => currencyOf(r.symbol) === "USD").reduce((s, r) => s + r.value, 0);
  const hasUsd = rows.some((r) => currencyOf(r.symbol) === "USD");
  const hasCad = rows.some((r) => currencyOf(r.symbol) === "CAD");

  if (view === "Native") {
    const lines: string[] = [];
    if (hasCad) lines.push(`CAD holdings: ${money2(cad, "CAD")}`);
    if (hasUsd) lines.push(`USD holdings: ${money2(usd, "USD")}`);
    lines.push(`Cash: ${money2(cashCad, "CAD")}`);
    return { lines, needsFx: false };
  }

  if (view === "CAD") {
    if (hasUsd && usdCad === undefined) return { lines: [`Showing USD holdings in CAD needs an FX rate.`], needsFx: true };
    return { lines: [`Total: ${money2(cad + cashCad + usd * (usdCad ?? 0), "CAD")}`], needsFx: false };
  }

  if ((hasCad || cashCad > 0) && usdCad === undefined) {
    return { lines: [`Showing CAD amounts in USD needs an FX rate.`], needsFx: true };
  }
  return { lines: [`Total: ${money2(usd + (cad + cashCad) / (usdCad ?? 1), "USD")}`], needsFx: false };
}

/** Portfolio kind as a tag: simulated portfolios take trades from the simulation; the others are recorded by hand. */
export function kindTag(kind: "simulation" | "real"): { text: string; className: string } {
  return kind === "simulation" ? { text: "Simulated", className: "tag" } : { text: "Recorded by you", className: "tag tag-manual" };
}
