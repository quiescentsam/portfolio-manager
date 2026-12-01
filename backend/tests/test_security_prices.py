from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import FakeDecisionClient, FakePriceProvider


def client_with(prices):
    app = create_app(
        database_url="sqlite://",
        decision_client=FakeDecisionClient(),
        price_provider=FakePriceProvider(prices),
        scheduler_enabled=False,
    )
    return TestClient(app, base_url="http://127.0.0.1:8000")


def test_no_price_file_says_so_and_returns_no_points():
    with client_with({}) as c:
        r = c.get("/securities/aapl/prices")
    assert r.status_code == 200
    body = r.json()
    assert body["symbol"] == "AAPL"
    assert body["available"] is False
    assert body["points"] == []
    assert "No price data for AAPL" in body["message"]


def test_available_prices_come_back_sorted_with_dates():
    prices = {("AAPL", "2026-01-05"): Decimal("110.5"), ("AAPL", "2026-01-02"): Decimal("100")}
    with client_with(prices) as c:
        body = c.get("/securities/AAPL/prices").json()
    assert body["available"] is True
    assert body["points"] == [
        {"date": "2026-01-02", "close": 100.0},
        {"date": "2026-01-05", "close": 110.5},
    ]


def test_invalid_symbol_is_refused():
    with client_with({}) as c:
        assert c.get("/securities/BTC-USD/prices").status_code == 422
