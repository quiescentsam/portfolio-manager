import asyncio
from datetime import date
from decimal import Decimal

from app.models import Action, Decision, Holding, Portfolio, Snapshot, Trade
from app.simulator import tick
from tests.conftest import FakeDecisionClient, FakePriceProvider


def make_portfolio(session, **overrides):
    values = dict(
        name="Test",
        starting_cash=Decimal("10000"),
        cash=Decimal("10000"),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 3),
        current_date=date(2026, 1, 1),
        position_pct=Decimal("0.10"),
        universe="AAPL",
        status="active",
        last_error=None,
    )
    values.update(overrides)
    p = Portfolio(**values)
    session.add(p)
    session.commit()
    return p


def run(coro):
    return asyncio.run(coro)


def test_buy_decision_creates_trade_holding_and_snapshot(session_factory):
    decisions = FakeDecisionClient({("2026-01-02", "AAPL"): (Action.BUY, "Momentum")})
    prices = FakePriceProvider({("AAPL", "2026-01-02"): 50.0})
    with session_factory() as s:
        p = make_portfolio(s)
        run(tick(s, p.id, decisions, prices))

        p = s.get(Portfolio, p.id)
        assert p.current_date == date(2026, 1, 2)
        assert p.cash == 9_000.0

        holding = s.query(Holding).filter_by(portfolio_id=p.id, symbol="AAPL").one()
        assert holding.quantity == 20.0

        trade = s.query(Trade).filter_by(portfolio_id=p.id).one()
        assert (trade.side, trade.price, trade.reason) == ("BUY", 50.0, "Momentum")

        snap = s.query(Snapshot).filter_by(portfolio_id=p.id).one()
        assert snap.total_value == 10_000.0  # 9000 cash + 20 * 50


def test_decision_is_recorded_even_when_no_trade(session_factory):
    decisions = FakeDecisionClient({("2026-01-02", "AAPL"): (Action.HOLD, "Wait")})
    prices = FakePriceProvider({("AAPL", "2026-01-02"): 50.0})
    with session_factory() as s:
        p = make_portfolio(s)
        run(tick(s, p.id, decisions, prices))
        d = s.query(Decision).filter_by(portfolio_id=p.id).one()
        assert (d.symbol, d.decision, d.reasoning) == ("AAPL", "HOLD", "Wait")
        assert s.query(Trade).count() == 0


def test_missing_price_skips_trade_but_keeps_decision(session_factory):
    decisions = FakeDecisionClient({("2026-01-02", "AAPL"): (Action.BUY, "Momentum")})
    prices = FakePriceProvider({})  # no price for AAPL
    with session_factory() as s:
        p = make_portfolio(s)
        run(tick(s, p.id, decisions, prices))
        assert s.query(Trade).count() == 0
        assert s.get(Portfolio, p.id).cash == 10_000.0
        assert s.query(Decision).filter_by(portfolio_id=p.id).count() == 1


def test_reaching_end_date_completes_portfolio(session_factory):
    decisions = FakeDecisionClient()
    prices = FakePriceProvider()
    with session_factory() as s:
        p = make_portfolio(s, current_date=date(2026, 1, 2))
        run(tick(s, p.id, decisions, prices))
        p = s.get(Portfolio, p.id)
        assert p.current_date == date(2026, 1, 3)
        assert p.status == "completed"


def test_completed_portfolio_is_not_ticked(session_factory):
    decisions = FakeDecisionClient()
    prices = FakePriceProvider()
    with session_factory() as s:
        p = make_portfolio(s, status="completed", current_date=date(2026, 1, 3))
        run(tick(s, p.id, decisions, prices))
        assert decisions.calls == []


def test_decision_service_failure_leaves_portfolio_unchanged_and_records_error(session_factory):
    decisions = FakeDecisionClient(fail=True)
    prices = FakePriceProvider()
    with session_factory() as s:
        p = make_portfolio(s)
        run(tick(s, p.id, decisions, prices))
        p = s.get(Portfolio, p.id)
        assert p.current_date == date(2026, 1, 1)
        assert p.status == "active"
        assert "decision service down" in p.last_error
        assert s.query(Snapshot).count() == 0


def test_sell_closes_existing_position(session_factory):
    decisions = FakeDecisionClient(
        {
            ("2026-01-02", "AAPL"): (Action.BUY, "in"),
            ("2026-01-03", "AAPL"): (Action.SELL, "out"),
        }
    )
    prices = FakePriceProvider({("AAPL", "2026-01-02"): 50.0, ("AAPL", "2026-01-03"): 60.0})
    with session_factory() as s:
        p = make_portfolio(s)
        run(tick(s, p.id, decisions, prices))  # day 1 -> 2, BUY
        run(tick(s, p.id, decisions, prices))  # day 2 -> 3, SELL, also completes

        p = s.get(Portfolio, p.id)
        assert p.status == "completed"
        assert s.query(Holding).filter_by(portfolio_id=p.id).count() == 0
        assert p.cash == 10_000.0 + 20 * (60.0 - 50.0)
