from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import FakeDecisionClient, FakePriceProvider


def client():
    app = create_app(
        database_url="sqlite://",
        decision_client=FakeDecisionClient(),
        price_provider=FakePriceProvider(),
        scheduler_enabled=False,
    )
    return TestClient(app, base_url="http://127.0.0.1:8000")


def test_detail_shows_cash_in_each_currency_and_the_cad_gain_split():
    with client() as c:
        pid = c.post(
            "/portfolios",
            json={"name": "US", "kind": "real", "starting_cash": 0.01, "start_date": "2026-01-01", "universe": []},
        ).json()["id"]
        acct = c.get(f"/portfolios/{pid}/accounts").json()[0]["id"]
        c.post(
            f"/portfolios/{pid}/transactions",
            json={
                "type": "opening_balance",
                "date": "2026-01-01",
                "account_id": acct,
                "currency": "USD",
                "amount": "1000",
            },
        )
        c.post(
            f"/portfolios/{pid}/transactions",
            json={
                "type": "buy",
                "date": "2026-01-02",
                "account_id": acct,
                "currency": "USD",
                "symbol": "AAPL",
                "quantity": "10",
                "price": "100",
                "fx_rate": "1.30",
            },
        )
        c.post(
            f"/portfolios/{pid}/transactions",
            json={
                "type": "sell",
                "date": "2026-02-01",
                "account_id": acct,
                "currency": "USD",
                "symbol": "AAPL",
                "quantity": "10",
                "price": "120",
                "fx_rate": "1.40",
            },
        )
        d = c.get(f"/portfolios/{pid}").json()

    assert d["cash_by_currency"] == {"CAD": 0.01, "USD": 1200.0}
    sell = next(t for t in d["trades"] if t["side"] == "SELL")
    assert sell["realized_cad"] == 380.0
    assert sell["price_effect_cad"] == 280.0
    assert sell["fx_effect_cad"] == 100.0
    assert sell["currency"] == "USD"
