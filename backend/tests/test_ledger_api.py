import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import FakeDecisionClient, FakePriceProvider


@pytest.fixture
def client():
    app = create_app(
        database_url="sqlite://",
        decision_client=FakeDecisionClient(),
        price_provider=FakePriceProvider(),
        scheduler_enabled=False,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


def real_portfolio(client):
    r = client.post(
        "/portfolios",
        json={"name": "Ledger", "kind": "real", "starting_cash": 1000, "start_date": "2026-01-01", "universe": []},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def account_id(client, pid):
    return client.get(f"/portfolios/{pid}/accounts").json()[0]["id"]


def test_a_real_portfolio_starts_with_a_main_account(client):
    pid = real_portfolio(client)
    accounts = client.get(f"/portfolios/{pid}/accounts").json()
    assert [a["name"] for a in accounts] == ["Main"]


def test_add_buy_and_read_derived_summary(client):
    pid = real_portfolio(client)
    acct = account_id(client, pid)
    assert (
        client.post(
            f"/portfolios/{pid}/transactions",
            json={"type": "deposit", "date": "2026-01-01", "account_id": acct, "currency": "CAD", "amount": "1000"},
        ).status_code
        == 201
    )
    r = client.post(
        f"/portfolios/{pid}/transactions",
        json={
            "type": "buy",
            "date": "2026-01-02",
            "account_id": acct,
            "currency": "CAD",
            "symbol": "ry.to",
            "quantity": "5",
            "price": "100",
            "fee": "1",
        },
    )
    assert r.status_code == 201, r.text
    summary = client.get(f"/portfolios/{pid}/ledger").json()
    assert summary["cash"] == {"CAD": 499.0}  # 1000 - (5 x 100 + 1 fee)
    assert summary["holdings"] == [{"account_id": acct, "symbol": "RY.TO", "quantity": 5.0, "avg_cost": 100.2}]


def test_refused_entry_returns_422_and_is_not_stored(client):
    pid = real_portfolio(client)
    acct = account_id(client, pid)
    r = client.post(
        f"/portfolios/{pid}/transactions",
        json={
            "type": "buy",
            "date": "2026-01-02",
            "account_id": acct,
            "currency": "CAD",
            "symbol": "RY.TO",
            "quantity": "5",
            "price": "100",
        },
    )
    assert r.status_code == 422
    assert client.get(f"/portfolios/{pid}/transactions").json() == []


def test_edit_delete_undo_and_history(client):
    pid = real_portfolio(client)
    acct = account_id(client, pid)
    dep = client.post(
        f"/portfolios/{pid}/transactions",
        json={"type": "deposit", "date": "2026-01-01", "account_id": acct, "currency": "CAD", "amount": "1000"},
    ).json()
    fee = client.post(
        f"/portfolios/{pid}/transactions",
        json={"type": "fee", "date": "2026-01-02", "account_id": acct, "currency": "CAD", "amount": "30"},
    ).json()
    assert client.patch(f"/transactions/{fee['id']}", json={"amount": "50"}).json()["revision"] == 2
    assert client.delete(f"/transactions/{fee['id']}").status_code == 204
    assert client.get(f"/portfolios/{pid}/ledger").json()["cash"] == {"CAD": 1000.0}
    assert client.post(f"/portfolios/{pid}/undo").status_code == 200  # undoes the delete: fee is back
    assert client.get(f"/portfolios/{pid}/ledger").json()["cash"] == {"CAD": 950.0}
    actions = [h["action"] for h in client.get(f"/portfolios/{pid}/history").json()]
    assert actions == ["add", "add", "update", "delete", "undo"]
    assert dep["id"]


def test_edit_that_breaks_the_ledger_is_refused(client):
    pid = real_portfolio(client)
    acct = account_id(client, pid)
    dep = client.post(
        f"/portfolios/{pid}/transactions",
        json={"type": "deposit", "date": "2026-01-01", "account_id": acct, "currency": "CAD", "amount": "1000"},
    ).json()
    client.post(
        f"/portfolios/{pid}/transactions",
        json={"type": "withdrawal", "date": "2026-01-02", "account_id": acct, "currency": "CAD", "amount": "900"},
    )
    r = client.patch(f"/transactions/{dep['id']}", json={"amount": "500"})
    assert r.status_code == 422


def test_unknown_type_and_bad_symbol_are_refused(client):
    pid = real_portfolio(client)
    acct = account_id(client, pid)
    assert (
        client.post(
            f"/portfolios/{pid}/transactions", json={"type": "gift", "date": "2026-01-01", "account_id": acct}
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/portfolios/{pid}/transactions",
            json={
                "type": "buy",
                "date": "2026-01-01",
                "account_id": acct,
                "symbol": "BTC-USD",
                "quantity": "1",
                "price": "1",
            },
        ).status_code
        == 422
    )


def test_undo_with_nothing_to_undo_is_404(client):
    pid = real_portfolio(client)
    assert client.post(f"/portfolios/{pid}/undo").status_code == 404
