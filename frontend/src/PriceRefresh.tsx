import { useState } from "react";
import { api } from "./api";
import type { PriceSchedule, QuoteRow } from "./types";

const SCHEDULE_OPTIONS: { value: PriceSchedule; label: string }[] = [
  { value: "every_15_min", label: "Every 15 minutes" },
  { value: "hourly", label: "Hourly" },
  { value: "daily", label: "Daily" },
  { value: "manual", label: "Only when I refresh" },
];

function when(iso: string | null) {
  return iso ? new Date(iso).toLocaleString("en-CA", { dateStyle: "medium", timeStyle: "short" }) : "Not yet";
}

/** Per-portfolio price schedule and the stored prices of the symbols it holds. */
export function PriceRefresh({
  portfolioId,
  schedule,
  quotes,
  onChanged,
}: {
  portfolioId: number;
  schedule: PriceSchedule;
  quotes: QuoteRow[];
  onChanged: () => void;
}) {
  const [choice, setChoice] = useState<PriceSchedule>(schedule);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await api.setPriceRefresh(portfolioId, choice);
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save the schedule");
    } finally {
      setBusy(false);
    }
  }

  async function refreshNow() {
    setBusy(true);
    setError(null);
    try {
      await api.refreshPrices(portfolioId);
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not refresh prices");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card section">
      <h2>Price updates</h2>
      <div className="subtle note">
        Each symbol is priced once and shared by every portfolio that holds it. It updates on the most frequent schedule of any
        portfolio holding it.
      </div>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <div className="price-controls">
        <label className="field">
          Update prices
          <select value={choice} onChange={(e) => setChoice(e.target.value as PriceSchedule)}>
            {SCHEDULE_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <button className="btn" onClick={save} disabled={busy || choice === schedule}>
          Save schedule
        </button>
        <button className="btn btn-secondary" onClick={refreshNow} disabled={busy}>
          Refresh now
        </button>
      </div>

      {quotes.length === 0 ? (
        <div className="subtle gap-top">No held symbols to price yet.</div>
      ) : (
        <table className="data gap-top">
          <thead>
            <tr>
              <th>Symbol</th>
              <th className="num">Price</th>
              <th>Last update</th>
              <th>Next update</th>
              <th>Shared with</th>
            </tr>
          </thead>
          <tbody>
            {quotes.map((q) => (
              <tr key={q.symbol}>
                <td>{q.symbol}</td>
                <td className="num">{q.close == null ? "—" : q.close.toFixed(2)}</td>
                <td>{when(q.as_of)}</td>
                <td>{q.next_update ? when(q.next_update) : "On request"}</td>
                <td>{q.shared_with === 1 ? "This portfolio" : `${q.shared_with} portfolios`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
