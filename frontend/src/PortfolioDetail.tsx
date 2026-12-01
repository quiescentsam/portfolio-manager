import { Fragment, useEffect, useState } from "react";
import { api } from "./api";
import { HomeChart } from "./HomeChart";
import { LedgerPanel } from "./LedgerPanel";
import { LineagePanel } from "./LineagePanel";
import { PriceRefresh } from "./PriceRefresh";
import { currencyView, groupHoldings, kindTag, sortHoldings, type DisplayCurrency, type GroupBy, type SortKey } from "./logic";
import { money, moneyCcy, percent } from "./format";
import type { PortfolioDetail as Detail } from "./types";

interface Props {
  portfolioId: number;
  onBack: () => void;
  onOpen: (id: number) => void;
  onTrade: (side: "BUY" | "SELL", symbol: string) => void;
  onSecurity: (symbol: string) => void;
}

const signClass = (n: number) => (n >= 0 ? "pos" : "neg");

function sortLabel(active: boolean, dir: 1 | -1) {
  return active ? (dir > 0 ? " ▲" : " ▼") : "";
}

export function PortfolioDetail({ portfolioId, onBack, onOpen, onTrade, onSecurity }: Props) {
  const [p, setP] = useState<Detail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState(0); // bumped after a ledger change so this page reloads
  const [sortKey, setSortKey] = useState<SortKey>("value");
  const [sortDir, setSortDir] = useState<1 | -1>(-1);
  const [groupBy, setGroupBy] = useState<GroupBy>("none");
  const [displayCcy, setDisplayCcy] = useState<DisplayCurrency>("CAD");
  const [usdCad, setUsdCad] = useState<number | undefined>(undefined); // latest stored USD/CAD rate
  const sortTh = (key: SortKey, label: string, align = "") => (
    <th className={align}>
      <button
        className="btn btn-ghost"
        onClick={() => {
          if (sortKey === key) setSortDir(sortDir === 1 ? -1 : 1);
          else {
            setSortKey(key);
            setSortDir(key === "symbol" ? 1 : -1);
          }
        }}
      >
        {label}
        {sortLabel(sortKey === key, sortDir)}
      </button>
    </th>
  );

  useEffect(() => {
    let active = true;
    api
      .listFxRates()
      .then((rates) => {
        if (!active) return;
        const usd = rates.filter((r) => r.pair === "USDCAD").sort((a, b) => (a.date < b.date ? 1 : -1))[0];
        setUsdCad(usd?.rate);
      })
      .catch(() => {
        // no rate stored: conversions say so
      });
    return () => {
      active = false;
    };
  }, []);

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
  }, [portfolioId, version]);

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
            <span className={kindTag(p.kind).className}>{kindTag(p.kind).text}</span> · {p.start_date} → {p.end_date ?? "open"} · as of {p.current_date}
          </div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          {p.kind === "real" && (
            <>
              <button className="btn" onClick={() => onTrade("BUY", "")}>Buy</button>
              <button className="btn btn-secondary" onClick={() => onTrade("SELL", "")}>Sell</button>
            </>
          )}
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

      <HomeChart
        title="Value over time"
        label={`Total value of ${p.name} over time`}
        points={p.snapshots.map((s) => ({ date: s.date, total: s.total_value }))}
      />

      <PriceRefresh
        portfolioId={p.id}
        schedule={p.price_refresh ?? "daily"}
        quotes={p.quotes ?? []}
        onChanged={() => setVersion((v) => v + 1)}
      />

      <LineagePanel p={p} onOpen={onOpen} />

      {p.holdings.length > 0 || p.cash > 0 ? (
        <div className="card section">
          <div className="page-head" style={{ marginBottom: 8 }}>
            <h2 style={{ margin: 0 }}>Currency view</h2>
            <label className="field" style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
              Show in
              <select value={displayCcy} onChange={(e) => setDisplayCcy(e.target.value as DisplayCurrency)}>
                <option value="CAD">CAD</option>
                <option value="USD">USD</option>
                <option value="Native">Native (each currency)</option>
              </select>
            </label>
          </div>
          {(() => {
            const out = currencyView(p.holdings, p.cash, displayCcy, usdCad);
            return out.lines.map((line) => (
              <div key={line} className={out.needsFx ? "alert alert-info" : "row"}>
                {line}
              </div>
            ));
          })()}
        </div>
      ) : null}

      <div className="kpis">
        <Tile label="Total value" value={money(p.total_value)} />
        <Tile label="Return" value={percent(p.return_pct)} className={signClass(p.return_pct)} />
        <Tile
          label="Cash"
          value={Object.entries(p.cash_by_currency ?? { CAD: p.cash })
            .map(([ccy, amt]) => moneyCcy(amt, ccy))
            .join(" · ")}
        />
        <Tile label="Holdings" value={String(p.holdings.length)} />
      </div>

      <div className="kpis">
        <Tile label="CAGR" value={fmtPct(m.cagr_pct)} className={m.cagr_pct == null ? "" : signClass(m.cagr_pct)} />
        <Tile label="Max drawdown" value={fmtPct(m.max_drawdown_pct)} className="neg" />
        <Tile label="Volatility" value={fmtPct(m.volatility_pct)} />
        <Tile label="S&P 500 return" value={fmtPct(m.benchmark_return_pct)} />
      </div>

      {p.kind === "real" && <LedgerPanel portfolioId={p.id} onChanged={() => setVersion((v) => v + 1)} />}

      <div className="card section">
        <div className="page-head" style={{ marginBottom: 8 }}>
          <h2 style={{ margin: 0 }}>Holdings</h2>
          <label className="field" style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
            Group by
            <select value={groupBy} onChange={(e) => setGroupBy(e.target.value as GroupBy)}>
              <option value="none">None</option>
              <option value="currency">Currency</option>
              <option value="country">Country of listing</option>
            </select>
          </label>
        </div>
        {p.holdings.length === 0 ? (
          <div className="empty">No open positions.</div>
        ) : (
          <table className="data">
            <thead>
              <tr>
                {sortTh("symbol", "Symbol")}
                {sortTh("quantity", "Quantity", "num")}
                <th className="num">Avg cost</th>
                {sortTh("price", "Price", "num")}
                {sortTh("value", "Value", "num")}
                {sortTh("unrealized_pnl", "Unrealized P&amp;L", "num")}
                {sortTh("realized_pnl", "Realized P&amp;L", "num")}
                <th className="num">Trade</th>
              </tr>
            </thead>
            <tbody>
              {groupHoldings(sortHoldings(p.holdings, sortKey, sortDir), groupBy).map((g) => (
                <Fragment key={g.label}>
                  {groupBy !== "none" && (
                    <tr>
                      <td colSpan={9} className="subtle" style={{ background: "var(--bg)" }}>
                        <strong>{g.label}</strong>
                      </td>
                    </tr>
                  )}
                  {g.rows.map((h) => (
                <tr key={h.symbol}>
                  <td>
                    <button className="btn btn-ghost" onClick={() => onSecurity(h.symbol)}>
                      <strong>{h.symbol}</strong>
                    </button>
                  </td>
                  <td className="num">{h.quantity.toFixed(4)}</td>
                  <td className="num">{money(h.avg_cost)}</td>
                  <td className="num">{money(h.price)}</td>
                  <td className="num">{money(h.value)}</td>
                  <td className={`num ${signClass(h.unrealized_pnl)}`}>{money(h.unrealized_pnl)}</td>
                  <td className={`num ${signClass(h.realized_pnl)}`}>{money(h.realized_pnl)}</td>
                  <td className="num">
                    {p.kind === "real" && (
                      <>
                        <button className="btn btn-secondary" onClick={() => onTrade("BUY", h.symbol)}>Buy</button>{" "}
                        <button className="btn btn-secondary" onClick={() => onTrade("SELL", h.symbol)}>Sell</button>
                      </>
                    )}
                  </td>
                </tr>
                  ))}
                </Fragment>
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
                <th className="num">Gain (CAD)</th>
                <th className="num">of which price</th>
                <th className="num">of which currency</th>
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
                  <td className={`num ${signClass(t.realized_pnl)}`}>{moneyCcy(t.realized_pnl, t.currency ?? "CAD")}</td>
                  <td className={`num ${signClass(t.realized_cad ?? 0)}`}>{t.realized_cad == null ? "—" : moneyCcy(t.realized_cad, "CAD")}</td>
                  <td className="num">{t.price_effect_cad == null ? "—" : moneyCcy(t.price_effect_cad, "CAD")}</td>
                  <td className="num">{t.fx_effect_cad == null ? "—" : moneyCcy(t.fx_effect_cad, "CAD")}</td>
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
