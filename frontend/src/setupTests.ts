import "@testing-library/jest-dom/vitest";
import { vi } from "vitest";

// Charts need a real canvas, which jsdom does not provide. Tests check the app around the chart, not the drawing.
vi.mock("lightweight-charts", () => {
  const series = { setData: () => undefined };
  const chart = {
    addSeries: () => series,
    timeScale: () => ({ fitContent: () => undefined }),
    remove: () => undefined,
  };
  return { createChart: () => chart, LineSeries: {}, CandlestickSeries: {}, ColorType: { Solid: "solid" } };
});
