import { useEffect, useState } from "react";
import { api } from "./api";
import { money, percent } from "./format";
import { TriggerPicker, triggerLabel } from "./TriggerPicker";
import type { PortfolioDetail, PortfolioSummary, StrategyInfo, Trigger } from "./types";

interface Props {
  p: PortfolioDetail;
  onOpen: (id: number) => void;
}

/** Strategy and trigger for this portfolio. A changed setting creates a copy; the original is not edited. */
export function LineagePanel({ p, onOpen }: Props) {
  const [strategies, setStrategies] = useState<StrategyInfo[]>([]);
  const [family, setFamily] = useState<PortfolioSummary[]>([]);
  const [newStrategy, setNewStrategy] = useState(p.strategy);
  const [newTrigger, setNewTrigger] = useState<Trigger>(p.trigger);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([api.listStrategies(), api.getFamily(p.id)])
      .then(([s, f]) => {
        if (active) {
          setStrategies(s);
          setFamily(f);
        }
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load family");
      });
    return () => {
      active = false;
    };
  }, [p.id, p.changed]);

  async function copy(input: { strategy?: string; trigger?: Trigger }) {
    setError(null);
    try {
      const created = await api.createCopy(p.id, input);
      setMessage(`Created a copy: ${created.name}. The original is unchanged.`);
      onOpen(created.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not create the copy");
    }
  }

  return (
    <div className="section">
      {p.parent_id !== null && (
        <div className="alert alert-info" role="status">
          Copy made {p.forked_on} to change {p.changed}.{" "}
          <button className="btn btn-ghost" onClick={() => onOpen(p.parent_id as number)}>
            Open original
          </button>
        </div>
      )}
      {message && <div className="alert alert-info" role="status">{message}</div>}
      {error && <div className="alert alert-error" role="alert">{error}</div>}

      <div className="card section">
        <h2>Strategy</h2>
        <p className="subtle">{strategies.find((s) => s.name === p.strategy)?.description ?? "Custom settings."}</p>
        <div style={{ display: "flex", gap: 8, alignItems: "flex-end" }}>
          <label className="field" style={{ flex: 1 }}>
            Change strategy
            <select value={newStrategy} onChange={(e) => setNewStrategy(e.target.value)}>
              {strategies.map((s) => (
                <option key={s.name} value={s.name}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <button
            className="btn"
            disabled={newStrategy === p.strategy}
            onClick={() => copy({ strategy: newStrategy })}
          >
            Save strategy as copy
          </button>
        </div>
      </div>

      <div className="card section">
        <h2>Trigger</h2>
        <div className="subtle">Current: {p.trigger_label}</div>
        <TriggerPicker id={`trigger-${p.id}`} value={newTrigger} onChange={setNewTrigger} />
        <div style={{ marginTop: 10 }}>
          <button
            className="btn"
            disabled={triggerLabel(newTrigger) === p.trigger_label}
            onClick={() => copy({ trigger: newTrigger })}
          >
            Save trigger as copy
          </button>
        </div>
        <div className="subtle" style={{ marginTop: 6 }}>
          {p.kind === "simulation"
            ? "Simulated portfolio: the trigger runs a simulated step."
            : "Real holdings: the trigger prompts a review. It never places or records a trade."}
        </div>
      </div>

      {family.length > 1 && (
        <div className="card section">
          <h2>Compare: this portfolio and its copies</h2>
          <table className="data">
            <thead>
              <tr>
                <th>Measure</th>
                {family.map((f) => (
                  <th key={f.id} className="num">
                    {f.name}
                    {f.id === p.id ? " (this)" : ""}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <td className="subtle">Kind</td>
                {family.map((f) => <td key={f.id} className="num">{f.kind}</td>)}
              </tr>
              <tr>
                <td className="subtle">Strategy</td>
                {family.map((f) => <td key={f.id} className="num">{f.strategy}</td>)}
              </tr>
              <tr>
                <td className="subtle">Trigger</td>
                {family.map((f) => <td key={f.id} className="num">{f.trigger_label}</td>)}
              </tr>
              <tr>
                <td className="subtle">Total (CAD)</td>
                {family.map((f) => <td key={f.id} className="num">{money(f.total_value)}</td>)}
              </tr>
              <tr>
                <td className="subtle">Return since start</td>
                {family.map((f) => <td key={f.id} className="num">{percent(f.return_pct)}</td>)}
              </tr>
            </tbody>
          </table>
          <div className="subtle" style={{ marginTop: 6 }}>
            Copies start from the change date, so returns are compared from that date.
          </div>
        </div>
      )}
    </div>
  );
}
