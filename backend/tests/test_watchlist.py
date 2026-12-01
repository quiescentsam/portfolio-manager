from datetime import date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.ledger_service import add_transaction, default_account
from app.main import create_app
from app.models import Portfolio, SymbolQuote, WatchlistItem
from app.trading import record_manual_trade
from app.watchlist import backfill_from_trades, performance
from tests.conftest import FakeDecisionClient, FakePriceProvider


def make_real(session, name="Real"):
    p = Portfolio(
        name=name,
        kind="real",
        starting_cash=Decimal("10000"),
        cash=Decimal("10000"),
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
        {
            "type": "opening_balance",
            "date": date(2026, 1, 1),
            "account_id": acct.id,
            "currency": "CAD",
            "amount": Decimal("10000"),
        },
    )
    return p


def watched(session, symbol):
    return session.query(WatchlistItem).filter_by(symbol=symbol).one_or_none()


def test_a_buy_adds_the_stock_to_the_watchlist_dated_to_the_buy(session_factory):
    with session_factory() as s:
        p = make_real(s)
        record_manual_trade(s, p.id, side="BUY", symbol="AAPL", quantity=2, price=100, fee=0, on=date(2026, 3, 4))
        item = watched(s, "AAPL")
        assert item is not None
        assert item.added_on == date(2026, 3, 4)


def test_selling_does_not_add_and_selling_out_does_not_remove(session_factory):
    with session_factory() as s:
        p = make_real(s)
        record_manual_trade(s, p.id, side="BUY", symbol="MSFT", quantity=1, price=100, fee=0, on=date(2026, 3, 4))
        record_manual_trade(s, p.id, side="SELL", symbol="MSFT", quantity=1, price=110, fee=0, on=date(2026, 3, 5))
        assert watched(s, "MSFT") is not None  # stays on the list after the holding is gone


def test_the_earliest_buy_date_is_kept(session_factory):
    with session_factory() as s:
        p = make_real(s)
        record_manual_trade(s, p.id, side="BUY", symbol="NVDA", quantity=1, price=100, fee=0, on=date(2026, 5, 10))
        record_manual_trade(s, p.id, side="BUY", symbol="NVDA", quantity=1, price=100, fee=0, on=date(2026, 5, 2))
        assert watched(s, "NVDA").added_on == date(2026, 5, 2)


def test_editing_a_transaction_into_a_buy_watches_the_stock(session_factory):
    from app.ledger_service import update_transaction

    with session_factory() as s:
        p = make_real(s)
        row = add_transaction(
            s, p.id, {"type": "dividend", "date": date(2026, 2, 1), "account_id": default_account(s, p).id,
                      "currency": "CAD", "amount": Decimal("5"), "symbol": "TD"}
        )
        assert watched(s, "TD") is None
        update_transaction(s, row.id, {"type": "buy", "quantity": Decimal("1"), "price": Decimal("50")})
        assert watched(s, "TD").added_on == date(2026, 2, 1)


def test_backfill_watches_stocks_already_bought(session_factory):
    with session_factory() as s:
        p = make_real(s)
        tx = record_manual_trade(s, p.id, side="BUY", symbol="ZZZ", quantity=1, price=10, fee=0, on=date(2026, 4, 1))
        s.delete(watched(s, "ZZZ"))
        s.commit()
        assert backfill_from_trades(s) == 1
        assert watched(s, "ZZZ").added_on == date(2026, 4, 1)
        assert tx.id


class _Series:
    """Minimal price source: history returns the same closes the file would."""

    def __init__(self, closes):
        self._closes = closes

    def history(self, symbol):
        return sorted((date.fromisoformat(d), c) for (s, d), c in self._closes.items() if s == symbol)


def test_performance_measures_the_last_day_and_the_change_since_added(session_factory):
    prices = FakePriceProvider(
        {("AAPL", "2026-06-01"): 100.0, ("AAPL", "2026-06-02"): 110.0, ("AAPL", "2026-06-03"): 99.0}
    )
    with session_factory() as s:
        from app.watchlist import price_series

        series = price_series(s, "AAPL", prices)
        out = performance(series, date(2026, 6, 1))
        assert out["price"] == Decimal("99.0")
        assert out["price_date"] == "2026-06-03"
        assert round(out["day_change_pct"], 2) == Decimal("-10.00")
        assert round(out["since_added_pct"], 2) == Decimal("-1.00")


def test_stored_quotes_are_part_of_the_price_history(session_factory):
    from app.watchlist import price_series

    prices = FakePriceProvider({("AAPL", "2026-06-01"): 100.0})
    with session_factory() as s:
        s.add(SymbolQuote(symbol="AAPL", as_of=datetime(2026, 6, 2, 15, 0), close=Decimal("120")))
        s.commit()
        out = performance(price_series(s, "AAPL", prices), date(2026, 6, 1))
        assert out["price"] == Decimal("120")
        assert round(out["since_added_pct"], 2) == Decimal("20.00")


def test_stock_with_no_prices_shows_empty_performance():
    out = performance([], date(2026, 6, 1))
    assert out["price"] is None and out["since_added_pct"] is None


@pytest.fixture
def client():
    prices = FakePriceProvider({("AAPL", "2026-06-01"): 100.0, ("AAPL", "2026-06-02"): 110.0})
    app = create_app(
        database_url="sqlite://",
        decision_client=FakeDecisionClient(fail=True),
        price_provider=prices,
        scheduler_enabled=False,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


def test_watchlist_endpoint_shows_performance_even_when_the_decision_service_is_down(client):
    client.post("/watchlist", json={"symbol": "aapl"})
    rows = client.get("/watchlist").json()
    assert len(rows) == 1
    row = rows[0]
    assert row["symbol"] == "AAPL"
    assert row["price"] == 110.0
    assert "Decision service unavailable" in row["error"]
    assert "day_change_pct" in row and "since_added_pct" in row
