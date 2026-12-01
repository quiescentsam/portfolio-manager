import { useEffect, useState } from "react";
import { api } from "./api";
import { CandleChart, LineChart } from "./Charts";
import { money } from "./format";
import { filterRange, type Range } from "./logic";
import type { PortfolioDetail, PortfolioSummary, SecurityPrices } from "./types";

const RANGES: Range[] = ["1D", "1W", "1M", "3M", "YTD", "1Y", "5Y", "All"];

interface Props {
  symbol: string;
  portfolios: PortfolioSummary[];
  onBack: () => void;
  onOpenPortfolio: (id: number) => void;
  onTrade: (side: "BUY" | "SELL", symbol: string) => void;
}

interface Position {
  portfolio: PortfolioSummary;
  quantity: number;
  value: number;
  avgCost: number;
}

export function SecurityPage({ symbol, portfolios, onBack, onOpenPortfolio, onTrade }: Props) {
  const [prices, setPrices] = useState<SecurityPrices | null>(null);
  const [positions, setPositions] = useState<Position[]>([]);
  const [range, setRange] = useState<Range>("1M");
  const [chartType, setChartType] = useState<"line" | "candle">("line");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.getSecurityPrices(symbol),
      Promise.all(portfolios.map((p) => api.getPortfolio(p.id).then((d) => ({ p, d })))),
    ])
      .then(([pr, details]) => {
        if (!active) return;
        setPrices(pr);
        setPositions(
          details.flatMap(({ p, d }: { p: PortfolioSummary; d: PortfolioDetail }) => {
            const h = d.holdings.find((x) => x.symbol === symbol);
            return h ? [{ portfolio: p, quantity: h.quantity, value: h.value, avgCost: h.avg_cost }] : [];
          }),
        );
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load the security");
      });
    return () => {
      active = false;
    };
  }, [symbol, portfolios]);

  const points = (prices?.points ?? []).map((p) => ({ date: p.date, total: p.close }));
  const today = points.length ? points[points.length - 1].date : new Date().toISOString().slice(0, 10);
  const shown = filterRange(points, range, today).map((p) => ({ date: p.date, value: p.total }));
  const candles = filterRange(
    (prices?.bars ?? []).map((b) => ({ ...b, date: b.date })),
    range,
    today,
  );
  const last = points.length ? points[points.length - 1].total : null;

  async function watch() {
    try {
      await api.addWatch(symbol);
      setMessage(`${symbol} added to the watchlist.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not add to the watchlist");
    }
  }

  return (
    <div>
      <button className="btn btn-secondary" onClick={onBack} style={{ marginBottom: 16 }}>
        ← Back
      </button>
      <div className="page-head">
        <div>
          <h2 style={{ fontSize: 24, margin: 0 }}>{symbol}</h2>
          <div className="subtle">
            {last !== null ? `Last close ${last.toLocaleString("en-CA", { minimumFractionDigits: 2 })} (from the price file)` : "No price data"}
          </div>
        </div>
        <div className="toolbar">
          <button className="btn" onClick={() => onTrade("BUY", symbol)}>Buy</button>
          <button className="btn btn-secondary" onClick={() => onTrade("SELL", symbol)}>Sell</button>
          <button className="btn btn-secondary" onClick={watch}>Watch</button>
          <button className="btn btn-secondary" disabled title="Alerts are planned (Phase 6)">Alert</button>
          <button className="btn btn-secondary" disabled title="Price overrides are planned (Phase 3)">Override price</button>
        </div>
      </div>

      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {message && <div className="alert alert-info" role="status">{message}</div>}
      {prices && !prices.available && <div className="alert alert-warn">{prices.message}</div>}

      <div className="card section">
        <div className="page-head" style={{ marginBottom: 8 }}>
          <h2 style={{ margin: 0 }}>Price</h2>
          <div className="toolbar range-buttons" role="group" aria-label="Chart range">
            {RANGES.map((r) => (
              <button key={r} className={r === range ? "btn on" : "btn btn-secondary"} aria-pressed={r === range} onClick={() => setRange(r)}>
                {r}
              </button>
            ))}
          </div>
        </div>
        <div className="toolbar" style={{ marginBottom: 8 }}>
          <button className={chartType === "line" ? "btn" : "btn btn-secondary"} aria-pressed={chartType === "line"} onClick={() => setChartType("line")}>Line</button>
          <button
            className={chartType === "candle" ? "btn" : "btn btn-secondary"}
            aria-pressed={chartType === "candle"}
            disabled={!prices?.candles_available}
            title={prices?.candles_available ? "Candlesticks from the price file" : "Needs open, high, low and close columns in the price file"}
            onClick={() => setChartType("candle")}
          >
            Candles
          </button>
        </div>
        {chartType === "line" || !prices?.candles_available ? (
          <LineChart points={shown} label={`Closing price for ${symbol}`} />
        ) : (
          <CandleChart candles={candles} label={`Candlesticks for ${symbol}`} />
        )}
        {!prices?.candles_available && (
          <div className="subtle" style={{ marginTop: 6 }}>Candlesticks appear when the price file has open, high, low and close columns.</div>
        )}
      </div>

      <div className="card section">
        <h2>Signals</h2>
        <div className="alert alert-info">Decision service not configured. No signals are shown.</div>
        <div className="subtle" style={{ marginTop: 6 }}>Dividend history is not available yet; it comes with the data providers (Phase 2e) and Phase 3.</div>
      </div>

      <div className="card section">
        <h2>My position</h2>
        {positions.length === 0 ? (
          <div className="empty">No portfolio holds {symbol}.</div>
        ) : (
          <table className="data">
            <thead>
              <tr>
                <th>Portfolio</th>
                <th>Kind</th>
                <th className="num">Quantity</th>
                <th className="num">Average cost</th>
                <th className="num">Value</th>
              </tr>
            </thead>
            <tbody>
              {positions.map((pos) => (
                <tr key={pos.portfolio.id} className="clickable" onClick={() => onOpenPortfolio(pos.portfolio.id)}>
                  <td><strong>{pos.portfolio.name}</strong></td>
                  <td className="subtle">{pos.portfolio.kind}</td>
                  <td className="num">{pos.quantity.toLocaleString("en-CA", { maximumFractionDigits: 4 })}</td>
                  <td className="num">{money(pos.avgCost)}</td>
                  <td className="num">{money(pos.value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
