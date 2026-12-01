import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import Action
from tests.conftest import FakeDecisionClient, FakePriceProvider


@pytest.fixture
def client():
    decisions = FakeDecisionClient(
        {
            ("2026-01-02", "AAPL"): (Action.BUY, "Momentum"),
            ("2026-06-01", "MSFT"): (Action.SELL, "Overvalued"),
        }
    )
    prices = FakePriceProvider(
        {
            ("AAPL", "2026-01-02"): 50.0,
            ("^GSPC", "2026-01-01"): 4500.0,
            ("^GSPC", "2026-01-10"): 4950.0,
        }
    )
    app = create_app(
        database_url="sqlite://",
        decision_client=decisions,
        price_provider=prices,
        scheduler_enabled=False,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


def create_real(client, **overrides):
    body = {
        "name": "My book",
        "kind": "real",
        "starting_cash": 10000,
        "start_date": "2026-01-01",
        "universe": [],
    }
    body.update(overrides)
    return client.post("/portfolios", json=body)


def test_real_portfolio_needs_no_end_date(client):
    r = create_real(client)
    assert r.status_code == 201
    assert r.json()["kind"] == "real"
    assert r.json()["end_date"] is None


def test_simulation_portfolio_still_requires_end_date(client):
    r = client.post(
        "/portfolios",
        json={"name": "Sim", "starting_cash": 1000, "start_date": "2026-01-01", "universe": ["AAPL"]},
    )
    assert r.status_code == 422


def test_manual_trade_endpoint_updates_detail_and_allocation(client):
    pid = create_real(client).json()["id"]
    r = client.post(
        f"/portfolios/{pid}/trades",
        json={"side": "BUY", "symbol": "aapl", "quantity": 10, "price": 100, "fee": 0, "date": "2026-01-02"},
    )
    assert r.status_code == 201

    detail = client.get(f"/portfolios/{pid}").json()
    assert detail["holdings"][0]["symbol"] == "AAPL"
    # The price file says AAPL closed at 50 on 2026-01-02, below the 100 paid: (50 - 100) * 10
    assert detail["holdings"][0]["unrealized_pnl"] == pytest.approx(-500.0)
    # Value = 10 * 50 = 500 in AAPL, plus 9000 cash = 9500 total
    assert detail["allocation"][0]["symbol"] == "AAPL"
    assert detail["allocation"][0]["weight_pct"] == pytest.approx(100.0 * 500 / 9500, rel=1e-3)


def test_invalid_manual_trade_returns_422(client):
    pid = create_real(client).json()["id"]
    r = client.post(
        f"/portfolios/{pid}/trades",
        json={"side": "SELL", "symbol": "AAPL", "quantity": 1, "price": 100, "fee": 0, "date": "2026-01-02"},
    )
    assert r.status_code == 422


def test_manual_trade_on_simulation_is_rejected(client):
    r = client.post(
        "/portfolios",
        json={
            "name": "Sim",
            "starting_cash": 1000,
            "start_date": "2026-01-01",
            "end_date": "2026-06-30",
            "universe": ["AAPL"],
        },
    )
    pid = r.json()["id"]
    r = client.post(
        f"/portfolios/{pid}/trades",
        json={"side": "BUY", "symbol": "AAPL", "quantity": 1, "price": 10, "fee": 0, "date": "2026-01-02"},
    )
    assert r.status_code == 422


def test_detail_includes_metrics_block(client):
    pid = create_real(client).json()["id"]
    detail = client.get(f"/portfolios/{pid}").json()
    assert set(detail["metrics"]) >= {
        "return_pct",
        "cagr_pct",
        "max_drawdown_pct",
        "volatility_pct",
        "benchmark_return_pct",
    }


def test_stock_symbol_validation_on_create(client):
    r = create_real(client, universe=["BTC-USD"])
    assert r.status_code == 422


def test_watchlist_add_list_remove(client):
    assert client.post("/watchlist", json={"symbol": "msft"}).status_code == 201
    rows = client.get("/watchlist", params={"as_of": "2026-06-01"}).json()
    assert [r["symbol"] for r in rows] == ["MSFT"]
    assert rows[0]["decision"] == "SELL"
    assert rows[0]["reasoning"] == "Overvalued"
    assert client.delete("/watchlist/MSFT").status_code == 204
    assert client.get("/watchlist").json() == []


def test_watchlist_rejects_non_stock(client):
    assert client.post("/watchlist", json={"symbol": "ETH-USD"}).status_code == 422


def test_export_csv_has_trades_and_snapshots(client):
    pid = create_real(client).json()["id"]
    client.post(
        f"/portfolios/{pid}/trades",
        json={"side": "BUY", "symbol": "AAPL", "quantity": 10, "price": 100, "fee": 0, "date": "2026-01-02"},
    )
    r = client.get(f"/portfolios/{pid}/export.csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "section,date,symbol,side,quantity,price,amount,fee,realized_pnl" in r.text
    assert "trade,2026-01-02,AAPL,BUY,10.0,100.0,1000.0,0.0,0.0" in r.text
