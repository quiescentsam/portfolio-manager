import { useEffect, useState } from "react";
import { api } from "./api";
import { CreatePortfolioForm } from "./CreatePortfolioForm";
import { money, percent, setHidden } from "./format";
import { FxRates } from "./FxRates";
import { HomeDashboard } from "./HomeDashboard";
import { PortfolioDetail } from "./PortfolioDetail";
import { PortfolioList } from "./PortfolioList";
import { SearchModal } from "./SearchModal";
import { SettingsPage } from "./SettingsPage";
import { SecurityPage } from "./SecurityPage";
import { StrategiesView } from "./StrategiesView";
import { TradeDrawer, type TradeStart } from "./TradeDrawer";
import { TriggersView } from "./TriggersView";
import { Watchlist } from "./Watchlist";
import type { PortfolioSummary } from "./types";

type View =
  | { kind: "list" }
  | { kind: "create" }
  | { kind: "detail"; id: number }
  | { kind: "security"; symbol: string }
  | { kind: "strategies" }
  | { kind: "triggers" }
  | { kind: "watchlist" }
  | { kind: "settings" };

export function App() {
  const [view, setView] = useState<View>({ kind: "list" });
  const [portfolios, setPortfolios] = useState<PortfolioSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [focus, setFocus] = useState(false);
  const [hide, setHide] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [trade, setTrade] = useState<TradeStart | null>(null);
  const [dataVersion, setDataVersion] = useState(0); // bumped after a saved trade so open pages reload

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

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    document.body.classList.toggle("focus", focus);
  }, [focus]);


  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // Set during render so this render already masks amounts (an effect would run one render too late).
  setHidden(hide);

  const realPortfolios = portfolios.filter((p) => p.kind === "real");
  const combinedTotal = portfolios.reduce((sum, p) => sum + p.total_value, 0);
  const combinedStart = portfolios.reduce((sum, p) => sum + p.starting_cash, 0);
  const combinedReturn = combinedStart > 0 ? (combinedTotal / combinedStart - 1) * 100 : 0;

  const PLANNED: [string, string][] = [
  ["Activity", "Phase 3"],
  ["Performance", "Phase 5"],
  ["Compare", "Phase 5"],
  ["Allocation", "Phase 5"],
  ["Income", "Phase 5"],
  ["Reports", "Phase 5"],
  ["Alerts", "Phase 6"],
];

const open = (id: number) => setView({ kind: "detail", id });
  const openSecurity = (symbol: string) => {
    setSearchOpen(false);
    setView({ kind: "security", symbol });
  };

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Primary">
        <button className="brand" onClick={() => setView({ kind: "list" })}>
          Portfolio <span>Manager</span>
        </button>
        <nav className="side-nav">
          <button className={`side-link ${view.kind === "list" ? "on" : ""}`} onClick={() => setView({ kind: "list" })}>Home</button>
          <button className={`side-link ${view.kind === "strategies" ? "on" : ""}`} onClick={() => setView({ kind: "strategies" })}>Strategies</button>
          <button className={`side-link ${view.kind === "triggers" ? "on" : ""}`} onClick={() => setView({ kind: "triggers" })}>Triggers</button>
          <button className={`side-link ${view.kind === "watchlist" ? "on" : ""}`} onClick={() => setView({ kind: "watchlist" })}>Watchlist</button>
          <button className={`side-link ${view.kind === "settings" ? "on" : ""}`} onClick={() => setView({ kind: "settings" })}>Settings</button>
          <div className="side-group">Planned</div>
          {PLANNED.map(([label, phase]) => (
            <button key={label} className="side-link" disabled title={`Planned: ${phase}`}>
              {label}
            </button>
          ))}
        </nav>
      </aside>

      <div className="app-main">
        <header className="topbar">
          <div className="topbar-inner">
            <div className="toolbar">
              <button className="btn btn-secondary" onClick={() => setSearchOpen(true)}>Search ⌘K</button>
              <button className="btn btn-secondary" aria-pressed={focus} onClick={() => setFocus(!focus)}>
                {focus ? "Standard view" : "Focus view"}
              </button>
              <button className={`btn ${theme === "light" ? "btn-secondary on" : "btn-secondary"}`} aria-pressed={theme === "light"} onClick={() => setTheme("light")}>Light</button>
              <button className={`btn ${theme === "dark" ? "btn-secondary on" : "btn-secondary"}`} aria-pressed={theme === "dark"} onClick={() => setTheme("dark")}>Dark</button>
              <button className="btn btn-secondary" aria-pressed={hide} onClick={() => setHide(!hide)}>
                {hide ? "Show amounts" : "Hide amounts"}
              </button>
            </div>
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
            <div className="card section">
              <PortfolioList portfolios={portfolios} onOpen={open} />
            </div>
            {portfolios.length > 0 && <HomeDashboard portfolios={portfolios} />}
            <FxRates />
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
            key={`${view.id}-${dataVersion}`}
            portfolioId={view.id}
            onOpen={(id) => {
              open(id);
              refresh();
            }}
            onBack={() => {
              setView({ kind: "list" });
              refresh();
            }}
            onTrade={(side, symbol) => setTrade({ portfolioId: view.id, side, symbol: symbol || undefined })}
            onSecurity={openSecurity}
          />
        )}

        {view.kind === "security" && (
          <SecurityPage
            symbol={view.symbol}
            portfolios={portfolios}
            onBack={() => setView({ kind: "list" })}
            onOpenPortfolio={open}
            onTrade={(side, symbol) => setTrade({ side, symbol })}
          />
        )}

        {view.kind === "strategies" && <StrategiesView portfolios={portfolios} />}

        {view.kind === "triggers" && <TriggersView portfolios={portfolios} onOpen={open} onChanged={refresh} />}

        {view.kind === "watchlist" && <Watchlist />}

        {view.kind === "settings" && (
          <SettingsPage onSamplesChanged={() => { refresh(); }} />
        )}
      </main>
      </div>

      {searchOpen && (
        <SearchModal
          portfolios={portfolios}
          onOpenPortfolio={(id) => {
            setSearchOpen(false);
            open(id);
          }}
          onOpenSecurity={openSecurity}
          onClose={() => setSearchOpen(false)}
        />
      )}

      {trade && (
        <TradeDrawer
          portfolios={realPortfolios}
          start={trade}
          onClose={() => setTrade(null)}
          onSaved={() => {
            setTrade(null);
            setDataVersion((v) => v + 1);
            refresh();
          }}
        />
      )}
    </div>
  );
}
