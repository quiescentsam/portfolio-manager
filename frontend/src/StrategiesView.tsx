import { useEffect, useState } from "react";
import { api } from "./api";
import type { PortfolioSummary, StrategyInfo } from "./types";

interface Props {
  portfolios: PortfolioSummary[];
}

export function StrategiesView({ portfolios }: Props) {
  const [strategies, setStrategies] = useState<StrategyInfo[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api
      .listStrategies()
      .then((s) => {
        if (active) setStrategies(s);
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load strategies");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Strategies</h1>
          <div className="subtle">Named settings. Each portfolio uses one. The app does not generate signals from them.</div>
        </div>
      </div>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <div className="card">
        <table className="data">
          <thead>
            <tr>
              <th>Strategy</th>
              <th className="num">Position size</th>
              <th>Universe</th>
              <th>Used by</th>
            </tr>
          </thead>
          <tbody>
            {strategies.map((s) => {
              const users = portfolios.filter((p) => p.strategy === s.name).map((p) => p.name);
              return (
                <tr key={s.name}>
                  <td>
                    <strong>{s.name}</strong>
                    <div className="subtle">{s.description}</div>
                  </td>
                  <td className="num">{s.position_pct > 0 ? `${(s.position_pct * 100).toFixed(0)}%` : "n/a"}</td>
                  <td>{s.universe.join(", ") || "—"}</td>
                  <td>{users.join(", ") || "None"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
