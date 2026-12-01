import { useEffect, useRef } from "react";
import { ColorType, LineSeries, createChart } from "lightweight-charts";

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
