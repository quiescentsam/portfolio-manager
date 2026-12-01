import { useState } from "react";
import { api } from "./api";
import { TriggerPicker } from "./TriggerPicker";
import { kindTag } from "./logic";
import type { PortfolioSummary, Trigger } from "./types";

interface Props {
  portfolios: PortfolioSummary[];
  onOpen: (id: number) => void;
  onChanged: () => void;
}

export function TriggersView({ portfolios, onOpen, onChanged }: Props) {
  const [pid, setPid] = useState<number | null>(portfolios[0]?.id ?? null);
  const [trigger, setTrigger] = useState<Trigger>({ type: "daily", time: "16:30" });
  const [error, setError] = useState<string | null>(null);

  async function save() {
    if (pid === null) return;
    setError(null);
    try {
      const copy = await api.createCopy(pid, { trigger });
      onChanged();
      onOpen(copy.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save trigger");
    }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Triggers</h1>
          <div className="subtle">Each portfolio has one trigger. Saving a new trigger creates a copy.</div>
        </div>
      </div>
      <div className="card">
        <table className="data">
          <thead>
            <tr>
              <th>Portfolio</th>
              <th>Trigger</th>
              <th className="num">Action</th>
            </tr>
          </thead>
          <tbody>
            {portfolios.map((p) => (
              <tr key={p.id}>
                <td>
                  <strong>{p.name}</strong> <span className={kindTag(p.kind).className}>{kindTag(p.kind).text}</span>
                </td>
                <td>{p.trigger_label}</td>
                <td className="num">
                  <button className="btn btn-ghost" onClick={() => onOpen(p.id)}>
                    Open
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card section" style={{ maxWidth: 640 }}>
        <h2>New trigger</h2>
        {error && <div className="alert alert-error" role="alert">{error}</div>}
        <label className="field">
          Apply to portfolio
          <select value={pid ?? ""} onChange={(e) => setPid(Number(e.target.value))}>
            {portfolios.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <div style={{ marginTop: 10 }}>
          <TriggerPicker id="new-trigger" value={trigger} onChange={setTrigger} />
        </div>
        <div style={{ marginTop: 12 }}>
          <button className="btn" onClick={save} disabled={pid === null}>
            Save trigger as copy
          </button>
        </div>
      </div>
    </div>
  );
}
