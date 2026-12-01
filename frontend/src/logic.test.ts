import { describe, it, expect } from "vitest";
import { previewTrade } from "./tradePreview";
import { combineSnapshots, filterRange } from "./logic";
import { moneyCcy, percent, setHidden } from "./format";

describe("previewTrade", () => {
  const base = { heldQty: 0, avgCost: 0, cash: 10000, fee: 0, price: 100 };

  it("buy: quantity, cash and average cost after the trade, fee included", () => {
    const r = previewTrade({ ...base, side: "BUY", quantity: 10, price: 100, fee: 5 });
    expect(r.errors).toEqual([]);
    expect(r.after.quantity).toBe(10);
    expect(r.after.cash).toBeCloseTo(10000 - 1000 - 5, 6);
    expect(r.after.avgCost).toBeCloseTo(100.5, 6);
    expect(r.after.realized).toBeNull();
  });

  it("buy refuses when cash is short", () => {
    const r = previewTrade({ ...base, cash: 500, side: "BUY", quantity: 10, price: 100 });
    expect(r.errors[0]).toMatch(/Insufficient cash/);
  });

  it("sell refuses more than is held", () => {
    const r = previewTrade({ ...base, heldQty: 5, avgCost: 10, side: "SELL", quantity: 6, price: 12 });
    expect(r.errors[0]).toMatch(/cannot sell 6/);
  });

  it("sell: remaining quantity and realized gain after fee", () => {
    const r = previewTrade({ ...base, heldQty: 10, avgCost: 10, side: "SELL", quantity: 4, price: 12, fee: 2 });
    expect(r.errors).toEqual([]);
    expect(r.after.quantity).toBe(6);
    expect(r.after.realized).toBeCloseTo((12 - 10) * 4 - 2, 6);
    expect(r.after.cash).toBeCloseTo(10000 + 48 - 2, 6);
  });

  it("zero quantity or price is an error", () => {
    expect(previewTrade({ ...base, side: "BUY", quantity: 0, price: 10 }).errors.length).toBeGreaterThan(0);
  });
});

describe("combineSnapshots", () => {
  it("sums each portfolio's latest value on or before each date, from its start", () => {
    const series = combineSnapshots([
      {
        start: "2026-01-02",
        snapshots: [
          { date: "2026-01-02", total: 100 },
          { date: "2026-01-05", total: 110 },
        ],
      },
      { start: "2026-01-03", snapshots: [{ date: "2026-01-03", total: 50 }] },
    ]);
    expect(series).toEqual([
      { date: "2026-01-02", total: 100 },
      { date: "2026-01-03", total: 150 },
      { date: "2026-01-05", total: 160 },
    ]);
  });

  it("is empty when no portfolio has snapshots", () => {
    expect(combineSnapshots([])).toEqual([]);
  });
});

describe("filterRange", () => {
  const points = [
    { date: "2025-06-01", total: 1 },
    { date: "2026-11-01", total: 2 },
    { date: "2026-11-30", total: 3 },
  ];
  it("1M keeps the last month", () => {
    expect(filterRange(points, "1M", "2026-11-30").map((p) => p.total)).toEqual([2, 3]);
  });
  it("All keeps everything", () => {
    expect(filterRange(points, "All", "2026-11-30")).toHaveLength(3);
  });
});

describe("hide amounts", () => {
  it("masks money and percent while hidden", () => {
    setHidden(true);
    expect(moneyCcy(1234.5, "CAD")).toBe("•••");
    expect(percent(3)).toBe("•••");
    setHidden(false);
    expect(moneyCcy(1234.5, "CAD")).toContain("1,234.50");
  });
});
