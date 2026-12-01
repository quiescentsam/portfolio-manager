import { useState, type FormEvent } from "react";
import { api } from "./api";
import { money } from "./format";
import type { PortfolioSummary, WealthsimplePreview } from "./types";

/** Create a real portfolio from a Wealthsimple holdings report. Shows what will be imported first. */
export function WealthsimpleImport({
  onCreated,
  onCancel,
}: {
  onCreated: (p: PortfolioSummary) => void;
  onCancel: () => void;
}) {
  const [name, setName] = useState("");
  const [fileName, setFileName] = useState("");
  const [text, setText] = useState<string | null>(null);
  const [preview, setPreview] = useState<WealthsimplePreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function onFile(file: File | undefined) {
    setError(null);
    setPreview(null);
    setText(null);
    if (!file) return;
    setFileName(file.name);
    try {
      const body = await file.text();
      setText(body);
      setPreview(await api.previewWealthsimple(body));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not read this file");
    }
  }

  async function onImport(e: FormEvent) {
    e.preventDefault();
    if (!text) return;
    setSaving(true);
    setError(null);
    try {
      onCreated(await api.importWealthsimple(name.trim(), text));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not import this file");
    } finally {
      setSaving(false);
    }
  }

  const importable = preview?.accounts.some((a) => a.cash > 0 || a.positions.length > 0) ?? false;

  return (
    <form onSubmit={onImport}>
      <div className="subtle note">
        Use the holdings report from Wealthsimple (CSV). Each account becomes an account in the new real portfolio, with its
        holdings at book cost and the market price stored for today. The account number is not kept.
      </div>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <div className="form-grid">
        <label className="field full">
          Name
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Wealthsimple TFSA" required />
        </label>
        <label className="field full">
          Holdings report (CSV)
          <input type="file" accept=".csv,text/csv" onChange={(e) => onFile(e.target.files?.[0])} />
          {fileName && <span className="hint">{fileName}</span>}
        </label>
      </div>

      {preview && (
        <div className="gap-top">
          <div className="subtle note">Report as of {preview.report_at.replace("T", " ")}</div>
          {preview.accounts.map((a) => (
            <div key={a.name} className="card gap-top">
              <strong>{a.name}</strong> <span className="subtle">{a.type}</span>
              <div className="subtle">Cash: {money(a.cash)}</div>
              {a.positions.length > 0 && (
                <table className="data gap-top">
                  <thead>
                    <tr>
                      <th>Symbol</th>
                      <th>Name</th>
                      <th className="num">Quantity</th>
                      <th className="num">Book cost</th>
                      <th className="num">Market value</th>
                    </tr>
                  </thead>
                  <tbody>
                    {a.positions.map((p) => (
                      <tr key={p.symbol}>
                        <td>{p.symbol}</td>
                        <td>{p.name}</td>
                        <td className="num">{p.quantity}</td>
                        <td className="num">{money(p.book_cost)}</td>
                        <td className="num">{money(p.market_value)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          ))}
          {preview.skipped.length > 0 && (
            <div className="alert alert-warn gap-top">
              Not imported: {preview.skipped.map((s) => `${s.symbol || "row " + s.line} (${s.reason})`).join("; ")}
            </div>
          )}
        </div>
      )}

      <div className="form-actions">
        <button type="submit" className="btn" disabled={saving || !importable || !name.trim()}>
          {saving ? "Importing…" : "Import portfolio"}
        </button>
        <button type="button" className="btn btn-secondary" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
