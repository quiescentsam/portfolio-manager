from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.ledger_service import add_transaction, default_account
from app.main import create_app
from app.models import Portfolio, SymbolQuote
from app.quotes import refresh_now, refresh_plan, refresh_scheduled
from app.trading import record_manual_trade
from app.valuation import latest_price
from tests.conftest import FakeDecisionClient, FakePriceProvider

T0 = datetime(2026, 6, 1, 10, 0)


class CountingProvider:
    """Records every fetch. The price rises by one per day so each day's close is distinct."""

    def __init__(self, closes=None):
        self.calls: list[tuple[str, date]] = []
        self.closes = closes or {}

    def get_close(self, symbol, on):
        self.calls.append((symbol, on))
        if symbol in self.closes:
            return self.closes[symbol]
        return Decimal(100) + Decimal(on.day)

    def bars(self, symbol):
        return []

    def history(self, symbol):
        return []


def make_real(session, name, schedule, cash=Decimal("10000")):
    p = Portfolio(
        name=name,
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
        price_refresh=schedule,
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


def buy(session, p, symbol, qty=10):
    record_manual_trade(session, p.id, side="BUY", symbol=symbol, quantity=qty, price=100, fee=0, on=date(2026, 1, 2))


def test_symbol_held_by_two_portfolios_is_fetched_once_at_the_most_frequent_schedule(session_factory):
    provider = CountingProvider()
    with session_factory() as s:
        a = make_real(s, "A", "daily")
        b = make_real(s, "B", "hourly")
        buy(s, a, "AAPL")
        buy(s, b, "AAPL")
        plan = refresh_plan(s, [a, b])
        assert plan["AAPL"]["interval"] == 60  # hourly beats daily

        first = refresh_scheduled(s, provider, T0)
        assert first["fetched"] == ["AAPL"]
        assert len(provider.calls) == 1  # one fetch for two portfolios
        assert sorted(first["snapshots"]) == [a.id, b.id]  # both real portfolios updated

        later = refresh_scheduled(s, provider, T0 + timedelta(minutes=30))
        assert later["not_due"] == ["AAPL"]
        assert len(provider.calls) == 1

        due = refresh_scheduled(s, provider, T0 + timedelta(minutes=61))
        assert due["fetched"] == ["AAPL"]
        assert len(provider.calls) == 2


def test_manual_portfolio_is_not_refreshed_by_the_schedule_only_on_request(session_factory):
    provider = CountingProvider()
    with session_factory() as s:
        m = make_real(s, "Manual", "manual")
        buy(s, m, "MSFT")
        assert refresh_scheduled(s, provider, T0)["fetched"] == []
        assert provider.calls == []

        now = refresh_now(s, provider, T0, m)
        assert now["fetched"] == ["MSFT"]
        assert now["snapshots"] == [m.id]


def test_stored_quote_is_used_for_that_day_and_not_for_others(session_factory):
    provider = CountingProvider({"AAPL": Decimal("120")})
    with session_factory() as s:
        a = make_real(s, "A", "daily")
        buy(s, a, "AAPL")
        refresh_scheduled(s, provider, T0)
        assert latest_price(s, a.id, "AAPL", date(2026, 6, 1), None) == Decimal("120")
        # A different day has no stored quote, so the last trade price is used
        assert latest_price(s, a.id, "AAPL", date(2026, 6, 2), None) == Decimal("100")


def test_refresh_takes_the_latest_quote_when_one_exists(session_factory):
    provider = CountingProvider({"AAPL": Decimal("120")})
    with session_factory() as s:
        a = make_real(s, "A", "daily")
        buy(s, a, "AAPL")
        refresh_scheduled(s, provider, T0)
        s.add(SymbolQuote(symbol="AAPL", as_of=datetime(2026, 6, 1, 15, 0), close=Decimal("125")))
        s.commit()
        assert latest_price(s, a.id, "AAPL", date(2026, 6, 1), None) == Decimal("125")


@pytest.fixture
def client():
    decisions = FakeDecisionClient({})
    prices = FakePriceProvider({('AAPL', '2026-01-02'): 120.0})
    app = create_app(
        database_url="sqlite://",
        decision_client=decisions,
        price_provider=prices,
        scheduler_enabled=False,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


def _real(client):
    body = {"name": "Real", "kind": "real", "starting_cash": 10000, "start_date": "2026-01-01"}
    r = client.post("/portfolios", json=body)
    assert r.status_code == 201
    return r.json()["id"]


def test_new_portfolios_default_to_daily_and_schedule_can_be_changed(client):
    pid = _real(client)
    assert client.get(f"/portfolios/{pid}").json()["price_refresh"] == "daily"

    r = client.patch(f"/portfolios/{pid}/price-refresh", json={"schedule": "every_15_min"})
    assert r.status_code == 200
    assert r.json() == {"price_refresh": "every_15_min", "minutes": 15}
    assert client.get(f"/portfolios/{pid}").json()["price_refresh"] == "every_15_min"


def test_unknown_schedule_is_rejected(client):
    pid = _real(client)
    r = client.patch(f"/portfolios/{pid}/price-refresh", json={"schedule": "weekly"})
    assert r.status_code == 422


def test_schedule_on_missing_portfolio_is_404(client):
    r = client.patch("/portfolios/999/price-refresh", json={"schedule": "hourly"})
    assert r.status_code == 404


def test_refresh_now_endpoint_fetches_held_symbols(client):
    pid = _real(client)
    trade = {"side": "BUY", "symbol": "AAPL", "quantity": 1, "price": 100, "fee": 0, "date": "2026-01-02"}
    client.post(f"/portfolios/{pid}/trades", json=trade)
    r = client.post(f"/portfolios/{pid}/refresh-prices")
    assert r.status_code == 200
    assert r.json()["fetched"] == ["AAPL"]
    rows = client.get(f"/portfolios/{pid}").json()["quotes"]
    assert rows[0]["symbol"] == "AAPL"
    assert rows[0]["interval_minutes"] == 1440
    assert rows[0]["shared_with"] == 1
    assert rows[0]["as_of"] is not None
