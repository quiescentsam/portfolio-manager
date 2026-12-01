import { useEffect, useState } from "react";
import { api } from "./api";
import { CreatePortfolioForm } from "./CreatePortfolioForm";
import { PortfolioDetail } from "./PortfolioDetail";
import { PortfolioList } from "./PortfolioList";
import { StrategiesView } from "./StrategiesView";
import { TriggersView } from "./TriggersView";
import { Watchlist } from "./Watchlist";
import { money, percent } from "./format";
import type { PortfolioSummary } from "./types";

type View =
  | { kind: "list" }
  | { kind: "create" }
  | { kind: "detail"; id: number }
  | { kind: "strategies" }
  | { kind: "triggers" }
  | { kind: "watchlist" };

export function App() {
  const [view, setView] = useState<View>({ kind: "list" });
  const [portfolios, setPortfolios] = useState<PortfolioSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      setPortfolios(await api.listPortfolios());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load portfolios");
    }
  }

  useEffect(() => {
    let active = true;
    api
      .listPortfolios()
      .then((list) => {
        if (active) {
          setPortfolios(list);
          setError(null);
        }
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof Error ? e.message : "Could not load portfolios");
      });
    return () => {
      active = false;
    };
  }, []);

  const combinedTotal = portfolios.reduce((sum, p) => sum + p.total_value, 0);
  const combinedStart = portfolios.reduce((sum, p) => sum + p.starting_cash, 0);
  const combinedReturn = combinedStart > 0 ? (combinedTotal / combinedStart - 1) * 100 : 0;

  const open = (id: number) => setView({ kind: "detail", id });

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
            <button className="brand" onClick={() => setView({ kind: "list" })}>
              Portfolio <span>Manager</span>
            </button>
            <nav aria-label="Primary" style={{ display: "flex", gap: 16 }}>
              <button className="btn btn-ghost" onClick={() => setView({ kind: "list" })}>Home</button>
              <button className="btn btn-ghost" onClick={() => setView({ kind: "strategies" })}>Strategies</button>
              <button className="btn btn-ghost" onClick={() => setView({ kind: "triggers" })}>Triggers</button>
              <button className="btn btn-ghost" onClick={() => setView({ kind: "watchlist" })}>Watchlist</button>
            </nav>
          </div>
          <span className="subtle">Stocks only</span>
        </div>
      </header>

      <main className="container">
        {error && <div className="alert alert-error" role="alert">{error}</div>}

        {view.kind === "list" && (
          <>
            <div className="page-head">
              <div>
                <h1>Portfolios</h1>
                <div className="subtle">Snapshot of all portfolios, with the combined total</div>
              </div>
              <button className="btn" onClick={() => setView({ kind: "create" })}>
                New portfolio
              </button>
            </div>
            <div className="kpis" aria-label="Combined">
              <div className="card kpi">
                <div className="label">Combined total</div>
                <div className="value">{money(combinedTotal)}</div>
              </div>
              <div className="card kpi">
                <div className="label">Combined return</div>
                <div className={`value ${combinedReturn >= 0 ? "pos" : "neg"}`}>{percent(combinedReturn)}</div>
              </div>
              <div className="card kpi">
                <div className="label">Portfolios</div>
                <div className="value">{portfolios.length}</div>
              </div>
            </div>
            <div className="card">
              <PortfolioList portfolios={portfolios} onOpen={open} />
            </div>
          </>
        )}

        {view.kind === "create" && (
          <div className="card" style={{ maxWidth: 760 }}>
            <h1 style={{ fontSize: 22, margin: "0 0 4px" }}>New portfolio</h1>
            <div className="subtle" style={{ marginBottom: 20 }}>
              Simulations run a decision service automatically. Real holdings are trades you record yourself.
            </div>
            <CreatePortfolioForm
              onCancel={() => setView({ kind: "list" })}
              onCreated={() => {
                setView({ kind: "list" });
                refresh();
              }}
            />
          </div>
        )}

        {view.kind === "detail" && (
          <PortfolioDetail
            portfolioId={view.id}
            onOpen={(id) => {
              open(id);
              refresh();
            }}
            onBack={() => {
              setView({ kind: "list" });
              refresh();
            }}
          />
        )}

        {view.kind === "strategies" && <StrategiesView portfolios={portfolios} />}

        {view.kind === "triggers" && (
          <TriggersView portfolios={portfolios} onOpen={open} onChanged={refresh} />
        )}

        {view.kind === "watchlist" && <Watchlist />}
      </main>
    </>
  );
}
