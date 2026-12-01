import { describe, it, expect } from "vitest";
import { allocationByCountry, allocationByCurrency, currencyOf, groupHoldings, recentActivity, sortHoldings } from "./logic";

const rows = [
  { symbol: "RY.TO", quantity: 280, avg_cost: 162, price: 187, value: 52360, unrealized_pnl: 6860, realized_pnl: 0 },
  { symbol: "AAPL", quantity: 120, avg_cost: 198, price: 285, value: 34200, unrealized_pnl: 10440, realized_pnl: 50 },
  { symbol: "VFV.TO", quantity: 340, avg_cost: 107, price: 122, value: 41480, unrealized_pnl: 5100, realized_pnl: 0 },
];

describe("currency and country come from the listing suffix (no metadata yet)", () => {
  it("TSX listings are CAD and Canadian; everything else is USD", () => {
    expect(currencyOf("RY.TO")).toBe("CAD");
    expect(currencyOf("AAPL")).toBe("USD");
  });
});

describe("sortHoldings", () => {
  it("sorts by value descending and by symbol ascending", () => {
    expect(sortHoldings(rows, "value", -1).map((r) => r.symbol)).toEqual(["RY.TO", "VFV.TO", "AAPL"]);
    expect(sortHoldings(rows, "symbol", 1).map((r) => r.symbol)).toEqual(["AAPL", "RY.TO", "VFV.TO"]);
  });
  it("does not change the input order", () => {
    sortHoldings(rows, "price", 1);
    expect(rows[0].symbol).toBe("RY.TO");
  });
});

describe("groupHoldings", () => {
  it("groups by currency with a label per group", () => {
    const groups = groupHoldings(rows, "currency");
    expect(groups.map((g) => g.label)).toEqual(["CAD", "USD"]);
    expect(groups[0].rows.map((r) => r.symbol)).toEqual(["RY.TO", "VFV.TO"]);
  });
  it("'none' returns one group with every row", () => {
    expect(groupHoldings(rows, "none")).toHaveLength(1);
  });
});

describe("allocation stays in native currency: CAD and USD are never added together", () => {
  it("allocationByCurrency returns separate native totals", () => {
    const out = allocationByCurrency(rows);
    expect(out).toEqual([
      { label: "CAD", value: 52360 + 41480 },
      { label: "USD", value: 34200 },
    ]);
  });
  it("allocationByCountry uses the same native totals", () => {
    expect(allocationByCountry(rows).map((g) => g.label)).toEqual(["Canada", "United States"]);
  });
});

describe("recentActivity", () => {
  it("merges trades from all portfolios, newest first, with the portfolio name", () => {
    const out = recentActivity(
      [
        { portfolio: "Income", trades: [{ date: "2026-11-15", side: "BUY", symbol: "RY.TO", quantity: 10, price: 180 }] },
        { portfolio: "Growth", trades: [{ date: "2026-11-28", side: "SELL", symbol: "AAPL", quantity: 5, price: 281 }] },
      ],
      10,
    );
    expect(out.map((a) => a.portfolio)).toEqual(["Growth", "Income"]);
    expect(out[0].side).toBe("SELL");
  });
  it("respects the limit", () => {
    const trades = Array.from({ length: 5 }, (_, i) => ({ date: `2026-11-0${i + 1}`, side: "BUY" as const, symbol: "AAPL", quantity: 1, price: 1 }));
    expect(recentActivity([{ portfolio: "A", trades }], 3)).toHaveLength(3);
  });
});
