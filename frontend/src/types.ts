export type Decision = "BUY" | "SELL" | "HOLD";
export type PortfolioKind = "simulation" | "real";

export type Trigger =
  | { type: "daily"; time: string }
  | { type: "weekly"; day: string; time: string }
  | { type: "price"; pct: string | number }
  | { type: "signal" }
  | { type: "webhook"; description?: string };

export interface StrategyInfo {
  name: string;
  description: string;
  position_pct: number;
  universe: string[];
}

export interface PortfolioSummary {
  id: number;
  name: string;
  kind: PortfolioKind;
  demo?: boolean;
  strategy: string;
  trigger: Trigger;
  trigger_label: string;
  parent_id: number | null;
  forked_on: string | null;
  changed: string | null;
  status: "active" | "completed";
  starting_cash: number;
  start_date: string;
  end_date: string | null;
  current_date: string;
  total_value: number;
  return_pct: number;
  holdings_count: number;
  last_error: string | null;
}

export interface HoldingRow {
  symbol: string;
  quantity: number;
  avg_cost: number;
  cost_cad?: number | null;
  price: number;
  value: number;
  unrealized_pnl: number;
  realized_pnl: number;
}

export interface DecisionRecord {
  date: string;
  symbol: string;
  decision: Decision;
  reasoning: string;
}

export interface TradeRecord {
  date: string;
  symbol: string;
  side: "BUY" | "SELL";
  currency?: "CAD" | "USD";
  realized_cad?: number | null;
  price_effect_cad?: number | null;
  fx_effect_cad?: number | null;
  quantity: number;
  price: number;
  amount: number;
  fee: number;
  realized_pnl: number;
  source: "simulation" | "manual";
  reason: string;
}

export interface Snapshot {
  date: string;
  cash: number;
  holdings_value: number;
  total_value: number;
}

export interface AllocationRow {
  symbol: string;
  value: number;
  weight_pct: number;
}

export interface Metrics {
  return_pct: number | null;
  cagr_pct: number | null;
  max_drawdown_pct: number | null;
  volatility_pct: number | null;
  benchmark_return_pct: number | null;
}

export interface PortfolioDetail extends PortfolioSummary {
  cash: number;
  position_pct: number;
  universe: string[];
  holdings: HoldingRow[];
  cash_by_currency?: Record<string, number>;
  allocation: AllocationRow[];
  metrics: Metrics;
  decisions: DecisionRecord[];
  trades: TradeRecord[];
  snapshots: Snapshot[];
  price_refresh?: PriceSchedule;
  quotes?: QuoteRow[];
}

export type PriceSchedule = "manual" | "every_15_min" | "hourly" | "daily";

/** Latest stored price for a held symbol. Shared by every portfolio that holds it. */
export interface QuoteRow {
  symbol: string;
  close: number | null;
  as_of: string | null;
  next_update: string | null;
  interval_minutes: number | null;
  shared_with: number;
}

export interface CreatePortfolioInput {
  name: string;
  kind: PortfolioKind;
  strategy?: string;
  trigger?: Trigger;
  starting_cash: number;
  start_date: string;
  end_date?: string;
  position_pct: number;
  universe: string[];
}

export interface TradeInput {
  side: "BUY" | "SELL";
  symbol: string;
  quantity: number;
  price: number;
  fee: number;
  date: string;
}

export interface WatchRow {
  symbol: string;
  decision: Decision | null;
  reasoning: string | null;
  error: string | null;
  added_on?: string | null;
  price?: number | null;
  price_date?: string | null;
  day_change_pct?: number | null;
  since_added_pct?: number | null;
}

export interface CopyInput {
  strategy?: string;
  trigger?: Trigger;
}

export interface SecurityPrices {
  symbol: string;
  available: boolean;
  points: { date: string; close: number }[];
  candles_available: boolean;
  bars: { date: string; open: number; high: number; low: number; close: number }[];
  message: string | null;
}

export type LedgerType =
  | "buy"
  | "sell"
  | "dividend"
  | "interest"
  | "fee"
  | "deposit"
  | "withdrawal"
  | "transfer"
  | "split"
  | "conversion"
  | "opening_balance";

export interface AccountRow {
  id: number;
  name: string;
  type: string;
  institution: string | null;
  base_currency: "CAD" | "USD";
}

export interface LedgerTx {
  id: number;
  type: LedgerType;
  date: string;
  account_id: number;
  to_account_id: number | null;
  symbol: string | null;
  currency: "CAD" | "USD";
  quantity: number | null;
  price: number | null;
  fee: number;
  amount: number | null;
  amount2: number | null;
  currency2: "CAD" | "USD" | null;
  ratio: number | null;
  notes: string | null;
  revision: number;
  fx_rate: number | null;
}

export interface NewLedgerTx {
  type: LedgerType;
  date: string;
  account_id: number;
  to_account_id?: number | null;
  symbol?: string | null;
  currency?: "CAD" | "USD";
  quantity?: number | null;
  price?: number | null;
  fee?: number;
  amount?: number | null;
  amount2?: number | null;
  currency2?: "CAD" | "USD" | null;
  ratio?: number | null;
  notes?: string | null;
  fx_rate?: number | null;
}

export interface HistoryRow {
  id: number;
  action: "add" | "update" | "delete" | "undo";
  entity_id: number | null;
  undone: boolean;
  at: string;
}

export interface FxRateRow {
  pair: "USDCAD";
  date: string;
  rate: number;
  source: "manual" | "csv";
}

export interface AppSettings {
  benchmark: string;
  base_currency: "CAD" | "USD";
  editable: string[];
  demo_mode: boolean;
  scheduler_enabled: boolean;
  scheduler_interval_seconds: number;
}

/** What a holdings report would import, shown before the user creates the portfolio. No account number. */
export interface WealthsimplePreview {
  report_at: string;
  accounts: {
    name: string;
    type: string;
    cash: number;
    positions: {
      symbol: string;
      name: string;
      quantity: number;
      book_cost: number;
      market_price: number;
      market_value: number;
    }[];
  }[];
  skipped: { line: number; symbol: string; reason: string }[];
}
