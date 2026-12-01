import { useEffect, useState, type FormEvent } from "react";
import { api } from "./api";
import { TriggerPicker, defaultTrigger } from "./TriggerPicker";
import { WealthsimpleImport } from "./WealthsimpleImport";
import type { PortfolioKind, PortfolioSummary, StrategyInfo, Trigger } from "./types";

interface Props {
  onCreated: (p: PortfolioSummary) => void;
  onCancel: () => void;
}

export function CreatePortfolioForm({ onCreated, onCancel }: Props) {
  const [name, setName] = useState("");
  const [kind, setKind] = useState<PortfolioKind>("simulation");
  const [startingCash, setStartingCash] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [positionPct, setPositionPct] = useState("10");
  const [universe, setUniverse] = useState("");
  const [strategy, setStrategy] = useState("Manual");
  const [strategies, setStrategies] = useState<StrategyInfo[]>([]);
  const [trigger, setTrigger] = useState<Trigger>(defaultTrigger("daily"));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [source, setSource] = useState<"blank" | "wealthsimple">("blank");

  const isSimulation = kind === "simulation";

  useEffect(() => {
    let active = true;
    api
      .listStrategies()
      .then((list) => {
        if (active) setStrategies(list);
      })
      .catch(() => {
        // strategies are optional for creating a portfolio; the select shows Manual
      });
    return () => {
      active = false;
    };
  }, []);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const symbols = universe
        .split(",")
        .map((s) => s.trim().toUpperCase())
        .filter(Boolean);
      const created = await api.createPortfolio({
        name: name.trim(),
        kind,
        strategy,
        trigger,
        starting_cash: Number(startingCash),
        start_date: startDate,
        ...(isSimulation ? { end_date: endDate } : {}),
        position_pct: Number(positionPct) / 100,
        universe: symbols,
      });
      onCreated(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create portfolio");
    } finally {
      setSaving(false);
    }
  }

  const blankForm = (
    <form onSubmit={onSubmit}>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <div className="form-grid">
        <label className="field full">
          Name
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Growth 2026" required />
        </label>
        <label className="field">
          Kind
          <span className="hint">Simulation runs decisions automatically; real holdings are trades you record</span>
          <select value={kind} onChange={(e) => setKind(e.target.value as PortfolioKind)}>
            <option value="simulation">Simulation</option>
            <option value="real">Real holdings</option>
          </select>
        </label>
        <label className="field">
          Starting cash
          <input
            type="number"
            min="0"
            step="any"
            placeholder="10000"
            value={startingCash}
            onChange={(e) => setStartingCash(e.target.value)}
            required
          />
        </label>
        <label className="field">
          Position size
          <span className="hint">Percent of total value spent per BUY (simulation)</span>
          <input
            type="number"
            min="1"
            max="100"
            step="any"
            value={positionPct}
            onChange={(e) => setPositionPct(e.target.value)}
            required
          />
        </label>
        <label className="field">
          Start date
          <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} required />
        </label>
        {isSimulation && (
          <label className="field">
            End date
            <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} required />
          </label>
        )}
        <label className="field">
          Strategy
          <select value={strategy} onChange={(e) => setStrategy(e.target.value)}>
            {strategies.map((s) => (
              <option key={s.name} value={s.name}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        <div className="field full">
          <TriggerPicker id="create-trigger" value={trigger} onChange={setTrigger} />
        </div>
        <label className="field full">
          Universe
          <span className="hint">
            {isSimulation
              ? "Comma-separated stock tickers the decision service will evaluate"
              : "Optional: stock tickers you plan to watch"}
          </span>
          <input
            value={universe}
            onChange={(e) => setUniverse(e.target.value)}
            placeholder="AAPL, MSFT, NVDA"
            required={isSimulation}
          />
        </label>
      </div>
      <div className="form-actions">
        <button type="submit" className="btn" disabled={saving}>
          {saving ? "Creating…" : "Create"}
        </button>
        <button type="button" className="btn btn-secondary" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );

  return (
    <div>
      <div className="toolbar" role="group" aria-label="Start from" style={{ marginBottom: 16 }}>
        <button
          type="button"
          className={source === "blank" ? "btn" : "btn btn-secondary"}
          aria-pressed={source === "blank"}
          onClick={() => setSource("blank")}
        >
          Blank portfolio
        </button>
        <button
          type="button"
          className={source === "wealthsimple" ? "btn" : "btn btn-secondary"}
          aria-pressed={source === "wealthsimple"}
          onClick={() => setSource("wealthsimple")}
        >
          Import from Wealthsimple
        </button>
      </div>
      {source === "blank" ? blankForm : <WealthsimpleImport onCreated={onCreated} onCancel={onCancel} />}
    </div>
  );
}
