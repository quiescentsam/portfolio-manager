# Phase 0 Plan

Written for: you (owner), to approve the approach and answer the open questions, and for the engineers who build each phase.

Nothing here is built yet. Phase 1 starts only after you approve this plan.

## 1. Stack decision

**Keep:** Python 3.12, FastAPI, SQLAlchemy 2, SQLite, React 18, TypeScript, Vite.

Why:
- The existing code (52 backend tests, 9 frontend tests) already exercises this stack. Rewriting would throw away working, tested behaviour the brief says to preserve.
- Python has mature libraries for the required providers (yfinance) and for financial maths. The brief's suggestion to propose an equivalent applies only if the stack is not Python.
- SQLite fits a single-user local app. It needs no server and no password, matching the brief.
- FastAPI can serve the built frontend itself, which gives one process and one origin, and removes the need for CORS.

**Changes, each with a reason:**
- **Money type.** Replace `Float` with a `Decimal` type that stores the value as TEXT in SQLite. Reason: rule 1 requires Decimal, and SQLite's native numeric types are lossy for this. SQLAlchemy's `Numeric` on SQLite also converts through float, so it is not enough.
- **Migrations.** Add Alembic. Reason: the brief requires reversible migrations with a backup before each one. Alembic gives versioned, downgradeable migrations and is the standard tool for SQLAlchemy.
- **Frontend routing.** Add React Router. Reason: deep links and date-specific views (for example, "open the chart point for 2026-03-14") need URLs.
- **Charting.** Recommended: TradingView Lightweight Charts for every time-series chart (home value chart, security price chart with candlesticks, volume, moving averages, benchmark overlay, sparklines). It is built for financial time series and is small. Its licence (Apache-2.0) requires a visible attribution notice, which I'll confirm from the licence text when it's added. Allocation donut and heat map are simple SVG/CSS components, not a second library. Rejected: Apache ECharts (covers more chart types than we need, large bundle) and Recharts (slow on long daily series, weak for candlesticks). Needs your approval because it adds a dependency.
- **Linting.** Add Ruff (Python) and ESLint with TypeScript rules (frontend). Reason: the phase rules require lint to pass, and neither is configured today.
- **Serving.** FastAPI serves the built frontend from `frontend/dist`. Reason: one command, one port, one origin.

**Not changing:** the database engine (SQLite stays), the web framework, the frontend framework, and the test frameworks.

## 2. Requirement coverage

Status: **Exists** (works as specified), **Partial**, **Missing**. Phase column is where the work lands.

### 1. Rules
| Requirement | Status | Phase |
|---|---|---|
| Preserve existing features | Exists (per `docs/AUDIT.md` § Current behaviour) | All |
| Never lose or silently change user data | Missing: no backups, no migrations | 2 |
| Backup before every migration | Missing | 2 |
| Work on a branch, small commits | Missing: project is not a git repo | 0 (open question) |
| Decimal for money, quantity, rates | Missing: all Float | 2 (migration of existing data) |
| No secrets in code, `.env.example` | Missing: no `.env.example` | 2 |
| No invented prices, rates or signals | Violated: average-cost fallback, HOLD stub | 2 |
| Sample data only in demo mode | Violated: sample data in user DB | 0 (open question) |
| Ask when ambiguous | Ongoing | All |

### 2. Local deployment and data
| Requirement | Status | Phase |
|---|---|---|
| One computer, no login, no cloud | Exists (no auth, no cloud) | — |
| Single local SQLite in configurable folder | Partial: path set by env var, default `./data` | 2 |
| Listen only on 127.0.0.1, reject other hosts and cross-site origins | Partial: not enforced | 2 |
| Outbound calls only to configured providers, minimal data sent | Missing: no provider adapters | 2 |
| No analytics or telemetry | Exists (none present) | — |
| Automatic dated backups, retention, tested restore | Missing | 2 |
| Works offline with stored data; shows data age | Missing | 2 (age display), 3 |
| Single start command | Missing | 2 |
| Scheduled work runs while open, catches up at startup | Partial: interval only | 2 |
| Database, backups, imports out of git | Partial: `.gitignore` incomplete | 0 |

### 3. Architecture
| Requirement | Status | Phase |
|---|---|---|
| Core depends on interfaces it owns | Missing | 2 |
| One adapter per external service, own module | Missing | 2 |
| Separate interfaces: quotes, history, FX, search, metadata, corporate actions, signals, transaction import | Missing | 2 |
| Adapters return normalized models with currency, as-of, source, adjustment basis, typed errors | Missing | 2 |
| Provider selection by config, priority, fallback, capability declarations | Missing | 2 |
| Securities have internal IDs mapped to provider symbols | Missing | 2 |
| Store fetched data with its source; no silent overwrite | Missing | 2 |
| Shared caching and logging wrappers; database behind an interface | Missing | 2 |
| Fake adapters, contract test suite per interface | Missing | 2 |
| `docs/ADDING_A_PROVIDER.md` | Missing | 2 |
| Yahoo (yfinance) for prices, history, dividends, splits, search | Missing | 2 |
| Exchange suffixes (.TO), user confirms matched listing | Missing | 2 |
| Frankfurter for FX | Missing | 2 |
| Signals interface and fake adapter (no real vendor yet) | Missing | 2 |
| Price basis verification | Missing | 2 (spike) |
| Manual price entry; CSV price and FX import | Partial: CSV price provider exists, no FX, no manual entry | 2 (import), 3 (entry UI) |
| Provider terms reported | Missing | 2 |

### 4.1 Portfolios and transactions
| Requirement | Status | Phase |
|---|---|---|
| Multiple portfolios and accounts, account type, institution, combined view | Partial: portfolios only | 3 |
| Mixed USD and CAD securities in one account | Missing | 3 |
| Transaction types (ten listed) | Partial: buy and sell only | 3 |
| Add, edit, delete, undo, bulk edit, audit history | Missing | 3 |
| Opening balances | Missing | 3 |
| CSV import with mapping, preview, validation, duplicate detection | Missing | 3 |
| Full export | Partial: trades and snapshots only | 3 |
| Buy and Sell from holdings, portfolio, security pages, and search | Partial: one manual-trade form | 3 |
| Trade form fields, price and FX pre-fill, overrides | Missing | 3 |
| Preview of effect before saving | Missing | 3 |
| Block over-selling, including backdated conflicts | Partial: blocks for current holdings only | 3 |
| Recalculate affected history on past change | Missing | 3 |

### 4.2 USD and CAD
| Requirement | Status | Phase |
|---|---|---|
| Separate cash per currency, never add without conversion | Missing | 3 |
| Currency design extensible | Missing | 3 |
| View in CAD, USD, Native with subtotals; base CAD | Missing | 3 |
| Stored FX rate per transaction, never changed by refresh | Missing | 3 |
| Currency conversions record both amounts, rate, fees | Missing | 3 |
| Cost basis and gain in native and CAD, price and FX effects separate | Missing | 3 |
| Separate TSX and US listings; share transfers without false sale; tax flag | Missing | 3 |
| Currency labels on all amounts, forms, exports | Missing | 3 |

### 4.3 Holdings, prices and overrides
| Requirement | Status | Phase |
|---|---|---|
| Quantity, cost, value, unrealized and realized gain, day change | Partial: no day change | 3 |
| Cost basis method configurable (ACB, FIFO) | Partial: average cost only | 3 |
| Price source and last-updated time shown | Missing | 2 (store), 3 (show) |
| Manual price override, dated, with expiry, note, revert | Missing | 3 |
| Override applies to every holding of a security | Missing | 3 |
| Override affects valuation only, never transactions | Missing | 3 |

### 4.4 Historical valuation
| Requirement | Status | Phase |
|---|---|---|
| Value and holdings on a past date from transactions and that day's prices, overrides, FX | Missing | 4 |
| Nothing before opening date | Missing | 4 |
| Prior close on non-trading days, shows its date; flags incomplete totals | Missing | 4 |
| Value-over-time chart; click a point to open that date | Missing | 4 |
| Compare two dates: deposits, market, income, fees, FX | Missing | 4 |
| Snapshots cached and rebuildable; as-of CSV export | Partial: snapshots exist, not rebuildable | 4 |

### 4.5 Performance and comparison
| Requirement | Status | Phase |
|---|---|---|
| Time-weighted and money-weighted (XIRR) returns; presets and custom periods | Missing | 5 |
| Overlay portfolios and benchmarks, rebased TWR; common period or stated | Missing | 5 |
| Table: return, annualized, difference, volatility, max drawdown, Sharpe, correlation, income, allocation, overlap | Partial: CAGR, drawdown, volatility | 5 |
| Default benchmark ^SP500TR (verify), label price-only indices | Missing | 2 (verify), 5 |
| Same-cash-flows benchmark view | Missing | 5 |
| Compare in base or switchable currency with historical FX | Missing | 5 |

### 4.6 Allocation, income and reports
| Requirement | Status | Phase |
|---|---|---|
| Allocation by asset class, sector, geography, currency, account; concentration warnings | Partial: holdings only | 5 |
| Target allocation, drift, rebalancing (information only) | Missing | 5 |
| Dividend and interest history, yield, upcoming, forward estimate | Missing | 5 |
| Realized gains and income by tax year, CSV and PDF, marked for verification | Missing | 5 |

### 4.7 Watchlists, signals and alerts
| Requirement | Status | Phase |
|---|---|---|
| Multiple named watchlists, reorder, sparklines | Partial: one list, no reorder | 4 |
| Automatic signal fetch (daily after close), manual refresh, rate limits, cost caps | Missing | 6 |
| Signal: buy, hold, sell, none, with confidence, reasons, source, time; history | Missing | 6 |
| Signals labelled third party; never generated or altered; failure never shown as hold | Violated: HOLD stub | 2 (remove stub), 6 |
| Signals never create transactions | Open question (simulation) | 0 |
| In-app alerts: price, move, drift, signal change | Missing | 6 |

### 5. User interface
| Requirement | Status | Phase |
|---|---|---|
| Home, Portfolio, Security, Activity, Watchlists, Performance, Compare, Allocation, Income, Reports, Alerts, Settings | Partial: list, detail, watchlist | 1 (design), 3–6 |
| Persistent navigation | Partial: top links | 1 |
| Global search with shortcut; Buy/Sell side panel | Missing | 1 (design), 3 |
| Click-through to figures, chart hover, as-of picker | Missing | 4 |
| Privacy toggle, guided first run, plain-language explanations | Missing | 1, 3 |
| Design tokens, light and dark mode | Partial: one theme, tokens in CSS variables | 1 |
| Desktop only, keyboard accessible, WCAG AA, non-colour signals | Missing | 1, all phases |
| Sortable, filterable tables; loading, empty, error states | Partial | 3 |
| Intraday ranges only where provider supplies them | Missing | 2 (check), 4 |

### 6. Quality
| Requirement | Status | Phase |
|---|---|---|
| Calculations separate from UI and data access | Partial: `portfolio_math.py` is pure, but `main.py` mixes access and logic | 2 |
| Hand-checked unit tests for cost basis, returns, FX, splits, dividends, overrides, historical valuation | Partial: cost basis and metrics only | Each phase |
| Contract, integration (import, backup/restore), end-to-end tests | Missing | 2, 3, 6 |
| Validate all input including imports and provider responses | Partial: request models only | 2 |
| Fast with 10,000+ transactions | Unknown: not measured | 3 (benchmark) |
| README covers setup, run, test, backup, architecture | Partial, out of date | 2 |

## 3. Architecture

### Layout

```
backend/app/
  core/            pure calculations: cost basis, FX, returns, valuation, metrics (no I/O)
  domain/          models: Money, Security, Transaction, Account, Portfolio (no I/O)
  interfaces/      abstract provider interfaces the core depends on
  providers/
    yfinance/      adapter: client, symbol mapping, rate limit, retries, errors, tests
    frankfurter/   adapter for FX
    fake/          offline adapters for every interface
    registry.py    registration and config-driven selection with priority and fallback
  storage/
    db.py          engine, session, Decimal type
    repositories/ database access behind interfaces
    migrations/    Alembic revisions
    backups.py     dated backups, retention, restore
  services/        orchestration: import, recompute history, refresh prices, scheduler jobs
  api/             FastAPI routers, request/response models, static frontend serving
  security/        host and origin checks
  settings.py      configuration from environment variables and config file
frontend/src/
  routes, components, features (portfolio, security, activity, watchlist, performance, ...)
  design/          tokens, shared components
```

Rules:
- `core` and `domain` import nothing from `providers`, `storage` or `api`.
- Nothing outside `providers/<name>/` imports a vendor library or uses vendor field names.
- Adapters convert every vendor error to one of: `NotFound`, `RateLimited`, `Unavailable`, `InvalidResponse`.

### Normalized models (adapter outputs)

Each returns the same shape:
- `value` as `Decimal`, `currency` (ISO 4217), `as_of` (timestamp with timezone), `source` (adapter name), `basis` (enum: `RAW`, `SPLIT_ADJUSTED`, `TOTAL_RETURN`), `fetched_at`.

### Provider interfaces

| Interface | Methods | Notes |
|---|---|---|
| `QuoteProvider` | `quote(security)` | Intraday only where supported |
| `PriceHistoryProvider` | `history(security, start, end, basis)` | Declares which bases it supports |
| `FxRateProvider` | `rate(pair, date)`, `history(pair, start, end)` | Pair and source explicit |
| `SecuritySearchProvider` | `search(text)` | Returns candidate listings for user confirmation |
| `SecurityMetadataProvider` | `metadata(security)` | Name, exchange, currency, sector, asset class |
| `CorporateActionsProvider` | `dividends(security, start, end)`, `splits(security, start, end)` | Needed for cost basis and income |
| `SignalProvider` | `signal(security, date)` | Fake only until you choose a vendor |
| `TransactionImporter` | `parse(file) -> rows` | One per broker format; preview and validate before writing |

### Provider selection

A config file (`config/providers.toml`, not secrets) lists, per data type and asset class, an ordered list of providers. Secrets come from environment variables. Each adapter declares its supported data types, currencies and bases, and the registry refuses a provider that doesn't declare support for a requested type.

## 4. Data model (draft)

All money, quantity and rate columns use the `Decimal` type (TEXT in SQLite). Dates are ISO dates. Timestamps are UTC.

| Table | Key columns | Notes |
|---|---|---|
| `currencies` | `code`, `minor_units` | Seeded with CAD, USD. Add rows to add currencies |
| `accounts` | `id`, `name`, `type`, `institution`, `base_currency` | Types: cash, registered, non-registered, other |
| `portfolios` | `id`, `name`, `base_currency`, `cost_basis_method` (ACB, FIFO) | Combined view is computed, not stored |
| `portfolio_accounts` | `portfolio_id`, `account_id` | A portfolio can span accounts |
| `securities` | `id` (internal), `name`, `type`, `asset_class`, `sector`, `geography` | Internal ID is the identity |
| `listings` | `id`, `security_id`, `exchange`, `currency`, `provider`, `provider_symbol`, `confirmed` | TSX and US listings are separate; provider symbols map here |
| `transactions` | `id`, `account_id`, `type`, `date`, `security_listing_id?`, `quantity`, `price`, `currency`, `fees`, `trade_currency`, `settlement_currency`, `fx_rate`, `fx_rate_source`, `amount`, `notes`, `import_batch_id?`, `deleted_at?`, `revision` | Types: buy, sell, dividend, interest, fee, deposit, withdrawal, transfer, split, conversion |
| `transaction_legs` | `transaction_id`, `side`, `account_id`, `currency`, `amount` | Conversions and transfers use two legs; keeps cash balances per currency exact |
| `audit_log` | `id`, `entity`, `entity_id`, `action`, `before_json`, `after_json`, `at` | Every edit and delete |
| `price_bars` | `listing_id`, `date`, `close`, `basis`, `provider`, `fetched_at` | Unique on (listing, date, basis, provider); never overwritten by a different provider |
| `corporate_actions` | `listing_id`, `date`, `type` (dividend, split), `amount` or `ratio`, `provider`, `fetched_at` | |
| `fx_rates` | `base`, `quote`, `date`, `rate`, `provider`, `fetched_at` | Unique on (pair, date, provider) |
| `price_overrides` | `listing_id`, `date_from`, `date_to?`, `price`, `note`, `created_at`, `reverted_at?` | Valuation only |
| `signals` | `listing_id`, `date`, `value` (buy, hold, sell, none), `confidence`, `reasons`, `provider`, `fetched_at`, `price_at_time` | Append-only history |
| `watchlists`, `watchlist_items` | `position`, `listing_id` | Reorderable |
| `alerts` | `kind`, `condition`, `enabled`, `last_triggered_at` | |
| `fetch_log` | `provider`, `endpoint`, `status`, `error_kind?`, `rows`, `at` | Rate-limit and outbound-call audit |
| `snapshots` | `portfolio_id`, `date`, `currency`, `total`, `cash_json`, `holdings_json` | Derived, rebuildable, never the source of truth |

### Migrating the existing data

Existing tables (`portfolios`, `holdings`, `trades`, `decisions`, `snapshots`, `watchlist`) are mapped into the new schema:
- `portfolios.kind` → `portfolios` + one account.
- `trades` → `transactions` (`source` `manual` or `simulation`).
- `holdings` → derived from transactions, not copied.
- `decisions` → kept in a simulation-only table, not `signals`.
- `watchlist` → `watchlist_items`.
- Money columns convert from REAL to exact Decimal text. The migration prints each converted value and its original, and the check fails if any value changes beyond the original float's own representation.

## 5. Migrations and backups

- **Alembic** manages revisions. Each revision has a working `downgrade`.
- **Before every migration**, a backup is written with SQLite's online backup API, to `backups/pre-migration-<rev>-<timestamp>.db`. Migration does not start if the backup fails.
- **Scheduled backups** run while the app is open, daily by default, and catch up at startup if the last backup is older than the interval.
- **Retention** is configurable (count or days). Pruning never removes the newest backup or any pre-migration backup.
- **Restore** is a CLI command that stops the app, copies the chosen backup into place, and verifies integrity with `PRAGMA integrity_check`. A test restores a backup and compares every table.
- **Backups, the database and imports** live in folders outside the repository, set by environment variables, with defaults under `data/` (gitignored).

## 6. Local security

- uvicorn binds to `127.0.0.1` only. The startup command refuses any other host value.
- A middleware rejects requests whose `Host` header is not `127.0.0.1:<port>` or `localhost:<port>`. This blocks DNS rebinding.
- A middleware rejects requests with an `Origin` header that is not the app's own origin. This blocks cross-site requests.
- The frontend is served from the same origin, so CORS is removed.
- Outbound HTTP goes through one client wrapper, with an allowlist of provider hosts. Each request logs its host, endpoint and symbols or dates sent. Nothing else leaves the machine.

## 7. Provider verification

These checks are done in Phase 2 before the adapters are written against them. Findings so far come from public documentation and have not been tested against live data.

### Frankfurter (FX)
- Frankfurter is free and needs no key. Its default rate is a blend across several central banks, so the app must request a single source explicitly rather than rely on the default.
- The ECB is its original source. Bank of Canada is listed as a provider with data from 2017 onward and 28 currencies. ([frankfurter.dev providers](https://frankfurter.dev/providers/), [ECB provider](https://frankfurter.dev/providers/ecb/))
- **Consequence:** CAD/USD history before 2017 is not available from Bank of Canada through Frankfurter. Pre-2017 rates need another source, which you would need to approve.
- Rates are reference rates, not market quotes, and are published once or a few times a day. The app must label them that way.
- Coverage figures differ between Frankfurter's own pages (223 currencies on the homepage, 201 in its llms.txt file). This doesn't affect CAD/USD but should be checked against live responses.
- **Phase 2 check:** request CAD/USD with `providers=BOC` for a sample of dates and compare with the ECB source. Record any gaps.

### yfinance (prices, history, dividends, splits, search)
- Yahoo's adjusted close reflects split and dividend adjustments. ([Yahoo help: adjusted close](https://help.yahoo.com/kb/SLN28256.html))
- A yfinance guide says `auto_adjust=True` adjusts open, high, low and close for splits and dividends, and that the default may have changed to True. I could not confirm the default against the official changelog. ([yfinance guide](https://softhints.com/understanding-yfinance-auto_adjust-true-what-changed-and-how-to-fix-it))
- The docs of a Clojure port of Yahoo's data (clj-yfinance) say its series is always split-adjusted, even with `auto_adjust=False`, so the true as-traded price before a split may not be available. This describes Yahoo's feed, not yfinance itself, and I have not confirmed it. ([clj-yfinance docs](https://cljdoc.org/d/com.github.clojure-finance/clj-yfinance/0.1.8/api/clj-yfinance.core))
- **Consequence for valuation:** the app must not mix bases. Holdings are valued on a single basis that matches the quantity history. If Yahoo's series is always split-adjusted, a holding's quantity must be expressed on the split-adjusted basis for the same dates, and cost basis must be converted the same way. The plan treats this as the main data-correctness risk.
- **Consequence for dividends:** dividend-adjusted prices must not be used to value holdings when dividends are recorded as cash.
- **Phase 2 check:** pick a known split (for example, a 2024 10-for-1 split of a large US stock, which you can confirm) and compare the raw and adjusted series around the split date. Confirm which basis the feed returns, then write that into the adapter's declared capabilities.
- **Exchange suffixes:** `.TO` is used for TSX. The search adapter returns candidates, and the app asks you to confirm the matched listing before saving it.

### ^SP500TR (benchmark)
- Yahoo lists `^SP500TR` as the S&P 500 Total Return index. ([Yahoo quote page](https://finance.yahoo.com/quote/^SP500TR))
- Its history depth is not confirmed. One secondhand R package description says Yahoo returns total-return data from 1988 and price-only data from 1950. ([sp500SlidingWindow docs](https://rdrr.io/cran/sp500SlidingWindow/man/SP500TR_1950.html))
- **Phase 2 check:** run `yf.Ticker("^SP500TR").history(period="max")`, record the first date, and confirm the series is total return (compare with `^GSPC` over a year with known dividends).
- If `^SP500TR` is not available through yfinance, the default benchmark becomes `^GSPC`, labelled as price-only, and total-return is shown as unavailable. The app never labels a price-only index as total return.

### Terms of use
- I have not yet read Yahoo's terms of service or each provider's licence. Phase 2 includes reading them and writing their limits into `docs/PROVIDERS.md`. Known constraints to check: personal use only (as you stated), no redistribution of data, and rate limits that may change without notice.

## 8. Phase plan

The brief's six phases are too large to review in one step, so each is split into reviewable sub-phases. Each sub-phase ends with tests and lint passing, the app running, existing data loading, and docs updated, and stops for your approval.

| Phase | Sub-phase | Deliverable | Depends on |
|---|---|---|---|
| 0 | 0 | This audit and plan | — |
| 1 | 1a | Three visual directions (static images) | your choice |
| 1 | 1b | Clickable prototype: Home, Portfolio, Security, Buy/Sell panel | 1a |
| 2 | 2a | Config, `.env.example`, single start command, local security middleware, lint setup | 0 |
| 2 | 2b | Decimal type, Alembic baseline, migration of existing data, pre-migration backups | 2a |
| 2 | 2c | Scheduled backups, retention, restore, tested | 2b |
| 2 | 2d | Interfaces, normalized models, fake adapters, contract test suite | 2b |
| 2 | 2e | yfinance and Frankfurter adapters, verification checks in § 7, `docs/PROVIDERS.md`, `docs/ADDING_A_PROVIDER.md` | 2d and your answers in § 9 |
| 3 | 3a | Accounts, portfolios, transactions (all types), edit/delete/undo, audit log, opening balances | 2c |
| 3 | 3b | Currencies, FX per transaction, native/CAD/USD views, per-currency cash | 3a, 2e |
| 3 | 3c | Holdings with ACB and FIFO, gains, overrides, price source display | 3b |
| 3 | 3d | Buy/Sell panel with preview and over-sell checks; backdated recalculation | 3c |
| 3 | 3e | CSV import (mapping, preview, validation, duplicates), full export | 3a |
| 4 | 4a | Historical valuation, rebuild from transactions, prior-close rules, flags | 3d |
| 4 | 4b | Value chart, click-through to a date, two-date comparison | 4a |
| 4 | 4c | Home and Security pages, multiple watchlists | 4a, 1b |
| 5 | 5a | TWR, XIRR, presets, periods | 4a |
| 5 | 5b | Benchmark overlay, same-cash-flow view, comparison table | 5a, 2e |
| 5 | 5c | Allocation dimensions, concentration, drift, rebalancing info | 3c |
| 5 | 5d | Income, dividend history, yield, reports (CSV, PDF) | 3c, 2e |
| 6 | 6a | Signal interface in use, fake adapter, signal history display | 2d |
| 6 | 6b | Scheduled signal fetch, rate limits, cost cap, manual refresh | 6a |
| 6 | 6c | Alerts engine and in-app notifications | 4a, 6a |

Phases 3–5 contain most of the feature volume. Expect each sub-phase to take a comparable amount of review time.

## Phase status

- **2a (foundation): done.** Settings, single start command (`make run`), local-only checks, Ruff and ESLint.
- **2b (money and migrations): done.** Exact Decimal money (TEXT in SQLite) across storage and calculations. Alembic baseline (0001) and money conversion (0002), with a backup before every schema change. Every money column in every table is covered by an upgrade and downgrade test.
  - Known boundary: the API returns money as JSON numbers. Storage and calculations are exact; the browser displays floats.
- **2c (scheduled backups, retention, restore command): next.**

## 9. Decisions and open questions

### Decided (Phase 0 answers)
1. **Git:** repository initialized. Baseline commit of the existing code on `main` (`7a12626`). Phase 0 documents go on branch `redesign/phase-0`. Later phases use one branch per sub-phase.
2. **Sample data:** deleted. The database held only sample portfolios and one sample trade created in this session. The app starts with an empty database. Demo mode with sample data is a later, explicit feature.
4. **Missing decision service:** the watchlist and decision views show "Decision service not configured" (or the specific error). They never show HOLD or any other decision unless the service returned one. The HOLD stub is removed in Phase 2.
5. **Benchmark:** `^GSPC` is accepted as a benchmark when `^SP500TR` is unavailable, labelled as price-only everywhere it appears.

3. **Simulation is a feature of a portfolio, not a separate portfolio type.** Starting point from you: all portfolios are simulation portfolios. Each simulated day, the decision service's decision and reasoning for each stock drives a simulated BUY or SELL at that day's price. Simulated trades are labelled "Simulated" everywhere and never change cash or holdings of real money.
   **Conflict to resolve:** the brief says signals never create a transaction, and real holdings are entered by hand. If every portfolio simulates, a real portfolio would receive simulated trades, which mixes simulated and real history. Proposed resolution: simulation is a per-portfolio switch, and simulated trades are kept in a separate ledger that never mixes with recorded transactions. Confirm.
6. **Charting library: TradingView Lightweight Charts, approved.** Attribution notice required; checked from the licence text when added in Phase 2.

### Open
None blocking Phase 1a.

### Decided (Phase 1b direction)
- **Multiple portfolios are the top-level unit.** Home shows a snapshot of all portfolios, with a combined total. Accounts sit inside a portfolio.
- **Strategy = named settings per portfolio.** A strategy has a name, a description, a default position size, and a universe. Each portfolio uses one strategy. Simulation runs per portfolio with that portfolio's settings. Real portfolios keep the strategy label so they can be compared. The app does not generate signals from strategies.

- **Each portfolio has a trigger.** A trigger decides when that portfolio's cycle runs (for simulations: a simulated step; for real portfolios: a review prompt, never an order). Launch types:
  - Schedule: daily after market close; weekly or custom (cron-style).
  - Event: price move beyond a set percentage in a day; signal or decision change.
  - Webhook: an event with a description, sent by an external caller. The receiver listens only on 127.0.0.1, requires a token set in an environment variable, and rejects requests with a foreign Origin or Host. Nothing is exposed to the network. Only a local process, or you by forwarding a port yourself, can reach it.
  - Event triggers that need price or signal data stay simulated until those providers are connected.

### Open questions carried forward
7. **Pre-2017 FX (blocks Phase 2e for historical CAD/USD).** If Bank of Canada data through Frankfurter starts in 2017, what should fill earlier dates: another source you approve, or the earliest available rate marked as approximate?
8. **Benchmark data (blocks Phase 5b).** Accepted fallback (see decision 5) if `^SP500TR` is unavailable.
9. **Charting library: approved** (TradingView Lightweight Charts, decision 6).
10. **Serving the frontend (confirm).** One process: FastAPI serves the built frontend on 127.0.0.1, with a single run command. The alternative is two processes with the Vite dev server, which doesn't meet "single command". Confirm the first.
11. **Migration tool (confirm).** Add Alembic and Ruff as dependencies. Approve?
12. **Tax (blocks Phase 5d).** Which jurisdiction's rules should the flags follow? I assume Canada (ACB, superficial losses, Norbert's gambit). The app only flags these for your review.
13. **Yahoo and provider terms (blocks Phase 2e).** Yahoo's terms and provider licences may restrict personal use or storage. I have not read them. Phase 2 will read them. Do you need the app to store fetched data beyond a personal cache?
14. **Phase split (confirm).** Approve the sub-phase split in § 8, or tell me which sub-phases to combine or split further.

1. **Git (blocks branch work).** The project is not a git repository. Shall I run `git init` in this folder and create a branch, `redesign/phase-0`? I would not commit anything until you approve.
2. **Sample data (blocks Phase 2).** The current database holds sample portfolios and one sample trade. Shall I (a) move them to a demo database, used only by an explicit demo mode, and start a clean user database, or (b) delete them? My recommendation is (a).
3. **Simulation versus "signals never create transactions" (blocks Phase 6).** The simulation auto-executes decisions into simulated trades. The brief says signals must never create a transaction. My proposal: keep simulation as a separate, demo-only feature that never touches real portfolios, and never use it for signals. Do you agree, or should simulation be removed?
4. **Decision service (blocks Phase 6a).** The current decision service is an assumed contract that does not exist yet. Is it the same thing as the brief's signal provider, or a separate service? I recommend removing the HOLD stub. Without a configured service, the watchlist will show "not configured" instead of HOLD.
5. **Base currency (confirm).** CAD as the default base currency, as stated in the brief. Confirm.
6. **Cost basis (confirm).** ACB as the default for Canadian accounts, with FIFO selectable. Confirm.
7. **Pre-2017 FX (blocks Phase 2e for historical CAD/USD).** If Bank of Canada data through Frankfurter starts in 2017, what should fill earlier dates: another source you approve, or the earliest available rate marked as approximate?
8. **Benchmark (blocks Phase 5b).** If `^SP500TR` isn't available through yfinance, may the default benchmark be `^GSPC` labelled as price-only? Or do you want another total-return source?
9. **Charting library (blocks Phase 1b).** Approve one of: TradingView Lightweight Charts, uPlot, or another you prefer. I'll compare licences and bundle size in Phase 1.
10. **Serving the frontend (confirm).** One process: FastAPI serves the built frontend on 127.0.0.1, with a `make run` or equivalent command. The alternative is two processes with the Vite dev server, which doesn't meet "single command". Confirm the first.
11. **Migration tool (confirm).** Add Alembic and Ruff as dependencies. Approve?
12. **Tax (blocks Phase 5d).** Which jurisdiction's rules should the flags follow? I assume Canada (ACB, superficial losses, Norbert's gambit). The app only flags these for your review.
13. **Yahoo and provider terms (blocks Phase 2e).** Yahoo's terms and provider licences may restrict personal use or storage. I have not read them. Phase 2 will read them. Do you need the app to store fetched data beyond a personal cache?
14. **Phase split (confirm).** Approve the sub-phase split in § 8, or tell me which sub-phases to combine or split further.

## 10. Risks and how they are handled

| Risk | Handling |
|---|---|
| Price basis mixing corrupts valuations | Basis stored on every price; valuations reject mixed bases; verification in Phase 2e |
| Provider breaks or rate-limits (yfinance is unofficial) | Adapter isolation, fallback, cache, visible staleness and fetch log; the app keeps working offline |
| Float rounding in migrated money | Decimal throughout; migration test compares every converted value |
| Data loss during migration | Backup before every migration; restore tested; downgrade per revision |
| Scope too large for review | Sub-phases in § 8; each stops for approval |
| Tax treatment wrong | Flags only, marked for your review; no tax calculation claimed as final |
| Performance at 10,000+ transactions | Snapshots cached and rebuildable; benchmark added in Phase 3e |
| Frontend chart library licence or size | Compared and approved in Phase 1 before use |
