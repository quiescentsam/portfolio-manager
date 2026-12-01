import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import Action
from tests.conftest import FakeDecisionClient, FakePriceProvider


@pytest.fixture
def client():
    decisions = FakeDecisionClient({("2026-01-02", "AAPL"): (Action.BUY, "Momentum")})
    prices = FakePriceProvider({("AAPL", "2026-01-02"): 50.0})
    app = create_app(
        database_url="sqlite://",
        decision_client=decisions,
        price_provider=prices,
        scheduler_enabled=False,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


def new_portfolio(client, **overrides):
    body = {
        "name": "Momentum A",
        "starting_cash": 10000,
        "start_date": "2026-01-01",
        "end_date": "2026-01-10",
        "position_pct": 0.10,
        "universe": ["AAPL"],
    }
    body.update(overrides)
    return client.post("/portfolios", json=body)


def test_create_and_list_portfolios_shows_snapshot(client):
    r = new_portfolio(client)
    assert r.status_code == 201
    pid = r.json()["id"]

    listed = client.get("/portfolios").json()
    assert len(listed) == 1
    row = listed[0]
    assert row["id"] == pid
    assert row["name"] == "Momentum A"
    assert row["total_value"] == 10000.0
    assert row["return_pct"] == 0.0
    assert row["status"] == "active"


def test_create_rejects_end_before_start(client):
    assert new_portfolio(client, end_date="2025-12-01").status_code == 422


def test_create_rejects_empty_universe(client):
    assert new_portfolio(client, universe=[]).status_code == 422


def test_manual_tick_then_detail_shows_holdings_decisions_trades_and_snapshots(client):
    pid = new_portfolio(client).json()["id"]

    assert client.post(f"/portfolios/{pid}/tick").status_code == 200

    detail = client.get(f"/portfolios/{pid}").json()
    assert detail["current_date"] == "2026-01-02"
    assert detail["cash"] == 9000.0
    holding = detail["holdings"][0]
    assert {k: holding[k] for k in ("symbol", "quantity", "avg_cost")} == {
        "symbol": "AAPL",
        "quantity": 20.0,
        "avg_cost": 50.0,
    }
    assert detail["decisions"][0]["decision"] == "BUY"
    assert detail["decisions"][0]["reasoning"] == "Momentum"
    assert detail["trades"][0]["side"] == "BUY"
    assert detail["snapshots"][0]["total_value"] == 10000.0


def test_list_reflects_value_after_tick(client):
    pid = new_portfolio(client).json()["id"]
    client.post(f"/portfolios/{pid}/tick")
    row = client.get("/portfolios").json()[0]
    assert row["total_value"] == 10000.0  # 9000 cash + 20 * 50


def test_unknown_portfolio_is_404(client):
    assert client.get("/portfolios/999").status_code == 404
    assert client.post("/portfolios/999/tick").status_code == 404
