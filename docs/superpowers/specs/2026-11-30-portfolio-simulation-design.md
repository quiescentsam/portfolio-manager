# Portfolio Manager: Simulation Design

Written for: engineers building and maintaining this app.

## Intent

A UI and API that show a snapshot of all financial portfolios and let the user open one. Simulation portfolios start with cash over a date range. A scheduler advances each one day at a time, asks a separate decision service for a decision and reasoning per stock, executes each decision as a simulated trade, and records the result.

This app does not make buy/sell decisions. The decision service does. This app only executes them.

## Goals

- Landing page: snapshot of all portfolios (name, status, start/end date, starting cash, current total value, return).
- Portfolio detail: holdings, latest decision and reasoning per stock, trade history, value over time.
- Create simulation portfolios with different parameters.
- Scheduler that runs the simulation without manual steps, plus a manual trigger.

## Non-goals

- Live broker orders. Execution is simulated only.
- Authentication and multi-user accounts (single user for now).
- Charts. Tables only in v1.

## Anti-goals

- Trading logic inside this app. Position sizing is a portfolio parameter, not a strategy.
- Execution code leaking into the scheduler or UI. Execution sits behind an interface so a broker adapter can replace it.

## Constraints

- Stack: FastAPI (Python 3.12) backend, React + TypeScript (Vite) frontend, SQLite via SQLAlchemy.
- Decision service is external and reached over HTTP.

## Approaches considered

1. **In-process scheduler (APScheduler) with SQLite.** Chosen. One process, simple to run locally, easy to test.
2. External cron calling a tick endpoint. Rejected for v1: more moving parts to run locally.
3. Celery/Redis job queue. Rejected: needs infrastructure we don't need for a single-user app.

## Design

### Portfolio parameters
- `name`, `starting_cash`, `start_date`, `end_date`
- `position_pct`: fraction of current total value spent on each BUY (default 0.10)
- `universe`: list of symbols the decision service is asked about

### Simulation step (one "tick" = one day)
For each active portfolio whose `current_date` is before `end_date`:
1. Advance `current_date` by one calendar day.
2. Request decisions for the universe as of that date from the decision service.
3. For each symbol, record the decision and reasoning.
4. Execute each decision through the execution module:
   - BUY with no position: spend `position_pct * total_value`, capped at available cash, at the day's price. Fractional shares allowed.
   - SELL with a position: sell the whole position at the day's price.
   - HOLD: no trade.
   - If no price exists for that symbol on that date, skip the trade and record the reason.
5. Save a snapshot (cash, holdings value, total value).
6. If `current_date == end_date`, mark the portfolio completed.

### Execution module
- Interface: `execute(portfolio_state, decision, price, date) -> Trade | None`.
- `SimulatedExecutor` implements it. A future `BrokerExecutor` implements the same interface.

### Prices (my call, pending your data source)
- `PriceProvider` interface: `get_close(symbol, date) -> float | None`.
- `CsvPriceProvider` reads `PRICE_DATA_DIR/<SYMBOL>.csv` with columns `date,close`. Uses the last available close on or before the date.
- Replace with a real market data provider once one is chosen.

### Decision service contract (assumed, to confirm)
```
POST {DECISION_SERVICE_URL}/decisions
{"as_of": "YYYY-MM-DD", "symbols": ["AAPL", "MSFT"]}
→ [{"symbol": "AAPL", "decision": "BUY|SELL|HOLD", "reasoning": "..."}]
```
If the service fails, the tick for that portfolio is skipped and the error is recorded on the portfolio. Other portfolios still run.

### Scheduler
- Runs `tick_all` every `SCHEDULER_INTERVAL_SECONDS` (default 3600).
- Disabled in tests via `SCHEDULER_ENABLED=false`.

### API
- `GET /portfolios`: snapshot list.
- `POST /portfolios`: create.
- `GET /portfolios/{id}`: detail (holdings, decisions, trades, snapshots).
- `POST /portfolios/{id}/tick`: manual one-day advance.

### UI
- Landing page: portfolio table, plus a create form.
- Detail page: sections for holdings, decisions with reasoning, trades, and snapshots.

## Left to the builder
- Exact SQLAlchemy schema beyond the entities above.
- Error and retry policy beyond what is stated.
