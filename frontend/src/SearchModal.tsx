import { useState } from "react";
import { kindTag } from "./logic";
import type { PortfolioSummary } from "./types";

interface Props {
  portfolios: PortfolioSummary[];
  onOpenPortfolio: (id: number) => void;
  onOpenSecurity: (symbol: string) => void;
  onClose: () => void;
}

const TICKER = /^[A-Z]{1,5}(\.[A-Z]{1,2})?$/;

/** Search portfolios by name, or open a stock by ticker. Securities search comes with a provider (Phase 2d). */
export function SearchModal({ portfolios, onOpenPortfolio, onOpenSecurity, onClose }: Props) {
  const [query, setQuery] = useState("");
  const q = query.trim();
  const matches = portfolios.filter((p) => p.name.toLowerCase().includes(q.toLowerCase()));
  const ticker = q.toUpperCase();
  const canOpenTicker = TICKER.test(ticker);

  return (
    <>
      <div className="modal-back" onClick={onClose} />
      <div className="modal" role="dialog" aria-modal="true" aria-label="Search">
        <input
          autoFocus
          placeholder="Search portfolios, or type a ticker such as RY.TO"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Escape") onClose();
            if (e.key === "Enter") {
              if (matches[0]) onOpenPortfolio(matches[0].id);
              else if (canOpenTicker) onOpenSecurity(ticker);
            }
          }}
        />
        <div style={{ marginTop: 8 }}>
          {matches.map((p) => (
            <div key={p.id} className="row">
              <span><strong>{p.name}</strong> <span className={kindTag(p.kind).className}>{kindTag(p.kind).text}</span></span>
              <button className="btn btn-secondary" onClick={() => onOpenPortfolio(p.id)}>Open</button>
            </div>
          ))}
          {canOpenTicker && (
            <div className="row">
              <span>Stock <strong>{ticker}</strong></span>
              <button className="btn btn-secondary" onClick={() => onOpenSecurity(ticker)}>Open security</button>
            </div>
          )}
          {matches.length === 0 && !canOpenTicker && <div className="subtle">No match.</div>}
        </div>
        <div className="subtle" style={{ marginTop: 8 }}>Enter opens the first match. Esc closes.</div>
      </div>
    </>
  );
}
