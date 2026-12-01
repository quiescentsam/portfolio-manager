import { useEffect, useState, type FormEvent } from "react";
import { api } from "./api";
import type { AppSettings } from "./types";

interface Props {
  onSamplesChanged: () => void;
}

const BENCHMARK_PATTERN = "^\\^?[A-Z0-9.\\-]{1,20}$";

/** Settings: values the app reads, the ones you can change, and the demo-only sample portfolios. */
export function SettingsPage({ onSamplesChanged }: Props) {
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [benchmark, setBenchmark] = useState("");
  const [baseCurrency, setBaseCurrency] = useState<"CAD" | "USD">("CAD");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api
      .getSettings()
      .then((s) => {
        if (!active) return;
        setSettings(s);
        setBenchmark(s.benchmark);
        setBaseCurrency(s.base_currency);
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load settings");
      });
    return () => {
      active = false;
    };
  }, []);

  async function onSave(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const updated = await api.saveSettings({ benchmark, base_currency: baseCurrency });
      setSettings(updated);
      setMessage("Settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save settings");
    }
  }

  async function onToggleDemo(on: boolean) {
    setError(null);
    try {
      const updated = await api.saveSettings({ demo_mode: on });
      setSettings(updated);
      setMessage(on ? "Demo mode on. Sample portfolios are loaded." : "Demo mode off. Sample portfolios are removed.");
      onSamplesChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change demo mode");
    }
  }

  if (!settings) {
    return <div>{error ? <div className="alert alert-error" role="alert">{error}</div> : <p className="subtle">Loading…</p>}</div>;
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Settings</h1>
          <div className="subtle">Values the app uses. Only the first two can be changed here.</div>
        </div>
      </div>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {message && <div className="alert alert-info" role="status">{message}</div>}

      <form onSubmit={onSave} className="card" style={{ maxWidth: 640 }}>
        <h2>Market data</h2>
        <label className="field">
          Benchmark
          <span className="hint">Index used for the benchmark return. Needs a price file, for example data/prices/GSPC.csv.</span>
          <input value={benchmark} onChange={(e) => setBenchmark(e.target.value)} pattern={BENCHMARK_PATTERN} required />
        </label>
        <label className="field" style={{ marginTop: 12 }}>
          Base currency
          <span className="hint">Shown as the default currency. Conversions still need the stored USD/CAD rate.</span>
          <select value={baseCurrency} onChange={(e) => setBaseCurrency(e.target.value as "CAD" | "USD")}>
            <option value="CAD">CAD</option>
            <option value="USD">USD</option>
          </select>
        </label>
        <div style={{ marginTop: 12 }}>
          <button className="btn" type="submit">Save settings</button>
        </div>
      </form>

      <div className="card section" style={{ maxWidth: 640 }}>
        <h2>Running</h2>
        <div className="row"><span>Scheduler</span><span>{settings.scheduler_enabled ? `On, every ${settings.scheduler_interval_seconds / 60} minutes` : "Off"}</span></div>
        <div className="row"><span>Demo mode</span><span>{settings.demo_mode ? "On" : "Off"}</span></div>
        <div className="subtle" style={{ marginTop: 8 }}>
          Scheduler and data folders are set with environment variables (see .env.example).
        </div>
      </div>

      <div className="card section" style={{ maxWidth: 640 }}>
        <h2>Demo mode</h2>
        <label className="field" style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
          <input
            type="checkbox"
            checked={settings.demo_mode}
            onChange={(e) => onToggleDemo(e.target.checked)}
          />
          Demo mode
        </label>
        <div className="subtle" style={{ marginTop: 8 }}>
          On: sample portfolios are loaded into the database and shown, marked as demo. Off: they are removed.
          Real portfolios are never changed.
        </div>
      </div>
    </div>
  );
}
