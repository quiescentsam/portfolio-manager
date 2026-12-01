from datetime import date
from decimal import Decimal

import pytest

from app.models import Holding, Portfolio, Trade
from app.trading import record_manual_trade


def make_real(session, cash=Decimal("10000")):
    p = Portfolio(
        name="Real",
        kind="real",
        starting_cash=cash,
        cash=cash,
        start_date=date(2026, 1, 1),
        end_date=None,
        current_date=date(2026, 1, 1),
        position_pct=Decimal("0.10"),
        universe="",
        status="active",
        last_error=None,
    )
    session.add(p)
    session.commit()
    return p


def test_manual_buy_debits_cash_including_fee_and_creates_holding(session_factory):
    with session_factory() as s:
        p = make_real(s)
        record_manual_trade(s, p.id, side="BUY", symbol="AAPL", quantity=10, price=100.0, fee=5.0, on=date(2026, 1, 2))
        p = s.get(Portfolio, p.id)
        assert p.cash == pytest.approx(10_000 - 1_000 - 5)
        h = s.query(Holding).filter_by(portfolio_id=p.id, symbol="AAPL").one()
        assert h.quantity == 10
        assert h.avg_cost == pytest.approx(100.5)
        t = s.query(Trade).filter_by(portfolio_id=p.id).one()
        assert t.source == "manual"
        assert t.fee == 5.0


def test_manual_sell_records_realized_pnl_and_closes_position(session_factory):
    with session_factory() as s:
        p = make_real(s)
        record_manual_trade(s, p.id, side="BUY", symbol="AAPL", quantity=10, price=10.0, fee=0.0, on=date(2026, 1, 2))
        record_manual_trade(s, p.id, side="SELL", symbol="AAPL", quantity=10, price=12.0, fee=2.0, on=date(2026, 1, 3))
        sell = s.query(Trade).filter_by(portfolio_id=p.id, side="SELL").one()
        assert sell.realized_pnl == pytest.approx(18.0)
        assert s.query(Holding).filter_by(portfolio_id=p.id).count() == 0
        assert s.get(Portfolio, p.id).cash == pytest.approx(10_000 - 100 + 120 - 2)


def test_sell_more_than_held_is_rejected(session_factory):
    with session_factory() as s:
        p = make_real(s)
        record_manual_trade(s, p.id, side="BUY", symbol="AAPL", quantity=5, price=10.0, fee=0.0, on=date(2026, 1, 2))
        with pytest.raises(ValueError, match="holds 5"):
            record_manual_trade(
                s, p.id, side="SELL", symbol="AAPL", quantity=6, price=10.0, fee=0.0, on=date(2026, 1, 3)
            )


def test_buy_beyond_cash_is_rejected(session_factory):
    with session_factory() as s:
        p = make_real(s, cash=Decimal("500"))
        with pytest.raises(ValueError, match="insufficient cash"):
            record_manual_trade(
                s, p.id, side="BUY", symbol="AAPL", quantity=10, price=100.0, fee=0.0, on=date(2026, 1, 2)
            )


def test_manual_trades_are_rejected_for_simulation_portfolios(session_factory):
    with session_factory() as s:
        p = make_real(s)
        p.kind = "simulation"
        s.commit()
        with pytest.raises(ValueError, match="real portfolios"):
            record_manual_trade(
                s, p.id, side="BUY", symbol="AAPL", quantity=1, price=10.0, fee=0.0, on=date(2026, 1, 2)
            )


def test_scheduler_tick_ignores_real_portfolios(session_factory):
    import asyncio

    from app.simulator import tick
    from tests.conftest import FakeDecisionClient, FakePriceProvider

    decisions = FakeDecisionClient()
    with session_factory() as s:
        p = make_real(s)
        asyncio.run(tick(s, p.id, decisions, FakePriceProvider()))
        assert decisions.calls == []
        assert s.get(Portfolio, p.id).current_date == date(2026, 1, 1)


def test_non_stock_symbol_is_rejected(session_factory):
    with session_factory() as s:
        p = make_real(s)
        with pytest.raises(ValueError, match="stock ticker"):
            record_manual_trade(
                s, p.id, side="BUY", symbol="btc-usd", quantity=1, price=10.0, fee=0.0, on=date(2026, 1, 2)
            )
