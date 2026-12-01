import type {
  CopyInput,
  CreatePortfolioInput,
  PortfolioDetail,
  PortfolioSummary,
  AccountRow,
  AppSettings,
  FxRateRow,
  HistoryRow,
  LedgerTx,
  NewLedgerTx,
  PriceSchedule,
  SecurityPrices,
  WealthsimplePreview,
  StrategyInfo,
  TradeInput,
  WatchRow,
} from "./types";

// Same origin in production (the API serves the built UI). In development Vite proxies API paths.
const BASE_URL = import.meta.env.VITE_API_URL ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail = "";
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = `: ${body.detail}`;
    } catch {
      // body was not JSON; keep the status-only message
    }
    throw new Error(`${init?.method ?? "GET"} ${path} failed (${res.status})${detail}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  listPortfolios: () => request<PortfolioSummary[]>("/portfolios"),
  getPortfolio: (id: number) => request<PortfolioDetail>(`/portfolios/${id}`),
  createPortfolio: (input: CreatePortfolioInput) =>
    request<PortfolioSummary>("/portfolios", { method: "POST", body: JSON.stringify(input) }),
  tickPortfolio: (id: number) =>
    request<PortfolioDetail>(`/portfolios/${id}/tick`, { method: "POST" }),
  addTrade: (id: number, input: TradeInput) =>
    request<{ id: number; symbol: string; side: string; quantity: number; price: number }>(
      `/portfolios/${id}/trades`,
      { method: "POST", body: JSON.stringify(input) },
    ),
  setPriceRefresh: (id: number, schedule: PriceSchedule) =>
    request<{ price_refresh: PriceSchedule; minutes: number | null }>(`/portfolios/${id}/price-refresh`, {
      method: "PATCH",
      body: JSON.stringify({ schedule }),
    }),
  refreshPrices: (id: number) =>
    request<{ fetched: string[]; not_due: string[]; no_price: string[]; snapshots: number[] }>(
      `/portfolios/${id}/refresh-prices`,
      { method: "POST" },
    ),
  previewWealthsimple: (csv: string) =>
    request<WealthsimplePreview>("/portfolios/import/wealthsimple/preview", {
      method: "POST",
      body: JSON.stringify({ csv }),
    }),
  importWealthsimple: (name: string, csv: string) =>
    request<PortfolioSummary>("/portfolios/import/wealthsimple", {
      method: "POST",
      body: JSON.stringify({ name, csv }),
    }),
  exportUrl: (id: number) => `${BASE_URL}/portfolios/${id}/export.csv`,
  listStrategies: () => request<StrategyInfo[]>("/strategies"),
  createCopy: (id: number, input: CopyInput) =>
    request<PortfolioSummary>(`/portfolios/${id}/copies`, { method: "POST", body: JSON.stringify(input) }),
  getFamily: (id: number) => request<PortfolioSummary[]>(`/portfolios/${id}/family`),
  listAccounts: (id: number) => request<AccountRow[]>(`/portfolios/${id}/accounts`),
  listTransactions: (id: number) => request<LedgerTx[]>(`/portfolios/${id}/transactions`),
  addTransaction: (id: number, body: NewLedgerTx) =>
    request<LedgerTx>(`/portfolios/${id}/transactions`, { method: "POST", body: JSON.stringify(body) }),
  patchTransaction: (txId: number, body: Partial<NewLedgerTx>) =>
    request<LedgerTx>(`/transactions/${txId}`, { method: "PATCH", body: JSON.stringify(body) }),
  deleteTransaction: (txId: number) => request<void>(`/transactions/${txId}`, { method: "DELETE" }),
  undoLast: (id: number) => request<{ undone_entry: number; action: string }>(`/portfolios/${id}/undo`, { method: "POST" }),
  history: (id: number) => request<HistoryRow[]>(`/portfolios/${id}/history`),
  getSettings: () => request<AppSettings>("/settings"),
  saveSettings: (body: { benchmark?: string; base_currency?: "CAD" | "USD"; demo_mode?: boolean }) =>
    request<AppSettings>("/settings", { method: "PUT", body: JSON.stringify(body) }),
  createSamplePortfolios: () => request<PortfolioSummary[]>("/demo/sample-portfolios", { method: "POST" }),
  removeSamplePortfolios: () => request<void>("/demo/sample-portfolios", { method: "DELETE" }),
  listFxRates: () => request<FxRateRow[]>("/fx-rates"),
  addFxRate: (body: { pair: "USDCAD"; date: string; rate: number; source: "manual" }) =>
    request<FxRateRow>("/fx-rates", { method: "POST", body: JSON.stringify(body) }),
  getSecurityPrices: (symbol: string) =>
    request<SecurityPrices>(`/securities/${encodeURIComponent(symbol)}/prices`),
  listWatchlist: (asOf?: string) =>
    request<WatchRow[]>(`/watchlist${asOf ? `?as_of=${asOf}` : ""}`),
  addWatch: (symbol: string) =>
    request<{ symbol: string }>("/watchlist", { method: "POST", body: JSON.stringify({ symbol }) }),
  removeWatch: (symbol: string) =>
    request<void>(`/watchlist/${encodeURIComponent(symbol)}`, { method: "DELETE" }),
};
