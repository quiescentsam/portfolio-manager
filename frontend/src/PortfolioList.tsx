import type { PortfolioSummary } from "./types";
import { money, percent } from "./format";
import { kindTag } from "./logic";

interface Props {
  portfolios: PortfolioSummary[];
  onOpen: (id: number) => void;
}

export function PortfolioList({ portfolios, onOpen }: Props) {
  if (portfolios.length === 0) {
    return <div className="empty">No portfolios yet. Create one to start a simulation.</div>;
  }
  return (
    <table className="data">
      <thead>
        <tr>
          <th>Name</th>
          <th>Strategy</th>
          <th>Trigger</th>
          <th>Status</th>
          <th>Period</th>
          <th className="num">Starting cash</th>
          <th className="num">Total value</th>
          <th className="num">Return</th>
          <th className="num">Holdings</th>
        </tr>
      </thead>
      <tbody>
        {portfolios.map((p) => (
          <tr key={p.id} className="clickable" onClick={() => onOpen(p.id)}>
            <td>
              <strong>{p.name}</strong>
              <span className={kindTag(p.kind).className}>{kindTag(p.kind).text}</span>
              {p.demo && <span className="tag tag-manual">Sample</span>}
              {p.parent_id !== null && <div className="subtle">Copy of an earlier portfolio</div>}
              {p.last_error && <div className="subtle" style={{ color: "#b42318" }}>Error: {p.last_error}</div>}
            </td>
            <td>{p.strategy}</td>
            <td className="subtle">{p.trigger_label}</td>
            <td>
              <span className={`pill pill-${p.status}`}>{p.status}</span>
            </td>
            <td className="subtle">
              {p.start_date} → {p.end_date ?? "open"}
            </td>
            <td className="num">{money(p.starting_cash)}</td>
            <td className="num">{money(p.total_value)}</td>
            <td className={`num ${p.return_pct >= 0 ? "pos" : "neg"}`}>{percent(p.return_pct)}</td>
            <td className="num">{p.holdings_count}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
