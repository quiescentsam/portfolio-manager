import { useEffect, useState } from "react";
import { api } from "./api";
import { CreatePortfolioForm } from "./CreatePortfolioForm";
import { PortfolioDetail } from "./PortfolioDetail";
import { PortfolioList } from "./PortfolioList";
import { Watchlist } from "./Watchlist";
import type { PortfolioSummary } from "./types";

type View =
  | { kind: "list" }
  | { kind: "create" }
  | { kind: "detail"; id: number }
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

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
            <button className="brand" onClick={() => setView({ kind: "list" })}>
              Portfolio <span>Manager</span>
            </button>
            <nav style={{ display: "flex", gap: 16 }}>
              <button className="btn btn-ghost" onClick={() => setView({ kind: "list" })}>Portfolios</button>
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
                <div className="subtle">Snapshot of simulation and real stock portfolios</div>
              </div>
              <button className="btn" onClick={() => setView({ kind: "create" })}>
                New portfolio
              </button>
            </div>
            <div className="card">
              <PortfolioList portfolios={portfolios} onOpen={(id) => setView({ kind: "detail", id })} />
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
            onBack={() => {
              setView({ kind: "list" });
              refresh();
            }}
          />
        )}

        {view.kind === "watchlist" && <Watchlist />}
      </main>
    </>
  );
}
