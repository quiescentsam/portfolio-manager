from datetime import date
from decimal import Decimal

import pytest

from app.ledger_service import add_transaction, default_account, derive
from app.models import Portfolio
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
    acct = default_account(session, p)
    add_transaction(
        session,
        p.id,
        {"type": "opening_balance", "date": date(2026, 1, 1), "account_id": acct.id, "currency": "CAD", "amount": cash},
    )
    return p


def test_manual_buy_debits_cash_including_fee_and_creates_holding(session_factory):
    with session_factory() as s:
        p = make_real(s)
        record_manual_trade(s, p.id, side="BUY", symbol="AAPL", quantity=10, price=100, fee=5.0, on=date(2026, 1, 2))
        state = derive(s, p.id)
        assert sum(state.cash.values()) == Decimal("10000") - Decimal("1000") - Decimal("5")
        pos = next(v for (_a, sym), v in state.holdings.items() if sym == "AAPL")
        assert pos.quantity == 10
        assert pos.avg_cost == Decimal("100.5")


def test_manual_sell_records_realized_pnl_and_closes_position(session_factory):
    with session_factory() as s:
        p = make_real(s)
        record_manual_trade(s, p.id, side="BUY", symbol="AAPL", quantity=10, price=10.0, fee=0.0, on=date(2026, 1, 2))
        sell = record_manual_trade(
            s, p.id, side="SELL", symbol="AAPL", quantity=10, price=12.0, fee=2.0, on=date(2026, 1, 3)
        )
        state = derive(s, p.id)
        assert state.tx_realized[sell.id] == Decimal("18")
        assert not any(sym == "AAPL" for (_a, sym) in state.holdings)
        assert sum(state.cash.values()) == Decimal("10000") - Decimal("100") + Decimal("120") - Decimal("2")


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
