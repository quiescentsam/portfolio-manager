import { useEffect, useRef } from "react";
import { CandlestickSeries, ColorType, LineSeries, createChart } from "lightweight-charts";

export interface ChartPoint {
  date: string;
  value: number;
}

/** Line chart on TradingView Lightweight Charts (approved charting library). */
export function LineChart({ points, label }: { points: ChartPoint[]; label: string }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || points.length === 0) return;
    const css = getComputedStyle(document.documentElement);
    const muted = css.getPropertyValue("--muted").trim() || "#556170";
    const accent = css.getPropertyValue("--accent").trim() || "#7c3aed";
    const chart = createChart(el, {
      height: 260,
      layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: muted },
      grid: { vertLines: { visible: false }, horzLines: { color: "rgba(128,128,128,0.15)" } },
      timeScale: { borderVisible: false },
    });
    const series = chart.addSeries(LineSeries, { color: accent, lineWidth: 2 });
    series.setData(points.map((p) => ({ time: p.date, value: p.value })));
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [points]);

  if (points.length === 0) return <div className="chart-empty">No data to chart yet.</div>;
  return <div ref={ref} className="chart-box" role="img" aria-label={label} />;
}

export interface Candle {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
}

/** Candlestick chart. Only used when the price source provides open, high, low and close. */
export function CandleChart({ candles, label }: { candles: Candle[]; label: string }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || candles.length === 0) return;
    const css = getComputedStyle(document.documentElement);
    const muted = css.getPropertyValue("--muted").trim() || "#556170";
    const chart = createChart(el, {
      height: 260,
      layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: muted },
      grid: { vertLines: { visible: false }, horzLines: { color: "rgba(128,128,128,0.15)" } },
      timeScale: { borderVisible: false },
    });
    const series = chart.addSeries(CandlestickSeries, {
      upColor: css.getPropertyValue("--pos").trim() || "#0a6b3a",
      downColor: css.getPropertyValue("--neg").trim() || "#a3210f",
      borderVisible: false,
    });
    series.setData(candles.map((c) => ({ time: c.date, open: c.open, high: c.high, low: c.low, close: c.close })));
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [candles]);

  if (candles.length === 0) return <div className="chart-empty">No candle data in the price file.</div>;
  return <div ref={ref} className="chart-box" role="img" aria-label={label} />;
}
