"""Pure accounting and metric functions. No database or I/O here, so they are easy to test."""

from __future__ import annotations

import math
import statistics
from datetime import date


def add_to_position(*, old_qty: float, old_avg: float, qty: float, price: float, fee: float) -> tuple[float, float]:
    """Return (new_qty, new_avg_cost). Fees are part of cost basis."""
    new_qty = old_qty + qty
    new_avg = (old_qty * old_avg + qty * price + fee) / new_qty
    return new_qty, new_avg


def realized_pnl_on_sell(*, avg_cost: float, quantity: float, price: float, fee: float) -> float:
    return (price - avg_cost) * quantity - fee


def benchmark_return(start_price: float | None, end_price: float | None) -> float | None:
    """Percent return of the benchmark between two prices, or None if either is missing."""
    if start_price is None or end_price is None or start_price <= 0:
        return None
    return (end_price / start_price - 1) * 100


def compute_metrics(series: list[tuple[date, float]], starting_cash: float) -> dict:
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

    first_date, first_value = series[0]
    last_date, last_value = series[-1]
    values = [v for _, v in series]

    if starting_cash > 0:
        out["return_pct"] = (last_value / starting_cash - 1) * 100

    peak = values[0]
    worst = 0.0
    for v in values:
        peak = max(peak, v)
        if peak > 0:
            worst = min(worst, v / peak - 1)
    out["max_drawdown_pct"] = worst * 100

    days = (last_date - first_date).days
    if len(series) < 2 or days <= 0 or first_value <= 0 or last_value <= 0:
        return out

    years = days / 365
    out["cagr_pct"] = ((last_value / first_value) ** (1 / years) - 1) * 100

    returns = [values[i] / values[i - 1] - 1 for i in range(1, len(values)) if values[i - 1] > 0]
    if len(returns) >= 2:
        periods_per_year = len(returns) / years
        out["volatility_pct"] = statistics.stdev(returns) * math.sqrt(periods_per_year) * 100
    return out
