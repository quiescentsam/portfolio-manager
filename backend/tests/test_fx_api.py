import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import FakeDecisionClient, FakePriceProvider


@pytest.fixture
def client():
    app = create_app(
        database_url="sqlite://",
        decision_client=FakeDecisionClient(),
        price_provider=FakePriceProvider({("AAPL", "2026-01-02"): 110.0}),
        scheduler_enabled=False,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


def usd_portfolio(client):
    r = client.post(
        "/portfolios",
        json={"name": "US", "kind": "real", "starting_cash": 0.01, "start_date": "2026-01-01", "universe": []},
    )
    pid = r.json()["id"]
    acct = client.get(f"/portfolios/{pid}/accounts").json()[0]["id"]
    client.post(
        f"/portfolios/{pid}/transactions",
        json={"type": "opening_balance", "date": "2026-01-01", "account_id": acct, "currency": "USD", "amount": "1000"},
    )
    return pid, acct


def test_fx_rate_is_stored_and_listed(client):
    r = client.post("/fx-rates", json={"pair": "USDCAD", "date": "2026-01-02", "rate": "1.36", "source": "manual"})
    assert r.status_code == 201
    rows = client.get("/fx-rates").json()
    assert rows == [{"pair": "USDCAD", "date": "2026-01-02", "rate": 1.36, "source": "manual"}]


def test_a_usd_trade_without_a_rate_is_refused_and_with_one_is_recorded(client):
    pid, acct = usd_portfolio(client)
    body = {
        "type": "buy",
        "date": "2026-01-02",
        "account_id": acct,
        "currency": "USD",
        "symbol": "AAPL",
        "quantity": "5",
        "price": "100",
    }
    assert client.post(f"/portfolios/{pid}/transactions", json=body).status_code == 422
    body["fx_rate"] = "1.30"
    r = client.post(f"/portfolios/{pid}/transactions", json=body)
    assert r.status_code == 201, r.text
    assert r.json()["fx_rate"] == 1.3


def test_ledger_summary_reports_cost_in_cad(client):
    pid, acct = usd_portfolio(client)
    client.post(
        f"/portfolios/{pid}/transactions",
        json={
            "type": "buy",
            "date": "2026-01-02",
            "account_id": acct,
            "currency": "USD",
            "symbol": "AAPL",
            "quantity": "5",
            "price": "100",
            "fx_rate": "1.30",
        },
    )
    summary = client.get(f"/portfolios/{pid}/ledger").json()
    assert summary["holdings"][0]["cost_cad"] == 650.0


def test_totals_in_cad_need_a_rate_and_say_so_when_missing(client):
    pid, acct = usd_portfolio(client)
    client.post(
        f"/portfolios/{pid}/transactions",
        json={
            "type": "buy",
            "date": "2026-01-02",
            "account_id": acct,
            "currency": "USD",
            "symbol": "AAPL",
            "quantity": "5",
            "price": "100",
            "fx_rate": "1.30",
        },
    )
    t = client.get(f"/portfolios/{pid}/totals", params={"view": "CAD", "as_of": "2026-01-02"}).json()
    assert t["total"] is None
    assert t["needs_fx"] is True
    assert "USDCAD" in t["missing_rates"]


def test_totals_in_cad_and_usd_once_a_rate_exists(client):
    pid, acct = usd_portfolio(client)
    client.post(
        f"/portfolios/{pid}/transactions",
        json={
            "type": "buy",
            "date": "2026-01-02",
            "account_id": acct,
            "currency": "USD",
            "symbol": "AAPL",
            "quantity": "5",
            "price": "100",
            "fx_rate": "1.30",
        },
    )
    client.post("/fx-rates", json={"pair": "USDCAD", "date": "2026-01-02", "rate": "1.40", "source": "manual"})
    cad = client.get(f"/portfolios/{pid}/totals", params={"view": "CAD", "as_of": "2026-01-02"}).json()
    # cash: 1000 - 500 = 500 USD; holdings: 5 x 110 (price file) = 550 USD. At 1.40:
    assert cad["currency"] == "CAD"
    assert cad["total"] == pytest.approx((500 + 550) * 1.40 + 0.01)  # plus the 0.01 CAD opening balance
    assert cad["needs_fx"] is False
    usd = client.get(f"/portfolios/{pid}/totals", params={"view": "USD", "as_of": "2026-01-02"}).json()
    assert usd["currency"] == "USD"
    assert usd["total"] == pytest.approx(500 + 550 + 0.01 / 1.40)


def test_native_view_gives_each_currency_without_converting(client):
    pid, acct = usd_portfolio(client)
    native = client.get(f"/portfolios/{pid}/totals", params={"view": "Native", "as_of": "2026-01-02"}).json()
    # The fixture's $0.01 CAD opening balance is shown too; nothing is converted.
    assert native["parts"] == [{"currency": "CAD", "amount": 0.01}, {"currency": "USD", "amount": 1000.0}]
    assert native["needs_fx"] is False
