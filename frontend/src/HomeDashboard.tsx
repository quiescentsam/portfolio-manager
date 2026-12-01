import { useEffect, useState } from "react";
import { api } from "./api";
import { HomeChart } from "./HomeChart";
import { moneyCcy } from "./format";
import { allocationByCountry, allocationByCurrency, combineSnapshots, recentActivity, type Point } from "./logic";
import type { PortfolioDetail, PortfolioSummary } from "./types";

/** Home below the summary: combined chart, allocation, recent activity and signals. One fetch per portfolio. */
export function HomeDashboard({ portfolios }: { portfolios: PortfolioSummary[] }) {
  const [details, setDetails] = useState<PortfolioDetail[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all(portfolios.map((p) => api.getPortfolio(p.id)))
      .then((list) => {
        if (active) setDetails(list);
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load portfolio details");
      });
    return () => {
      active = false;
    };
  }, [portfolios]);

  const points: Point[] = combineSnapshots(
    details.map((d) => ({ start: d.start_date, snapshots: d.snapshots.map((s) => ({ date: s.date, total: s.total_value })) })),
  );
  const holdings = details.flatMap((d) => d.holdings);
  const byCurrency = allocationByCurrency(holdings);
  const byCountry = allocationByCountry(holdings);
  const cashCad = details.reduce((sum, d) => sum + d.cash, 0); // all portfolios hold CAD cash today
  const activity = recentActivity(
    details.map((d) => ({ portfolio: d.name, trades: d.trades })),
    8,
  );

  return (
    <>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <HomeChart points={points} />

      <div className="grid section">
        <section className="card">
          <h2>Allocation</h2>
          <div className="subtle" style={{ marginBottom: 8 }}>
            Values stay in their own currency. CAD and USD are not added together until FX rates are available (Phase 3).
          </div>
          <table className="data">
            <thead>
              <tr>
                <th>Currency</th>
                <th className="num">Holdings value</th>
              </tr>
            </thead>
            <tbody>
              {byCurrency.map((g) => (
                <tr key={g.label}>
                  <td>{g.label}</td>
                  <td className="num">{moneyCcy(g.value, g.label)}</td>
                </tr>
              ))}
              <tr>
                <td>Cash (all portfolios, CAD)</td>
                <td className="num">{moneyCcy(cashCad, "CAD")}</td>
              </tr>
            </tbody>
          </table>
          <table className="data" style={{ marginTop: 12 }}>
            <thead>
              <tr>
                <th>Country of listing</th>
                <th className="num">Holdings value</th>
              </tr>
            </thead>
            <tbody>
              {byCountry.map((g) => (
                <tr key={g.label}>
                  <td>{g.label}</td>
                  <td className="num">{g.value.toLocaleString("en-CA", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} (native)</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <aside>
          <section className="card">
            <h2>Recent activity</h2>
            {activity.length === 0 ? (
              <div className="subtle">No trades recorded yet.</div>
            ) : (
              <table className="data">
                <tbody>
                  {activity.map((a, i) => (
                    <tr key={`${a.portfolio}-${a.date}-${a.symbol}-${i}`}>
                      <td className="subtle">{a.date}</td>
                      <td>{a.portfolio}</td>
                      <td>
                        <span className={`decision decision-${a.side}`}>{a.side}</span> {a.symbol}
                      </td>
                      <td className="num">{a.quantity} @ {a.price}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
          <section className="card section">
            <h2>Signals</h2>
            <div className="alert alert-info">Decision service not configured. No signals are shown.</div>
          </section>
        </aside>
      </div>
    </>
  );
}
