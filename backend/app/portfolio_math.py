"""Pure accounting and metric functions. Decimal throughout. No database or I/O here."""

from __future__ import annotations

import statistics
from decimal import Decimal

from app.money import to_decimal

ZERO = Decimal(0)
ONE = Decimal(1)
HUNDRED = Decimal(100)
DAYS_PER_YEAR = Decimal(365)


def add_to_position(*, old_qty, old_avg, qty, price, fee) -> tuple[Decimal, Decimal]:
    """Return (new_qty, new_avg_cost). Fees are part of cost basis."""
    old_qty, old_avg, qty, price, fee = (to_decimal(x) for x in (old_qty, old_avg, qty, price, fee))
    new_qty = old_qty + qty
    new_avg = (old_qty * old_avg + qty * price + fee) / new_qty
    return new_qty, new_avg


def realized_pnl_on_sell(*, avg_cost, quantity, price, fee) -> Decimal:
    avg_cost, quantity, price, fee = (to_decimal(x) for x in (avg_cost, quantity, price, fee))
    return (price - avg_cost) * quantity - fee


def benchmark_return(start_price, end_price) -> Decimal | None:
    """Percent return of the benchmark between two prices, or None if either is missing."""
    if start_price is None or end_price is None:
        return None
    start, end = to_decimal(start_price), to_decimal(end_price)
    if start <= 0:
        return None
    return (end / start - ONE) * HUNDRED


def compute_metrics(series, starting_cash) -> dict:
    """Metrics from a (date, total_value) series sorted by date.

    - return_pct: last value vs starting cash.
    - cagr_pct: compound annual growth from the first point to the last.
    - max_drawdown_pct: largest peak-to-trough fall (negative).
    - volatility_pct: stdev of period returns, annualized by observed periods per year.
      Annualizing from observed periods avoids counting weekends as flat days.
    """
    out = {"return_pct": None, "cagr_pct": None, "max_drawdown_pct": None, "volatility_pct": None}
    if not series:
        return out

    starting = to_decimal(starting_cash)
    points = [(d, to_decimal(v)) for d, v in series]
    first_date, first_value = points[0]
    last_date, last_value = points[-1]
    values = [v for _, v in points]

    if starting > 0:
        out["return_pct"] = (last_value / starting - ONE) * HUNDRED

    peak = values[0]
    worst = ZERO
    for v in values:
        peak = max(peak, v)
        if peak > 0:
            worst = min(worst, v / peak - ONE)
    out["max_drawdown_pct"] = worst * HUNDRED

    days = (last_date - first_date).days
    if len(points) < 2 or days <= 0 or first_value <= 0 or last_value <= 0:
        return out

    years = Decimal(days) / DAYS_PER_YEAR
    out["cagr_pct"] = ((last_value / first_value) ** (ONE / years) - ONE) * HUNDRED

    returns = [values[i] / values[i - 1] - ONE for i in range(1, len(values)) if values[i - 1] > 0]
    if len(returns) >= 2:
        periods_per_year = Decimal(len(returns)) / years
        out["volatility_pct"] = Decimal(statistics.stdev(returns)) * periods_per_year.sqrt() * HUNDRED
    return out
