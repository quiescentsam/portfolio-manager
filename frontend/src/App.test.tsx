import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "./App";
import { api } from "./api";
import type { PortfolioSummary, PortfolioDetail, StrategyInfo, WatchRow } from "./types";

const summary: PortfolioSummary = {
  id: 1,
  name: "Momentum A",
  kind: "simulation",
  strategy: "Momentum",
  trigger: { type: "daily", time: "16:30" },
  trigger_label: "Daily at 16:30, after close",
  parent_id: null,
  forked_on: null,
  changed: null,
  status: "active",
  starting_cash: 10000,
  start_date: "2026-01-01",
  end_date: "2026-01-10",
  current_date: "2026-01-02",
  total_value: 10500,
  return_pct: 5,
  holdings_count: 1,
  last_error: null,
};

const detail: PortfolioDetail = {
  ...summary,
  cash: 9000,
  position_pct: 0.1,
  universe: ["AAPL"],
  holdings: [
    { symbol: "AAPL", quantity: 20, avg_cost: 50, price: 55, value: 1100, unrealized_pnl: 100, realized_pnl: 0 },
  ],
  allocation: [
    { symbol: "AAPL", value: 1100, weight_pct: 10.5 },
    { symbol: "CASH", value: 9000, weight_pct: 89.5 },
  ],
  metrics: {
    return_pct: 5,
    cagr_pct: 12.3,
    max_drawdown_pct: -4.2,
    volatility_pct: 15.1,
    benchmark_return_pct: 3.4,
  },
  decisions: [{ date: "2026-01-02", symbol: "AAPL", decision: "BUY", reasoning: "Momentum" }],
  trades: [
    {
      date: "2026-01-02",
      symbol: "AAPL",
      side: "BUY",
      quantity: 20,
      price: 50,
      amount: 1000,
      fee: 0,
      realized_pnl: 0,
      source: "simulation",
      reason: "Momentum",
    },
  ],
  snapshots: [{ date: "2026-01-02", cash: 9000, holdings_value: 1500, total_value: 10500 }],
};

const strategies: StrategyInfo[] = [
  { name: "Momentum", description: "Simulated.", position_pct: 0.1, universe: ["AAPL"] },
  { name: "Index core", description: "Real holdings.", position_pct: 0, universe: ["VFV.TO"] },
  { name: "Manual", description: "No preset settings.", position_pct: 0.1, universe: [] },
];

beforeEach(() => {
  vi.restoreAllMocks();
  vi.spyOn(api, "listPortfolios").mockResolvedValue([summary]);
  vi.spyOn(api, "listStrategies").mockResolvedValue(strategies);
  vi.spyOn(api, "getFamily").mockResolvedValue([summary]);
  vi.spyOn(api, "listFxRates").mockResolvedValue([]);
});

describe("portfolio list", () => {
  it("shows a snapshot row for each portfolio with value and return", async () => {
    render(<App />);
    const row = await screen.findByRole("row", { name: /Momentum A/ });
    expect(within(row).getByText("10,500.00")).toBeInTheDocument();
    expect(within(row).getByText("5.00%")).toBeInTheDocument();
  });

  it("opens a portfolio's detail when its row is clicked", async () => {
    vi.spyOn(api, "getPortfolio").mockResolvedValue(detail);
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));

    await waitFor(() => expect(screen.getByRole("heading", { name: "Momentum A" })).toBeInTheDocument());
    expect(screen.getAllByText("AAPL").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Momentum").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: /back/i })).toBeInTheDocument();
  });
});

describe("portfolio detail", () => {
  it("shows performance metrics and benchmark comparison", async () => {
    vi.spyOn(api, "getPortfolio").mockResolvedValue(detail);
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));

    await screen.findByRole("heading", { name: "Momentum A" });
    expect(screen.getByText("CAGR")).toBeInTheDocument();
    expect(screen.getByText("12.30%")).toBeInTheDocument();
    expect(screen.getByText("Max drawdown")).toBeInTheDocument();
    expect(screen.getByText("-4.20%")).toBeInTheDocument();
    expect(screen.getByText("S&P 500 return")).toBeInTheDocument();
    expect(screen.getByText("3.40%")).toBeInTheDocument();
  });

  it("shows the allocation table including cash", async () => {
    vi.spyOn(api, "getPortfolio").mockResolvedValue(detail);
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));

    await screen.findByRole("heading", { name: "Momentum A" });
    expect(screen.getByText("89.50%")).toBeInTheDocument();
    expect(screen.getByText("CASH")).toBeInTheDocument();
  });

  it("records a manual trade on a real portfolio", async () => {
    const real: PortfolioDetail = { ...detail, kind: "real", end_date: null, holdings: [], allocation: [], trades: [], decisions: [], snapshots: [] };
    vi.spyOn(api, "getPortfolio").mockResolvedValue(real);
    vi.spyOn(api, "listPortfolios").mockResolvedValue([{ ...summary, kind: "real" }]);
    const addTrade = vi.spyOn(api, "addTrade").mockResolvedValue({ id: 1, symbol: "MSFT", side: "BUY", quantity: 5, price: 100 });
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });
    await userEvent.click(screen.getByRole("button", { name: /^buy$/i }));

    await userEvent.selectOptions(await screen.findByLabelText(/side/i), "BUY");
    await userEvent.type(screen.getByLabelText(/symbol/i), "msft");
    await userEvent.type(screen.getByLabelText(/quantity/i), "5");
    await userEvent.type(screen.getByLabelText(/^price/i), "100");
    await userEvent.clear(screen.getByLabelText(/^date$/i));
    await userEvent.type(screen.getByLabelText(/^date$/i), "2026-01-02");
    await userEvent.click(screen.getByRole("button", { name: /add trade/i }));

    await waitFor(() => expect(addTrade).toHaveBeenCalledTimes(1));
    expect(addTrade.mock.calls[0][1]).toMatchObject({ side: "BUY", symbol: "MSFT", quantity: 5, price: 100, fee: 0 });
  });

  it("does not show the trade form on simulation portfolios", async () => {
    vi.spyOn(api, "getPortfolio").mockResolvedValue(detail);
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });
    expect(screen.queryByRole("button", { name: /add trade/i })).toBeNull();
  });
});

describe("watchlist", () => {
  it("shows each watched stock with its decision and reasoning", async () => {
    const rows: WatchRow[] = [{ symbol: "MSFT", decision: "SELL", reasoning: "Overvalued", error: null }];
    vi.spyOn(api, "listWatchlist").mockResolvedValue(rows);
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: /watchlist/i }));

    expect(await screen.findByText("MSFT")).toBeInTheDocument();
    expect(screen.getByText("Overvalued")).toBeInTheDocument();
    expect(screen.getByText("SELL")).toBeInTheDocument();
  });
});

describe("create portfolio", () => {
  it("posts the form values and reloads the list", async () => {
    vi.spyOn(api, "listPortfolios").mockResolvedValue([]);
    const create = vi.spyOn(api, "createPortfolio").mockResolvedValue(summary);
    render(<App />);

    await userEvent.click(await screen.findByRole("button", { name: /new portfolio/i }));
    await userEvent.type(screen.getByLabelText(/name/i), "Momentum A");
    await userEvent.type(screen.getByLabelText(/starting cash/i), "10000");
    await userEvent.type(screen.getByLabelText(/start date/i), "2026-01-01");
    await userEvent.type(screen.getByLabelText(/end date/i), "2026-01-10");
    await userEvent.type(screen.getByLabelText(/universe/i), "AAPL, MSFT");
    await userEvent.click(screen.getByRole("button", { name: /create/i }));

    await waitFor(() => expect(create).toHaveBeenCalledTimes(1));
    expect(create.mock.calls[0][0]).toMatchObject({
      name: "Momentum A",
      kind: "simulation",
      starting_cash: 10000,
      universe: ["AAPL", "MSFT"],
    });
  });

  it("hides the end date for real holdings", async () => {
    vi.spyOn(api, "listPortfolios").mockResolvedValue([]);
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: /new portfolio/i }));
    await userEvent.selectOptions(screen.getByLabelText(/kind/i), "real");
    expect(screen.queryByLabelText(/end date/i)).toBeNull();
  });
});

describe("strategy and trigger changes create copies", () => {
  it("saving a new strategy creates a copy and does not edit the original", async () => {
    vi.spyOn(api, "getPortfolio").mockResolvedValue(detail);
    const copy = { ...summary, id: 2, name: "Momentum A (copy)", strategy: "Index core", parent_id: 1 };
    const createCopy = vi.spyOn(api, "createCopy").mockResolvedValue(copy);
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });

    await userEvent.selectOptions(screen.getByLabelText(/change strategy/i), "Index core");
    await userEvent.click(screen.getByRole("button", { name: /save strategy as copy/i }));

    await waitFor(() => expect(createCopy).toHaveBeenCalledTimes(1));
    expect(createCopy.mock.calls[0]).toEqual([1, { strategy: "Index core" }]);
  });

  it("shows the lineage banner on a copy", async () => {
    const copyDetail: PortfolioDetail = {
      ...detail,
      id: 2,
      name: "Momentum A (copy)",
      parent_id: 1,
      forked_on: "2026-12-01",
      changed: "strategy Momentum → Index core",
    };
    vi.spyOn(api, "getPortfolio").mockResolvedValue(copyDetail);
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    expect(await screen.findByText(/Copy made 2026-12-01 to change strategy Momentum → Index core/)).toBeInTheDocument();
  });

  it("the Triggers view creates a copy with the chosen trigger", async () => {
    const createCopy = vi
      .spyOn(api, "createCopy")
      .mockResolvedValue({ ...summary, id: 3, name: "Momentum A (copy)", parent_id: 1 });
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: /^triggers$/i }));
    await userEvent.selectOptions(screen.getByLabelText(/apply to portfolio/i), "1");
    await userEvent.selectOptions(screen.getByLabelText(/trigger type/i), "weekly");
    await userEvent.click(screen.getByRole("button", { name: /save trigger as copy/i }));

    await waitFor(() => expect(createCopy).toHaveBeenCalledTimes(1));
    expect(createCopy.mock.calls[0][1]).toEqual({ trigger: { type: "weekly", day: "Fri", time: "16:30" } });
  });

  it("the create form offers strategies and a trigger", async () => {
    vi.spyOn(api, "listPortfolios").mockResolvedValue([]);
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: /new portfolio/i }));
    const strategy = await screen.findByLabelText(/^strategy$/i);
    expect(strategy).toBeInTheDocument();
    expect(screen.getByLabelText(/trigger type/i)).toBeInTheDocument();
  });
});


describe("prototype features in the app", () => {
  const realSummary = { ...summary, kind: "real" as const };
  const realDetail: PortfolioDetail = {
    ...detail,
    kind: "real",
    end_date: null,
    holdings: [{ symbol: "AAPL", quantity: 5, avg_cost: 50, price: 55, value: 275, unrealized_pnl: 25, realized_pnl: 0 }],
  };

  it("dark theme and hide amounts switch on and mask money", async () => {
    render(<App />);
    await screen.findByRole("row", { name: /Momentum A/ });
    await userEvent.click(screen.getByRole("button", { name: "Dark" }));
    expect(document.documentElement.dataset.theme).toBe("dark");

    await userEvent.click(screen.getByRole("button", { name: "Hide amounts" }));
    expect(screen.getByText("Combined total").parentElement).toHaveTextContent("•••");
    await userEvent.click(screen.getByRole("button", { name: "Show amounts" }));
    expect(screen.getByText("Combined total").parentElement).toHaveTextContent("10,500.00");
    await userEvent.click(screen.getByRole("button", { name: "Light" }));
  });

  it("Ctrl+K opens search and Enter opens the matching portfolio", async () => {
    vi.spyOn(api, "getPortfolio").mockResolvedValue(detail);
    render(<App />);
    await screen.findByRole("row", { name: /Momentum A/ });
    await userEvent.keyboard("{Control>}k{/Control}");
    const search = await screen.findByRole("dialog", { name: /search/i });
    await userEvent.type(within(search).getByRole("textbox"), "Momentum{Enter}");
    expect(await screen.findByRole("heading", { name: "Momentum A" })).toBeInTheDocument();
  });

  it("a ticker opens the security page, which says plainly when there is no price data", async () => {
    vi.spyOn(api, "getSecurityPrices").mockResolvedValue({
      symbol: "RY.TO",
      available: false,
      points: [],
      candles_available: false,
      bars: [],
      message: "No price data for RY.TO. Add data/prices/RY.TO.csv, or connect a price provider (Phase 2e).",
    });
    vi.spyOn(api, "getPortfolio").mockResolvedValue(detail);
    render(<App />);
    await screen.findByRole("row", { name: /Momentum A/ });
    await userEvent.keyboard("{Control>}k{/Control}");
    const search = await screen.findByRole("dialog", { name: /search/i });
    await userEvent.type(within(search).getByRole("textbox"), "RY.TO{Enter}");
    expect(await screen.findByText(/No price data for RY.TO/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Alert" })).toBeDisabled();
  });

  it("the Sell drawer refuses more than is held and keeps Add trade disabled", async () => {
    vi.spyOn(api, "listPortfolios").mockResolvedValue([realSummary]);
    vi.spyOn(api, "getPortfolio").mockResolvedValue(realDetail);
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });
    await userEvent.click(screen.getAllByRole("button", { name: /^sell$/i })[0]);
    await userEvent.type(await screen.findByLabelText(/symbol/i), "AAPL");
    await userEvent.type(screen.getByLabelText(/quantity/i), "10");
    await userEvent.type(screen.getByLabelText(/^price/i), "60");
    expect(await screen.findByText(/cannot sell 10/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /add trade/i })).toBeDisabled();
  });
});

describe("Home panels and holdings table", () => {
  const holdings = [
    { symbol: "AAPL", quantity: 120, avg_cost: 198, price: 285, value: 34200, unrealized_pnl: 10440, realized_pnl: 0 },
    { symbol: "RY.TO", quantity: 280, avg_cost: 162, price: 187, value: 52360, unrealized_pnl: 6860, realized_pnl: 0 },
  ];
  const withHoldings: PortfolioDetail = { ...detail, holdings };

  it("Home shows allocation by currency, recent activity and the signals state", async () => {
    vi.spyOn(api, "getPortfolio").mockResolvedValue({
      ...withHoldings,
      trades: [{ date: "2026-11-28", symbol: "AAPL", side: "BUY", quantity: 10, price: 281.9, amount: 2819, fee: 0, realized_pnl: 0, source: "manual", reason: "" }],
    });
    render(<App />);
    expect(await screen.findByText("Allocation")).toBeInTheDocument();
    expect(screen.getByText("Recent activity")).toBeInTheDocument();
    expect(await screen.findByText("2026-11-28")).toBeInTheDocument();
    expect(screen.getByText(/Decision service not configured/)).toBeInTheDocument();
    expect(screen.getByText(/not added together until FX rates/)).toBeInTheDocument();
  });

  it("holdings can be grouped by currency and sorted by a column", async () => {
    vi.spyOn(api, "getPortfolio").mockResolvedValue(withHoldings);
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });

    await userEvent.selectOptions(screen.getByLabelText(/group by/i), "currency");
    expect(screen.getByText("CAD", { selector: "strong" })).toBeInTheDocument();
    expect(screen.getByText("USD", { selector: "strong" })).toBeInTheDocument();

    // Groups are ordered by currency, so check the sort without grouping.
    await userEvent.selectOptions(screen.getByLabelText(/group by/i), "none");
    // Numeric columns sort descending on the first click (largest first), ascending on the second.
    await userEvent.click(screen.getByRole("button", { name: /^quantity/i }));
    let rows = screen.getAllByRole("row").filter((r) => /AAPL|RY\.TO/.test(r.textContent ?? ""));
    expect(rows[0]).toHaveTextContent("RY.TO");
    await userEvent.click(screen.getByRole("button", { name: /^quantity/i }));
    rows = screen.getAllByRole("row").filter((r) => /AAPL|RY\.TO/.test(r.textContent ?? ""));
    expect(rows[0]).toHaveTextContent("AAPL");
  });
});

describe("sidebar and currency view", () => {
  it("planned sidebar items are disabled and say which phase", async () => {
    render(<App />);
    await screen.findByRole("row", { name: /Momentum A/ });
    expect(screen.getByRole("button", { name: "Activity" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Activity" })).toHaveAttribute("title", "Planned: Phase 3");
  });

  it("currency view shows native subtotals and asks for FX when converting", async () => {
    vi.spyOn(api, "getPortfolio").mockResolvedValue({
      ...detail,
      holdings: [
        { symbol: "RY.TO", quantity: 2, avg_cost: 100, price: 110, value: 220, unrealized_pnl: 20, realized_pnl: 0 },
        { symbol: "AAPL", quantity: 1, avg_cost: 100, price: 105, value: 105, unrealized_pnl: 5, realized_pnl: 0 },
      ],
      cash: 50,
    });
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });
    await userEvent.selectOptions(screen.getByLabelText(/show in/i), "Native");
    expect(screen.getByText(/CAD holdings: 220\.00 CAD/)).toBeInTheDocument();
    expect(screen.getByText(/USD holdings: 105\.00 USD/)).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText(/show in/i), "CAD");
    expect(screen.getByText(/needs an FX rate/)).toBeInTheDocument();
  });
});

describe("ledger: transactions on a real portfolio", () => {
  const realSummary = { ...summary, kind: "real" as const };
  const realDetail: PortfolioDetail = { ...detail, kind: "real", end_date: null, holdings: [], trades: [], snapshots: [] };
  const opening = {
    id: 1, type: "opening_balance" as const, date: "2026-01-01", account_id: 1, to_account_id: null, symbol: null,
    currency: "CAD" as const, quantity: null, price: null, fee: 0, amount: 1000, amount2: null, currency2: null,
    ratio: null, notes: null, revision: 1, fx_rate: null,
  };

  beforeEach(() => {
    vi.spyOn(api, "listPortfolios").mockResolvedValue([realSummary]);
    vi.spyOn(api, "getPortfolio").mockResolvedValue(realDetail);
    vi.spyOn(api, "listAccounts").mockResolvedValue([{ id: 1, name: "Main", type: "non-registered", institution: null, base_currency: "CAD" }]);
    vi.spyOn(api, "history").mockResolvedValue([]);
  });

  it("lists the opening balance from the ledger", async () => {
    vi.spyOn(api, "listTransactions").mockResolvedValue([opening]);
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });
    expect(await screen.findByRole("cell", { name: "Opening balance" })).toBeInTheDocument();
  });

  it("adds a fee entry through the ledger", async () => {
    vi.spyOn(api, "listTransactions").mockResolvedValue([opening]);
    const add = vi.spyOn(api, "addTransaction").mockResolvedValue({ ...opening, id: 2, type: "fee", amount: 30 });
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });
    await userEvent.selectOptions(await screen.findByLabelText(/^entry type$/i), "fee");
    await userEvent.clear(screen.getByLabelText(/^entry date$/i));
    await userEvent.type(screen.getByLabelText(/^entry date$/i), "2026-01-03");
    await userEvent.type(screen.getByLabelText(/^entry amount$/i), "30");
    await userEvent.click(screen.getByRole("button", { name: /add entry/i }));
    await waitFor(() => expect(add).toHaveBeenCalledTimes(1));
    expect(add.mock.calls[0][1]).toMatchObject({ type: "fee", amount: 30, account_id: 1 });
  });

  it("undo calls the ledger undo for this portfolio", async () => {
    vi.spyOn(api, "listTransactions").mockResolvedValue([opening]);
    const undo = vi.spyOn(api, "undoLast").mockResolvedValue({ undone_entry: 1, action: "add" });
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });
    await userEvent.click(await screen.findByRole("button", { name: /undo last change/i }));
    await waitFor(() => expect(undo).toHaveBeenCalledWith(1));
  });
});

describe("FX: rates on entries and on Home", () => {
  it("a USD ledger entry asks for the FX rate to CAD", async () => {
    const realSummary = { ...summary, kind: "real" as const };
    vi.spyOn(api, "listPortfolios").mockResolvedValue([realSummary]);
    vi.spyOn(api, "getPortfolio").mockResolvedValue({ ...detail, kind: "real", end_date: null, holdings: [], trades: [], snapshots: [] });
    vi.spyOn(api, "listTransactions").mockResolvedValue([]);
    vi.spyOn(api, "listAccounts").mockResolvedValue([{ id: 1, name: "Main", type: "non-registered", institution: null, base_currency: "CAD" }]);
    vi.spyOn(api, "history").mockResolvedValue([]);
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });
    expect(screen.queryByLabelText(/fx rate to cad/i)).toBeNull();
    await userEvent.selectOptions(await screen.findByLabelText(/^currency$/i), "USD");
    expect(screen.getByLabelText(/fx rate to cad/i)).toBeInTheDocument();
  });

  it("saving a USD/CAD rate on Home sends it to the store", async () => {
    vi.spyOn(api, "listPortfolios").mockResolvedValue([]);
    const add = vi.spyOn(api, "addFxRate").mockResolvedValue({ pair: "USDCAD", date: "2026-01-02", rate: 1.36, source: "manual" });
    render(<App />);
    const rate = await screen.findByLabelText(/cad per 1 usd/i);
    await userEvent.type(rate, "1.36");
    await userEvent.click(screen.getByRole("button", { name: /save rate/i }));
    await waitFor(() => expect(add).toHaveBeenCalledTimes(1));
    expect(add.mock.calls[0][0]).toMatchObject({ pair: "USDCAD", rate: 1.36, source: "manual" });
  });
});

describe("portfolio page: cash per currency and gain split", () => {
  it("shows USD cash next to CAD and the price and currency effects of a sale", async () => {
    vi.spyOn(api, "listPortfolios").mockResolvedValue([{ ...summary, kind: "real" as const }]);
    vi.spyOn(api, "getPortfolio").mockResolvedValue({
      ...detail,
      kind: "real",
      end_date: null,
      holdings: [],
      cash_by_currency: { CAD: 0.01, USD: 1200 },
      trades: [
        {
          date: "2026-02-01", symbol: "AAPL", side: "SELL", quantity: 10, price: 120, amount: 1200, fee: 0,
          realized_pnl: 200, source: "manual", reason: "", currency: "USD", realized_cad: 380,
          price_effect_cad: 280, fx_effect_cad: 100,
        },
      ],
    });
    render(<App />);
    await userEvent.click(await screen.findByRole("row", { name: /Momentum A/ }));
    await screen.findByRole("heading", { name: "Momentum A" });
    expect(screen.getByText(/1,200\.00 USD/)).toBeInTheDocument();
    expect(screen.getByText("380.00 CAD")).toBeInTheDocument();
    expect(screen.getByText("280.00 CAD")).toBeInTheDocument();
    expect(screen.getByText("100.00 CAD")).toBeInTheDocument();
  });
});

describe("settings page", () => {
  const settings = {
    benchmark: "^GSPC",
    base_currency: "CAD" as const,
    editable: ["benchmark", "base_currency"],
    demo_mode: false,
    scheduler_enabled: true,
    scheduler_interval_seconds: 3600,
  };

  it("shows the benchmark and saves a new one", async () => {
    vi.spyOn(api, "getSettings").mockResolvedValue(settings);
    const save = vi.spyOn(api, "saveSettings").mockResolvedValue({ ...settings, benchmark: "^SP500TR" });
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "Settings" }));
    const input = await screen.findByLabelText(/benchmark/i);
    expect(input).toHaveValue("^GSPC");
    await userEvent.clear(input);
    await userEvent.type(input, "^SP500TR");
    await userEvent.click(screen.getByRole("button", { name: /save settings/i }));
    await waitFor(() => expect(save).toHaveBeenCalledWith({ benchmark: "^SP500TR", base_currency: "CAD" }));
  });

  it("sample portfolio controls only appear in demo mode", async () => {
    vi.spyOn(api, "getSettings").mockResolvedValue(settings);
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "Settings" }));
    await screen.findByLabelText(/benchmark/i);
    expect(screen.queryByRole("button", { name: /load sample portfolios/i })).toBeNull();
    expect(screen.getByText(/demo mode is off/i)).toBeInTheDocument();
  });

  it("in demo mode, loading and removing samples call the demo endpoints", async () => {
    vi.spyOn(api, "getSettings").mockResolvedValue({ ...settings, demo_mode: true });
    const create = vi.spyOn(api, "createSamplePortfolios").mockResolvedValue([]);
    const remove = vi.spyOn(api, "removeSamplePortfolios").mockResolvedValue(undefined);
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "Settings" }));
    await userEvent.click(await screen.findByRole("button", { name: /load sample portfolios/i }));
    await waitFor(() => expect(create).toHaveBeenCalledTimes(1));
    await userEvent.click(screen.getByRole("button", { name: /remove sample portfolios/i }));
    await waitFor(() => expect(remove).toHaveBeenCalledTimes(1));
  });
});
