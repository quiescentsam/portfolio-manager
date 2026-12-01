# Phase 0 Audit

Written for: you (owner), to decide the phase plan, and the engineers who implement it.

Scope: the codebase as it stands at the end of the tracker-features work. Read-only review. No code was changed for this audit.

## What exists

### Backend (`backend/`, Python 3.12, FastAPI, SQLAlchemy 2, SQLite, APScheduler)
- `app/main.py`: all HTTP endpoints. Portfolios (create, list, detail with metrics, allocation, decisions, trades, snapshots), manual trades (real portfolios only), simulation tick, CSV export of trades and snapshots, watchlist.
- `app/models.py`: ORM tables `portfolios`, `holdings`, `trades`, `decisions`, `snapshots`, `watchlist`. Pydantic `StockDecision` and `Action` enum.
- `app/simulator.py`: one simulated day per tick. Asks the decision service, executes BUY/SELL decisions as simulated trades, saves a snapshot. Scheduler entry point `tick_all`.
- `app/trading.py`: manual BUY/SELL on real portfolios, with cash and holding checks, realized P&L, snapshot upsert.
- `app/execution.py`: `SimulatedExecutor` sizing (`position_pct` of total value, capped by cash; SELL closes position).
- `app/portfolio_math.py`: average cost with fees, realized P&L, CAGR, max drawdown, volatility, benchmark return.
- `app/valuation.py`: latest price lookup and holding valuation.
- `app/prices.py`: `CsvPriceProvider` reading `PRICE_DATA_DIR/<SYMBOL>.csv`.
- `app/decision_client.py`: HTTP client to a decision service (assumed contract), plus a stub that returns HOLD.
- `app/symbols.py`: US ticker format check.
- `tests/`: 52 tests, all passing.

### Frontend (`frontend/`, React 18, TypeScript, Vite)
- `App.tsx`: view state (list, create, detail, watchlist). No router.
- `PortfolioList.tsx`, `PortfolioDetail.tsx`, `CreatePortfolioForm.tsx`, `Watchlist.tsx`, `api.ts`, `format.ts`, `types.ts`, `styles.css`.
- `src/App.test.tsx`: 9 tests, all passing. `tsc -b` clean. `vite build` clean.

### Docs
- `README.md`: setup and run, but describes the earlier decision-only scaffold in places. Needs updating.
- `docs/superpowers/specs/`: two design docs (simulation, tracker features).

### Data and runtime
- `backend/data/portfolio.db`: SQLite file with two sample portfolios, one sample trade, and one watchlist item. All sample data, created during this session.
- `backend/data/portfolio.before-tracker.db.bak`: backup of the pre-tracker database.
- No `.env.example`. Configuration is read directly from environment variables with defaults in `create_default_app()`.
- Two processes are needed to run the app: uvicorn on port 8000 and the Vite dev server on port 5173.

### Verification run (this audit)
- Backend: `pytest` → 52 passed.
- Frontend: `vitest run` → 9 passed. `tsc -b` → clean.
- No lint or format tooling is configured in either part.

## Requirement gaps against the brief

Status key: **Exists**, **Partial**, **Missing**. Full mapping is in `docs/PLAN.md`. The most significant gaps:

| Area | Status | Note |
|---|---|---|
| Money as Decimal | **Violates rule** | Every money, quantity and rate column is `Float`. Python code uses `float` throughout, including `prices.py` parsing. |
| Migrations and backups | Missing | Schema is created with `create_all`. No migration tool, no backups, no restore. |
| Local-only binding and origin checks | Partial | uvicorn defaults to 127.0.0.1 when run that way, but nothing enforces it. CORS allows only `localhost:5173`. No Host header check. |
| Single start command | Missing | Two processes, uvicorn and Vite. |
| Scheduled work with catch-up | Partial | Interval scheduler runs inside the API process. No catch-up at startup. |
| Provider adapters and interfaces | Missing | Only `CsvPriceProvider` and an HTTP decision client exist. No quotes, history, FX, search, metadata, corporate actions, signals or import interfaces. |
| Currency (USD/CAD) | Missing | No currency field anywhere. Amounts are unlabeled. |
| Account and multi-account | Missing | Portfolios only. No accounts, institutions or account types. |
| Transaction types | Partial | BUY, SELL and simulated trades only. No dividend, interest, fee, deposit, withdrawal, transfer, split or conversion. |
| Undo, edit, delete, audit history | Missing | Nothing can be edited or deleted. No audit log. |
| CSV import | Missing | Export only. |
| Historical valuation | Missing | Snapshots are saved, but no rebuild from transactions at a past date. |
| Performance (TWR, XIRR, benchmark overlay) | Partial | CAGR, max drawdown, volatility and a single S&P 500 price-only return. No TWR, XIRR, Sharpe, correlation or overlay. |
| Signals | Missing | The "decision" flow is the nearest thing, and it's a separate design (see risks). |
| Alerts | Missing | |
| Watchlists | Partial | One unnamed watchlist. No reorder, sparklines, or multiple lists. |
| Search and charts | Missing | No security search, no charts. |
| Settings, providers, light/dark mode, keyboard shortcuts, privacy toggle | Missing | |

## Problems

### Rule violations
1. **Floating point for money.** Every money column is `Float`. Money, quantities and rates should be `Decimal`. SQLite has no native decimal type, and SQLAlchemy's `Numeric` on SQLite stores floats internally, so a `TypeDecorator` that stores Decimal as TEXT is needed. Affects `models.py`, `portfolio_math.py`, `execution.py`, `simulator.py`, `trading.py`, `valuation.py`, `prices.py`, and the API models.
2. **Invented values.** Three places fill in numbers that were never observed:
   - `valuation.value_holdings` falls back to average cost when no price exists. That reports an unrealized P&L of zero for a position with no price, which looks like real information.
   - `simulator.tick` does the same in `value_of` and in its snapshot.
   - `DecisionClient` stub returns HOLD with the reasoning "Stub: DECISION_SERVICE_URL is not configured." for every symbol. That is an invented signal, and the watchlist displays it as a normal HOLD.
   The brief says to show missing or failed data clearly. All three must change.
3. **Simulation auto-executes decisions into trades.** The brief says signals must never create a transaction. The simulation flow does exactly that, though it writes simulated trades in a separate kind of portfolio. This needs your decision (see open questions).
4. **Sample data in the user database.** The brief says sample data appears only in demo mode. The current database contains sample portfolios and a sample trade. None of it should carry over as user data.
5. **Git ignore is incomplete.** `.gitignore` lacks `backend/data/`, `*.db`, `*.bak`, `.playwright-mcp/` and `*.png`. The brief requires the database, backups and import files to stay out of git.

### Architecture risks
6. **No adapter boundary.** The price source is a CSV reader inside the core valuation path. Switching providers would mean editing core code.
7. **Corporate actions are absent.** There are no split or dividend records. Valuation and cost basis therefore cannot be correct after a split, and the brief requires them.
8. **Price basis is unspecified.** Nothing records whether a price is raw, split-adjusted or dividend-adjusted. Mixing bases silently would corrupt valuations. (See the provider notes in `docs/PLAN.md`.)
9. **Holdings keyed by symbol.** A holding has no account, currency or listing. Norbert's gambit (moving shares between TSX and US listings) cannot be represented.
10. **Calendar-day ticks.** Simulation advances every calendar day, including weekends, and snapshots fall on non-trading days. Performance and volatility metrics need trading-day handling.
11. **Scheduler inside the API process.** A long tick blocks nothing today, but there is no catch-up after downtime and no way to run it separately.
12. **View state instead of routing.** Deep links, back-button behaviour and the "open a date from the chart" requirement will need a router.

### Quality and maintenance
13. **No lint or formatting.** The phase rules require lint to pass.
14. **Inline styles mixed with the stylesheet.** Several components set inline layout styles that belong in CSS, which will fight a redesign.
15. **No accessibility pass.** Colour alone signals gain and loss. Table headers and form labels are unverified against WCAG AA.
16. **Two frontend-test gaps.** The "does not show trade form on simulation portfolios" test passes even if the page crashes, because it only asserts an absence.
17. **Frontend API client is not contract-tested** against the backend's response shapes.
18. **`README.md` is out of date.** It describes the earlier scaffold.
19. **Unit conversions use Python `float` even in CSV parsing,** so a value like `0.1` is not stored exactly.

### Visible UI issues (from the screenshot of My Real Holdings)
20. Zero values render red (max drawdown 0.00%, return 0.00%). Zero should be neutral.
21. The trade form's labels and inputs are not aligned, and the Side select is unstyled.

## Risks to the plan

- **Scope.** Sections 4 and 5 describe a multi-month product. The phase table has to be split into sub-phases, or each phase will be too large to review.
- **Provider data quality.** The brief names yfinance (unofficial) and Frankfurter. Both need verification before the rest of the design is final (see `docs/PLAN.md` § Provider verification).
- **Tax.** Cost basis method (ACB) and the treatment of Norbert's gambit and superficial losses are tax questions. The app can flag them. It cannot settle them.
- **Terms of use.** Yahoo's terms and the data licences of each provider may limit personal use or redistribution. I have not verified Yahoo's terms. Verifying them is part of Phase 2.

## Current behaviour kept during the redesign

These work today and must keep working unless you approve removing them:
- Portfolio list snapshot and detail view.
- Simulation portfolios with date ranges, starting cash, position sizing, and daily decisions with reasoning.
- Manual trades on real portfolios, with cash and holding checks, fees and realized P&L.
- Metrics: return, CAGR, max drawdown, volatility, S&P 500 price-only return.
- Allocation table including cash.
- Watchlist with decisions.
- CSV export of trades and snapshots.
- Stock ticker format validation.
