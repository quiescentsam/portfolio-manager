import { useEffect, useState, type FormEvent } from "react";
import { api } from "./api";
import type { FxRateRow } from "./types";

/** Hand-entered USD/CAD rates. Used only on or after the day entered; rates are never estimated. */
export function FxRates() {
  const [rows, setRows] = useState<FxRateRow[]>([]);
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [rate, setRate] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setRows(await api.listFxRates());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load FX rates");
    }
  }

  useEffect(() => {
    let active = true;
    api
      .listFxRates()
      .then((r) => {
        if (active) setRows(r);
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load FX rates");
      });
    return () => {
      active = false;
    };
  }, []);

  async function onAdd(e: FormEvent) {
    e.preventDefault();
    try {
      await api.addFxRate({ pair: "USDCAD", date, rate: Number(rate), source: "manual" });
      setRate("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the rate");
    }
  }

  const latest = rows.filter((r) => r.pair === "USDCAD").sort((a, b) => (a.date < b.date ? 1 : -1))[0];

  return (
    <div className="card section">
      <h2>USD/CAD rates</h2>
      <div className="subtle" style={{ marginBottom: 8 }}>
        Entered by hand until a rate provider is connected. Latest: {latest ? `${latest.rate} on ${latest.date}` : "none stored"}.
      </div>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <form onSubmit={onAdd} style={{ display: "flex", gap: 8, alignItems: "flex-end" }}>
        <label className="field">
          Rate day
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
        </label>
        <label className="field">
          CAD per 1 USD
          <input type="number" min="0" step="any" value={rate} onChange={(e) => setRate(e.target.value)} required />
        </label>
        <button className="btn" type="submit">Save rate</button>
      </form>
    </div>
  );
}
