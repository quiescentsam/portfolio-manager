import { useEffect, useState, type FormEvent } from "react";
import { api } from "./api";
import { money } from "./format";
import { previewTrade } from "./tradePreview";
import type { PortfolioSummary } from "./types";

export interface TradeStart {
  portfolioId?: number;
  side?: "BUY" | "SELL";
  symbol?: string;
}

interface Props {
  portfolios: PortfolioSummary[]; // real portfolios only: simulations take trades from the simulation
  start: TradeStart;
  onClose: () => void;
  onSaved: () => void;
}

/** Buy or sell record with a preview of its effect. Records only; nothing is placed with a broker. */
export function TradeDrawer({ portfolios, start, onClose, onSaved }: Props) {
  const [portfolioId, setPortfolioId] = useState<number | undefined>(start.portfolioId ?? portfolios[0]?.id);
  const [side, setSide] = useState<"BUY" | "SELL">(start.side ?? "BUY");
  const [symbol, setSymbol] = useState(start.symbol ?? "");
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [quantity, setQuantity] = useState("");
  const [price, setPrice] = useState("");
  const [fee, setFee] = useState("0");
  const [holding, setHolding] = useState({ heldQty: 0, avgCost: 0, cash: 0 });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (portfolioId === undefined) return;
    let active = true;
    api
      .getPortfolio(portfolioId)
      .then((d) => {
        if (!active) return;
        const h = d.holdings.find((x) => x.symbol === symbol.trim().toUpperCase());
        setHolding({ heldQty: h?.quantity ?? 0, avgCost: h?.avg_cost ?? 0, cash: d.cash });
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load the portfolio");
      });
    return () => {
      active = false;
    };
  }, [portfolioId, symbol]);

  const preview = previewTrade({
    side,
    quantity: Number(quantity),
    price: Number(price),
    fee: Number(fee || 0),
    ...holding,
  });
  const blocked = preview.errors.length > 0 || portfolioId === undefined || !symbol.trim();

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (portfolioId === undefined) return;
    setSaving(true);
    setError(null);
    try {
      await api.addTrade(portfolioId, {
        side,
        symbol: symbol.trim().toUpperCase(),
        quantity: Number(quantity),
        price: Number(price),
        fee: Number(fee || 0),
        date,
      });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not record the trade");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <div className="modal-back" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-modal="true" aria-labelledby="trade-title">
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <h2 id="trade-title" style={{ margin: 0, fontSize: 16 }}>
            {side === "BUY" ? "Record a buy" : "Record a sell"}
          </h2>
          <button className="btn btn-secondary" style={{ marginLeft: "auto" }} onClick={onClose}>
            Close
          </button>
        </div>
        <div className="subtle" style={{ marginTop: 4 }}>Records only. Nothing is placed with a broker.</div>
        {error && <div className="alert alert-error" role="alert">{error}</div>}

        <form onSubmit={onSubmit}>
          <label className="field">
            Portfolio
            <select value={portfolioId ?? ""} onChange={(e) => setPortfolioId(Number(e.target.value))}>
              {portfolios.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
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
            Date
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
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

          <div className="card" style={{ marginTop: 14 }} aria-live="polite">
            {preview.errors.length > 0 && (
              <div className="alert alert-error">{preview.errors.join(" ")}</div>
            )}
            {(quantity || price) && (
              <>
                <strong>Preview of effect</strong>
                <div className="row"><span>Quantity after</span><span>{preview.after.quantity.toLocaleString("en-CA", { maximumFractionDigits: 4 })}</span></div>
                <div className="row"><span>Cash after</span><span>{money(preview.after.cash)} CAD</span></div>
                {side === "BUY" && <div className="row"><span>Average cost after</span><span>{money(preview.after.avgCost)}</span></div>}
                {side === "SELL" && preview.after.realized !== null && (
                  <div className="row"><span>Realized gain</span><span>{money(preview.after.realized)}</span></div>
                )}
                <div className="subtle" style={{ marginTop: 6 }}>
                  Average cost includes fees. A backdated trade recalculates later history.
                </div>
              </>
            )}
          </div>

          <div style={{ display: "flex", gap: 8, marginTop: 14 }}>
            <button className="btn" type="submit" disabled={blocked || saving}>
              Add trade
            </button>
            <button className="btn btn-secondary" type="button" onClick={onClose}>
              Cancel
            </button>
          </div>
        </form>
      </aside>
    </>
  );
}
