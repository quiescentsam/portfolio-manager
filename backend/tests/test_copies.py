import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import FakeDecisionClient, FakePriceProvider


@pytest.fixture
def client():
    app = create_app(
        database_url="sqlite://",
        decision_client=FakeDecisionClient(),
        price_provider=FakePriceProvider({("AAPL", "2026-01-02"): 50.0, ("RY.TO", "2026-01-02"): 80.0}),
        scheduler_enabled=False,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


def create_real(client, **overrides):
    body = {
        "name": "Income",
        "kind": "real",
        "strategy": "Dividend growth",
        "starting_cash": 10000,
        "start_date": "2026-01-01",
        "universe": ["RY.TO"],
    }
    body.update(overrides)
    r = client.post("/portfolios", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def buy(client, pid, symbol, qty, price):
    r = client.post(
        f"/portfolios/{pid}/trades",
        json={"side": "BUY", "symbol": symbol, "quantity": qty, "price": price, "fee": 0, "date": "2026-01-02"},
    )
    assert r.status_code == 201, r.text


def test_new_portfolio_stores_strategy_and_trigger(client):
    p = create_real(client, trigger={"type": "price", "pct": "3"})
    assert p["strategy"] == "Dividend growth"
    assert p["trigger"] == {"type": "price", "pct": "3"}
    assert p["trigger_label"] == "Price move beyond 3% in a day"
    assert p["parent_id"] is None


def test_unknown_strategy_is_refused(client):
    r = client.post(
        "/portfolios",
        json={"name": "X", "kind": "real", "strategy": "Nope", "starting_cash": 1, "start_date": "2026-01-01"},
    )
    assert r.status_code == 422


def test_invalid_trigger_is_refused(client):
    r = client.post(
        "/portfolios",
        json={"name": "X", "kind": "real", "starting_cash": 1, "start_date": "2026-01-01", "trigger": {"type": "cron"}},
    )
    assert r.status_code == 422


def test_strategy_change_creates_a_copy_and_leaves_the_original(client):
    original = create_real(client)
    buy(client, original["id"], "RY.TO", 10, 80)

    r = client.post(f"/portfolios/{original['id']}/copies", json={"strategy": "Index core"})
    assert r.status_code == 201, r.text
    copy = r.json()

    assert copy["id"] != original["id"]
    assert copy["parent_id"] == original["id"]
    assert copy["kind"] == "simulation"
    assert copy["strategy"] == "Index core"
    assert copy["changed"] == "strategy Dividend growth → Index core"
    # The copy starts from the original's latest state: the buy was dated 2026-01-02.
    assert copy["forked_on"] == "2026-01-02"

    original_now = client.get(f"/portfolios/{original['id']}").json()
    assert original_now["strategy"] == "Dividend growth"
    assert original_now["kind"] == "real"
    assert original_now["holdings"][0]["quantity"] == 10

    copy_detail = client.get(f"/portfolios/{copy['id']}").json()
    assert copy_detail["holdings"][0]["symbol"] == "RY.TO"
    assert copy_detail["holdings"][0]["quantity"] == 10
    assert copy_detail["trades"] == []  # copies start from the state on the change date


def test_trigger_change_creates_a_copy_with_that_trigger(client):
    original = create_real(client)
    r = client.post(
        f"/portfolios/{original['id']}/copies",
        json={"trigger": {"type": "weekly", "day": "Fri", "time": "16:30"}},
    )
    assert r.status_code == 201
    assert r.json()["trigger_label"] == "Weekly, Fri at 16:30"
    assert "trigger" in r.json()["changed"]
    assert client.get(f"/portfolios/{original['id']}").json()["trigger_label"] == "Daily at 16:30, after close"


def test_copy_needs_a_change(client):
    original = create_real(client)
    assert client.post(f"/portfolios/{original['id']}/copies", json={}).status_code == 422


def test_family_lists_original_and_all_copies_including_copies_of_copies(client):
    a = create_real(client)
    b = client.post(f"/portfolios/{a['id']}/copies", json={"strategy": "Index core"}).json()
    c = client.post(f"/portfolios/{b['id']}/copies", json={"strategy": "Momentum"}).json()
    other = create_real(client, name="Unrelated")
    fam = client.get(f"/portfolios/{c['id']}/family").json()
    ids = sorted(x["id"] for x in fam)
    assert ids == sorted([a["id"], b["id"], c["id"]])
    assert other["id"] not in ids
    assert client.get("/strategies").status_code == 200
    assert {s["name"] for s in client.get("/strategies").json()} >= {"Momentum", "Index core"}
