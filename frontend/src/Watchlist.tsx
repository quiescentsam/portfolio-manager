import { useEffect, useState, type FormEvent } from "react";
import { api } from "./api";
import type { WatchRow } from "./types";

export function Watchlist() {
  const [rows, setRows] = useState<WatchRow[]>([]);
  const [symbol, setSymbol] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function refresh() {
    setLoading(true);
    try {
      setRows(await api.listWatchlist());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load watchlist");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    api
      .listWatchlist()
      .then((list) => {
        if (active) {
          setRows(list);
          setError(null);
        }
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load watchlist");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function onAdd(e: FormEvent) {
    e.preventDefault();
    try {
      await api.addWatch(symbol.trim());
      setSymbol("");
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add symbol");
    }
  }

  async function onRemove(sym: string) {
    try {
      await api.removeWatch(sym);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove symbol");
    }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Watchlist</h1>
          <div className="subtle">Stocks you don't hold, with the latest decision and reasoning</div>
        </div>
      </div>

      {error && <div className="alert alert-error" role="alert">{error}</div>}

      <div className="card" style={{ marginBottom: 16 }}>
        <form onSubmit={onAdd} style={{ display: "flex", gap: 10, alignItems: "flex-end" }}>
          <label className="field" style={{ flex: 1, maxWidth: 260 }}>
            Symbol
            <input value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder="NVDA" required />
          </label>
          <button type="submit" className="btn">Add to watchlist</button>
        </form>
      </div>

      <div className="card">
        {loading ? (
          <p className="subtle">Loading…</p>
        ) : rows.length === 0 ? (
          <div className="empty">Your watchlist is empty.</div>
        ) : (
          <table className="data">
            <thead>
              <tr>
                <th>Symbol</th>
                <th>Decision</th>
                <th>Reasoning</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.symbol}>
                  <td><strong>{r.symbol}</strong></td>
                  <td>{r.decision && <span className={`decision decision-${r.decision}`}>{r.decision}</span>}</td>
                  <td>
                    {r.error ? <span style={{ color: "#b42318" }}>{r.error}</span> : r.reasoning}
                  </td>
                  <td className="num">
                    <button className="btn btn-secondary" onClick={() => onRemove(r.symbol)} aria-label={`Remove ${r.symbol}`}>
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
