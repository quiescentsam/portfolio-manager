# Portfolio Tracker Features: Design

Written for: engineers building and maintaining this app.

## Intent

Extend the simulation app into a portfolio tracker for **stocks only**, covering both simulation portfolios (decisions executed by the scheduler) and real portfolios (holdings the user records by hand).

This app still makes no buy/sell decisions. The decision service does. For real portfolios, the user enters trades they made themselves.

## Scope

In:
- Portfolio `kind`: `simulation` or `real`.
- Manual trade entry for real portfolios, with fees.
- Realized and unrealized P&L per holding (average cost).
- Portfolio metrics: CAGR, max drawdown, annualized volatility.
- Benchmark comparison against `^GSPC` over the same period.
- Allocation table by holding weight, with cash.
- Watchlist of stocks not held, showing the latest decision and reasoning.
- CSV export of trades and value history.

Out (deferred): dividends, sector allocation, CSV import, price alerts, currencies other than USD.

## Stock-only rule

- Symbols must match the US ticker format `^[A-Z]{1,5}(\.[A-Z])?$`.
- Limitation: format checking cannot detect ETFs, funds, or ADRs. Blocking those needs a security-type reference list, which we don't have yet.
- The benchmark `^GSPC` is a reference index and is never held or traded.

## Data model changes

- `portfolios.kind`: `simulation` | `real`. Real portfolios have `end_date` NULL and never complete. `current_date` is the date of the latest recorded valuation.
- `trades.source`: `simulation` | `manual`.
- `trades.fee`: float, default 0.
- `trades.realized_pnl`: float, set on SELL, default 0.
- `watchlist` table: `symbol` (unique).

## Accounting rules

- BUY: `amount = quantity * price`. Cash decreases by `amount + fee`. Reject if cash is insufficient. Average cost updates to `(old_qty*old_avg + amount + fee) / new_qty`, so fees are included in cost.
- SELL: quantity must not exceed the held quantity. Proceeds = `amount - fee`. Realized P&L = `(price - avg_cost) * quantity - fee`. Closing the position removes the holding.
- Simulated trades use fee 0.
- Unrealized P&L per holding = `(latest_price - avg_cost) * quantity`.
- Latest price for valuation: the price file when one exists for the date, otherwise the last trade price for that symbol.

## Metrics

- Source: the `snapshots` series (total value per recorded date).
- Return = last total / starting cash - 1.
- CAGR = `(end/start) ^ (365 / calendar_days) - 1`. Needs at least 2 snapshots and a positive span.
- Max drawdown = largest peak-to-trough decline in total value, as a negative percent.
- Volatility = standard deviation of period returns * sqrt(periods per year). Periods per year = observed periods / years spanned. This avoids inflating volatility with weekend zero-return days.
- Benchmark return = `GSPC(end)/GSPC(start) - 1` using the price file, with the same start and end as the portfolio. Null if either price is missing.

## Watchlist

- `GET/POST /watchlist`, `DELETE /watchlist/{symbol}`.
- `GET /watchlist?as_of=YYYY-MM-DD` fetches decisions for the watched symbols from the decision service, as of that date (default: today), and returns each with its reasoning. If the service fails, each row carries an error.

## API additions

- `POST /portfolios` accepts `kind` (default `simulation`). `end_date` is required only for simulation portfolios.
- `POST /portfolios/{id}/trades` (real portfolios only): `side`, `symbol`, `quantity`, `price`, `fee`, `date`. Rejects sells above the held quantity and buys above available cash with 422.
- `GET /portfolios/{id}` adds `metrics`, `allocation`, and per-holding `unrealized_pnl`. Holdings also include `realized_pnl` per symbol.
- `GET /portfolios/{id}/export.csv`: trades then snapshots, as two CSV sections.

## UI additions

- Create form: a kind selector. End date is hidden for real portfolios.
- Detail: metrics tiles (CAGR, max drawdown, volatility, benchmark return), allocation table, P&L columns, a trade entry form for real portfolios, and an export link.
- Watchlist page, linked from the top bar.

## Left to the builder
- Exact SQL migration approach. The app creates tables on startup. Adding columns to an existing SQLite file needs a one-off migration, which the builder should write and note.
