from datetime import date

import pytest

from app.portfolio_math import (
    add_to_position,
    benchmark_return,
    compute_metrics,
    realized_pnl_on_sell,
)


def test_buy_fee_is_included_in_average_cost():
    qty, avg = add_to_position(old_qty=0.0, old_avg=0.0, qty=10, price=10.0, fee=5.0)
    assert qty == 10
    assert avg == pytest.approx(10.5)  # (10*10 + 5) / 10


def test_buy_into_existing_position_blends_average_cost():
    qty, avg = add_to_position(old_qty=10, old_avg=10.0, qty=10, price=20.0, fee=0.0)
    assert qty == 20
    assert avg == pytest.approx(15.0)


def test_realized_pnl_on_sell_subtracts_fee():
    assert realized_pnl_on_sell(avg_cost=10.0, quantity=10, price=12.0, fee=2.0) == pytest.approx(18.0)


def test_realized_pnl_can_be_a_loss():
    assert realized_pnl_on_sell(avg_cost=10.0, quantity=10, price=8.0, fee=0.0) == pytest.approx(-20.0)


def test_max_drawdown_is_peak_to_trough_decline():
    dates = [date(2026, 1, d) for d in (1, 2, 3, 4)]
    totals = [100.0, 120.0, 90.0, 110.0]
    m = compute_metrics(list(zip(dates, totals, strict=True)), starting_cash=100.0)
    assert m["max_drawdown_pct"] == pytest.approx(-25.0)  # 120 -> 90


def test_cagr_for_two_years_doubling_root():
    # 100 -> 121 over exactly 730 days is 10% a year
    series = [(date(2026, 1, 1), 100.0), (date(2028, 1, 1), 121.0)]
    m = compute_metrics(series, starting_cash=100.0)
    assert m["cagr_pct"] == pytest.approx(10.0, abs=0.05)


def test_return_pct_uses_last_value():
    series = [(date(2026, 1, 1), 100.0), (date(2026, 1, 2), 110.0)]
    m = compute_metrics(series, starting_cash=100.0)
    assert m["return_pct"] == pytest.approx(10.0)


def test_volatility_is_zero_for_constant_growth():
    series = [(date(2026, 1, d), 100.0 * (1.01**i)) for i, d in enumerate(range(1, 11))]
    m = compute_metrics(series, starting_cash=100.0)
    assert float(m["volatility_pct"]) == pytest.approx(0.0, abs=1e-9)


def test_metrics_are_none_with_fewer_than_two_points():
    m = compute_metrics([(date(2026, 1, 1), 100.0)], starting_cash=100.0)
    assert m["cagr_pct"] is None
    assert m["volatility_pct"] is None


def test_benchmark_return_between_two_prices():
    assert benchmark_return(4500.0, 4950.0) == pytest.approx(10.0)


def test_benchmark_return_is_none_when_a_price_is_missing():
    assert benchmark_return(None, 4950.0) is None
    assert benchmark_return(4500.0, None) is None
