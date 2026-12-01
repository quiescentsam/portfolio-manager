import { useEffect, useState, type FormEvent } from "react";
import { api } from "./api";
import { money } from "./format";
import type { AccountRow, HistoryRow, LedgerTx, LedgerType, NewLedgerTx } from "./types";

const LABELS: Record<LedgerType, string> = {
  opening_balance: "Opening balance",
  deposit: "Deposit",
  withdrawal: "Withdrawal",
  buy: "Buy",
  sell: "Sell",
  dividend: "Dividend",
  interest: "Interest",
  fee: "Fee",
  transfer: "Transfer",
  split: "Split",
  conversion: "Currency conversion",
};

const TYPES = Object.keys(LABELS) as LedgerType[];

/** Which fields each entry type needs. Other fields are left out of the request. */
function fieldsFor(type: LedgerType): string[] {
  switch (type) {
    case "buy":
    case "sell":
      return ["symbol", "quantity", "price", "fee"];
    case "split":
      return ["symbol", "ratio"];
    case "conversion":
      return ["amount", "currency2", "amount2"];
    case "transfer":
      return ["amount", "to_account_id"];
    default:
      return ["amount"];
  }
}

interface Props {
  portfolioId: number;
  onChanged: () => void;
}

/** Transactions for a real portfolio. Holdings and cash come from these entries. */
export function LedgerPanel({ portfolioId, onChanged }: Props) {
  const [rows, setRows] = useState<LedgerTx[]>([]);
  const [accounts, setAccounts] = useState<AccountRow[]>([]);
  const [history, setHistory] = useState<HistoryRow[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [type, setType] = useState<LedgerType>("deposit");
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [accountId, setAccountId] = useState<number | null>(null);
  const [currency, setCurrency] = useState<"CAD" | "USD">("CAD");
  const [symbol, setSymbol] = useState("");
  const [quantity, setQuantity] = useState("");
  const [price, setPrice] = useState("");
  const [fee, setFee] = useState("0");
  const [amount, setAmount] = useState("");
  const [ratio, setRatio] = useState("");
  const [currency2, setCurrency2] = useState<"CAD" | "USD">("USD");
  const [amount2, setAmount2] = useState("");
  const [fxRate, setFxRate] = useState("");
  const [editing, setEditing] = useState<number | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});

  async function load() {
    try {
      const [tx, accts, hist] = await Promise.all([
        api.listTransactions(portfolioId),
        api.listAccounts(portfolioId),
        api.history(portfolioId),
      ]);
      setRows(tx);
      setAccounts(accts);
      setHistory(hist);
      setAccountId((current) => current ?? accts[0]?.id ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load transactions");
    }
  }

  useEffect(() => {
    let active = true;
    Promise.all([api.listTransactions(portfolioId), api.listAccounts(portfolioId), api.history(portfolioId)])
      .then(([tx, accts, hist]) => {
        if (!active) return;
        setRows(tx);
        setAccounts(accts);
        setHistory(hist);
        setAccountId((current) => current ?? accts[0]?.id ?? null);
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load transactions");
      });
    return () => {
      active = false;
    };
  }, [portfolioId]);

  const num = (v: string) => (v.trim() === "" ? null : Number(v));

  async function afterChange(text: string) {
    setMessage(text);
    setError(null);
    await load();
    onChanged();
  }

  async function onAdd(e: FormEvent) {
    e.preventDefault();
    if (accountId === null) return;
    const needs = fieldsFor(type);
    const body: NewLedgerTx = { type, date, account_id: accountId, currency };
    if (needs.includes("symbol")) body.symbol = symbol.trim().toUpperCase();
    if (needs.includes("quantity")) body.quantity = num(quantity);
    if (needs.includes("price")) body.price = num(price);
    if (needs.includes("fee")) body.fee = Number(fee || 0);
    if (needs.includes("amount")) body.amount = num(amount);
    if (needs.includes("ratio")) body.ratio = num(ratio);
    if (needs.includes("currency2")) body.currency2 = currency2;
    if (needs.includes("amount2")) body.amount2 = num(amount2);
    if (needs.includes("to_account_id")) body.to_account_id = accounts.find((a) => a.id !== accountId)?.id ?? null;
    if (currency !== "CAD") body.fx_rate = num(fxRate);
    try {
      await api.addTransaction(portfolioId, body);
      setSymbol("");
      setQuantity("");
      setPrice("");
      setAmount("");
      setRatio("");
      setAmount2("");
      await afterChange(`${LABELS[type]} recorded.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not record the entry");
    }
  }

  async function onDelete(id: number) {
    try {
      await api.deleteTransaction(id);
      await afterChange("Entry deleted. The change can be undone.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete the entry");
    }
  }

  async function onSaveEdit(id: number) {
    try {
      const body: Record<string, number | string> = {};
      for (const [k, v] of Object.entries(draft)) {
        if (v.trim() !== "") body[k] = k === "date" ? v : Number(v);
      }
      await api.patchTransaction(id, body as never);
      setEditing(null);
      await afterChange("Entry updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update the entry");
    }
  }

  async function onUndo() {
    try {
      await api.undoLast(portfolioId);
      await afterChange("Last change undone.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Nothing to undo");
    }
  }

  const needs = fieldsFor(type);

  return (
    <div className="card section">
      <div className="page-head" style={{ marginBottom: 8 }}>
        <h2 style={{ margin: 0 }}>Transactions</h2>
        <div className="toolbar">
          <button className="btn btn-secondary" onClick={onUndo}>Undo last change</button>
          <button className="btn btn-secondary" onClick={() => setShowHistory(!showHistory)} aria-pressed={showHistory}>
            {showHistory ? "Hide history" : "History"}
          </button>
        </div>
      </div>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {message && <div className="alert alert-info" role="status">{message}</div>}

      <table className="data">
        <thead>
          <tr>
            <th>Date</th>
            <th>Type</th>
            <th>Account</th>
            <th>Symbol</th>
            <th className="num">Quantity</th>
            <th className="num">Price</th>
            <th className="num">Fee</th>
            <th className="num">Amount</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              {editing === r.id ? (
                <>
                  <td><input type="date" defaultValue={r.date} onChange={(e) => setDraft({ ...draft, date: e.target.value })} aria-label="Edit date" /></td>
                  <td>{LABELS[r.type]}</td>
                  <td>{accounts.find((a) => a.id === r.account_id)?.name ?? "—"}</td>
                  <td>{r.symbol ?? "—"}</td>
                  <td><input defaultValue={r.quantity ?? ""} onChange={(e) => setDraft({ ...draft, quantity: e.target.value })} aria-label="Edit quantity" /></td>
                  <td><input defaultValue={r.price ?? ""} onChange={(e) => setDraft({ ...draft, price: e.target.value })} aria-label="Edit price" /></td>
                  <td><input defaultValue={r.fee} onChange={(e) => setDraft({ ...draft, fee: e.target.value })} aria-label="Edit fee" /></td>
                  <td><input defaultValue={r.amount ?? ""} onChange={(e) => setDraft({ ...draft, amount: e.target.value })} aria-label="Edit amount" /></td>
                  <td>
                    <button className="btn" onClick={() => onSaveEdit(r.id)}>Save</button>{" "}
                    <button className="btn btn-secondary" onClick={() => setEditing(null)}>Cancel</button>
                  </td>
                </>
              ) : (
                <>
                  <td className="subtle">{r.date}</td>
                  <td>{LABELS[r.type]}</td>
                  <td>{accounts.find((a) => a.id === r.account_id)?.name ?? "—"}</td>
                  <td>{r.symbol ?? "—"}</td>
                  <td className="num">{r.quantity ?? "—"}</td>
                  <td className="num">{r.price !== null ? money(r.price) : "—"}</td>
                  <td className="num">{money(r.fee)}</td>
                  <td className="num">{r.amount !== null ? money(r.amount) : "—"}</td>
                  <td>
                    {r.type !== "opening_balance" && (
                      <button className="btn btn-secondary" onClick={() => { setEditing(r.id); setDraft({}); }}>Edit</button>
                    )}{" "}
                    <button className="btn btn-secondary" onClick={() => onDelete(r.id)}>Delete</button>
                  </td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>

      {showHistory && (
        <table className="data" style={{ marginTop: 12 }}>
          <thead><tr><th>When</th><th>Change</th><th>Entry</th><th>Undone</th></tr></thead>
          <tbody>
            {history.map((h) => (
              <tr key={h.id}>
                <td className="subtle">{h.at}</td>
                <td>{h.action}</td>
                <td>{h.entity_id ?? "—"}</td>
                <td>{h.undone ? "yes" : "no"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <form onSubmit={onAdd} style={{ marginTop: 16 }}>
        <h3 style={{ margin: "0 0 8px" }}>Add entry</h3>
        <div className="form-grid">
          <label className="field">
            Entry type
            <select value={type} onChange={(e) => setType(e.target.value as LedgerType)}>
              {TYPES.map((t) => (
                <option key={t} value={t}>{LABELS[t]}</option>
              ))}
            </select>
          </label>
          <label className="field">
            Entry date
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
          </label>
          <label className="field">
            Account
            <select value={accountId ?? ""} onChange={(e) => setAccountId(Number(e.target.value))}>
              {accounts.map((a) => (
                <option key={a.id} value={a.id}>{a.name}</option>
              ))}
            </select>
          </label>
          <label className="field">
            Currency
            <select value={currency} onChange={(e) => setCurrency(e.target.value as "CAD" | "USD")}>
              <option value="CAD">CAD</option>
              <option value="USD">USD</option>
            </select>
          </label>
          {currency !== "CAD" && (
            <label className="field">
              FX rate to CAD
              <span className="hint">The rate you used that day. It is stored with this entry and not changed later.</span>
              <input type="number" min="0" step="any" value={fxRate} onChange={(e) => setFxRate(e.target.value)} required />
            </label>
          )}
          {needs.includes("symbol") && (
            <label className="field">
              Entry symbol
              <input value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder="AAPL" required />
            </label>
          )}
          {needs.includes("quantity") && (
            <label className="field">
              Entry quantity
              <input type="number" min="0" step="any" value={quantity} onChange={(e) => setQuantity(e.target.value)} required />
            </label>
          )}
          {needs.includes("price") && (
            <label className="field">
              Entry price
              <input type="number" min="0" step="any" value={price} onChange={(e) => setPrice(e.target.value)} required />
            </label>
          )}
          {needs.includes("fee") && (
            <label className="field">
              Entry fee
              <input type="number" min="0" step="any" value={fee} onChange={(e) => setFee(e.target.value)} />
            </label>
          )}
          {needs.includes("amount") && (
            <label className="field">
              Entry amount
              <input type="number" min="0" step="any" value={amount} onChange={(e) => setAmount(e.target.value)} required />
            </label>
          )}
          {needs.includes("ratio") && (
            <label className="field">
              Split ratio
              <input type="number" min="0" step="any" value={ratio} onChange={(e) => setRatio(e.target.value)} required />
            </label>
          )}
          {needs.includes("currency2") && (
            <label className="field">
              Convert to
              <select value={currency2} onChange={(e) => setCurrency2(e.target.value as "CAD" | "USD")}>
                <option value="CAD">CAD</option>
                <option value="USD">USD</option>
              </select>
            </label>
          )}
          {needs.includes("amount2") && (
            <label className="field">
              Converted amount
              <input type="number" min="0" step="any" value={amount2} onChange={(e) => setAmount2(e.target.value)} required />
            </label>
          )}
        </div>
        <div style={{ marginTop: 12 }}>
          <button className="btn" type="submit">Add entry</button>
        </div>
      </form>
    </div>
  );
}
