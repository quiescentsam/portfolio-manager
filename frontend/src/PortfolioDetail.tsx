import { useEffect, useState, type FormEvent } from "react";
import { api } from "./api";
import { LineagePanel } from "./LineagePanel";
import { money, percent } from "./format";
import type { PortfolioDetail as Detail } from "./types";

interface Props {
  portfolioId: number;
  onBack: () => void;
  onOpen: (id: number) => void;
}

const signClass = (n: number) => (n >= 0 ? "pos" : "neg");

export function PortfolioDetail({ portfolioId, onBack, onOpen }: Props) {
  const [p, setP] = useState<Detail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setP(await api.getPortfolio(portfolioId));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load portfolio");
    }
  }

  useEffect(() => {
    let active = true;
    api
      .getPortfolio(portfolioId)
      .then((detail) => {
        if (active) {
          setP(detail);
          setError(null);
        }
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load portfolio");
      });
    return () => {
      active = false;
    };
  }, [portfolioId]);

  async function onTick() {
    setBusy(true);
    try {
      setP(await api.tickPortfolio(portfolioId));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not advance portfolio");
    } finally {
      setBusy(false);
    }
  }

  if (!p) {
    return (
      <div>
        <button className="btn btn-secondary" onClick={onBack}>Back to portfolios</button>
        {error ? <div className="alert alert-error" role="alert" style={{ marginTop: 16 }}>{error}</div> : <p className="subtle">Loading…</p>}
      </div>
    );
  }

  const m = p.metrics;
  const kindLabel = p.kind === "real" ? "Real holdings" : "Simulation";

  return (
    <div>
      <button className="btn btn-secondary" onClick={onBack} style={{ marginBottom: 16 }}>
        ← Back to portfolios
      </button>

      <div className="page-head">
        <div>
          <h2 style={{ fontSize: 24, margin: 0 }}>{p.name}</h2>
          <div className="subtle" style={{ marginTop: 4 }}>
            <span className={`pill pill-${p.status}`}>{p.status}</span>{" "}
            {kindLabel} · {p.start_date} → {p.end_date ?? "open"} · as of {p.current_date}
          </div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <a className="btn btn-secondary" href={api.exportUrl(p.id)}>Export CSV</a>
          {p.kind === "simulation" && p.status === "active" && (
            <button className="btn" onClick={onTick} disabled={busy}>
              {busy ? "Advancing…" : "Advance one day"}
            </button>
          )}
        </div>
      </div>

      {p.last_error && <div className="alert alert-warn" role="alert">Last error: {p.last_error}</div>}
      {error && <div className="alert alert-error" role="alert">{error}</div>}

      <LineagePanel p={p} onOpen={onOpen} />

      <div className="kpis">
        <Tile label="Total value" value={money(p.total_value)} />
        <Tile label="Return" value={percent(p.return_pct)} className={signClass(p.return_pct)} />
        <Tile label="Cash" value={money(p.cash)} />
        <Tile label="Holdings" value={String(p.holdings.length)} />
      </div>

      <div className="kpis">
        <Tile label="CAGR" value={fmtPct(m.cagr_pct)} className={m.cagr_pct == null ? "" : signClass(m.cagr_pct)} />
        <Tile label="Max drawdown" value={fmtPct(m.max_drawdown_pct)} className="neg" />
        <Tile label="Volatility" value={fmtPct(m.volatility_pct)} />
        <Tile label="S&P 500 return" value={fmtPct(m.benchmark_return_pct)} />
      </div>

      <div className="card section">
        <h2>Holdings</h2>
        {p.holdings.length === 0 ? (
          <div className="empty">No open positions.</div>
        ) : (
          <table className="data">
            <thead>
              <tr>
                <th>Symbol</th>
                <th className="num">Quantity</th>
                <th className="num">Avg cost</th>
                <th className="num">Price</th>
                <th className="num">Value</th>
                <th className="num">Unrealized P&amp;L</th>
                <th className="num">Realized P&amp;L</th>
              </tr>
            </thead>
            <tbody>
              {p.holdings.map((h) => (
                <tr key={h.symbol}>
                  <td><strong>{h.symbol}</strong></td>
                  <td className="num">{h.quantity.toFixed(4)}</td>
                  <td className="num">{money(h.avg_cost)}</td>
                  <td className="num">{money(h.price)}</td>
                  <td className="num">{money(h.value)}</td>
                  <td className={`num ${signClass(h.unrealized_pnl)}`}>{money(h.unrealized_pnl)}</td>
                  <td className={`num ${signClass(h.realized_pnl)}`}>{money(h.realized_pnl)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card section">
        <h2>Allocation</h2>
        <table className="data">
          <thead>
            <tr>
              <th>Holding</th>
              <th className="num">Value</th>
              <th className="num">Weight</th>
            </tr>
          </thead>
          <tbody>
            {p.allocation.map((a) => (
              <tr key={a.symbol}>
                <td>{a.symbol === "CASH" ? "CASH" : <strong>{a.symbol}</strong>}</td>
                <td className="num">{money(a.value)}</td>
                <td className="num">{percent(a.weight_pct)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {p.kind === "real" && <TradeForm portfolioId={p.id} onRecorded={load} />}

      <div className="card section">
        <h2>Decisions and reasoning</h2>
        {p.decisions.length === 0 ? (
          <div className="empty">No decisions yet. Advance the simulation to request them.</div>
        ) : (
          <table className="data">
            <thead>
              <tr>
                <th>Date</th>
                <th>Symbol</th>
                <th>Decision</th>
                <th>Reasoning</th>
              </tr>
            </thead>
            <tbody>
              {p.decisions.map((d, i) => (
                <tr key={i}>
                  <td className="subtle">{d.date}</td>
                  <td><strong>{d.symbol}</strong></td>
                  <td><span className={`decision decision-${d.decision}`}>{d.decision}</span></td>
                  <td>{d.reasoning}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card section">
        <h2>Trades</h2>
        {p.trades.length === 0 ? (
          <div className="empty">No trades executed.</div>
        ) : (
          <table className="data">
            <thead>
              <tr>
                <th>Date</th>
                <th>Side</th>
                <th>Symbol</th>
                <th>Source</th>
                <th className="num">Quantity</th>
                <th className="num">Price</th>
                <th className="num">Fee</th>
                <th className="num">Amount</th>
                <th className="num">Realized P&amp;L</th>
              </tr>
            </thead>
            <tbody>
              {p.trades.map((t, i) => (
                <tr key={i}>
                  <td className="subtle">{t.date}</td>
                  <td><span className={`decision decision-${t.side}`}>{t.side}</span></td>
                  <td><strong>{t.symbol}</strong></td>
                  <td className="subtle">{t.source}</td>
                  <td className="num">{t.quantity.toFixed(4)}</td>
                  <td className="num">{money(t.price)}</td>
                  <td className="num">{money(t.fee)}</td>
                  <td className="num">{money(t.amount)}</td>
                  <td className={`num ${signClass(t.realized_pnl)}`}>{money(t.realized_pnl)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card section">
        <h2>Value over time</h2>
        {p.snapshots.length === 0 ? (
          <div className="empty">No snapshots yet.</div>
        ) : (
          <table className="data">
            <thead>
              <tr>
                <th>Date</th>
                <th className="num">Cash</th>
                <th className="num">Holdings</th>
                <th className="num">Total</th>
              </tr>
            </thead>
            <tbody>
              {p.snapshots.map((s) => (
                <tr key={s.date}>
                  <td className="subtle">{s.date}</td>
                  <td className="num">{money(s.cash)}</td>
                  <td className="num">{money(s.holdings_value)}</td>
                  <td className="num">{money(s.total_value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function fmtPct(n: number | null): string {
  return n == null ? "—" : percent(n);
}

function Tile({ label, value, className = "" }: { label: string; value: string; className?: string }) {
  return (
    <div className="card kpi">
      <div className="label">{label}</div>
      <div className={`value ${className}`}>{value}</div>
    </div>
  );
}

function TradeForm({ portfolioId, onRecorded }: { portfolioId: number; onRecorded: () => void }) {
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");
  const [symbol, setSymbol] = useState("");
  const [quantity, setQuantity] = useState("");
  const [price, setPrice] = useState("");
  const [fee, setFee] = useState("0");
  const [date, setDate] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    try {
      await api.addTrade(portfolioId, {
        side,
        symbol: symbol.trim().toUpperCase(),
        quantity: Number(quantity),
        price: Number(price),
        fee: Number(fee || 0),
        date,
      });
      setSymbol("");
      setQuantity("");
      setPrice("");
      setFee("0");
      setError(null);
      onRecorded();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not record trade");
    }
  }

  return (
    <div className="card section">
      <h2>Record a trade</h2>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <form onSubmit={onSubmit} style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr) auto", gap: 12, alignItems: "end" }}>
        <label className="field">
          Side
          <select value={side} onChange={(e) => setSide(e.target.value as "BUY" | "SELL")}>
            <option value="BUY">BUY</option>
            <option value="SELL">SELL</option>
          </select>
        </label>
        <label className="field">
          Symbol
          <input value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder="AAPL" required />
        </label>
        <label className="field">
          Quantity
          <input type="number" min="0" step="any" value={quantity} onChange={(e) => setQuantity(e.target.value)} required />
        </label>
        <label className="field">
          Price
          <input type="number" min="0" step="any" value={price} onChange={(e) => setPrice(e.target.value)} required />
        </label>
        <label className="field">
          Fee
          <input type="number" min="0" step="any" value={fee} onChange={(e) => setFee(e.target.value)} />
        </label>
        <label className="field">
          Date
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
        </label>
        <button type="submit" className="btn">Add trade</button>
      </form>
    </div>
  );
}
