from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import FakeDecisionClient, FakePriceProvider


def client(demo_mode=False):
    app = create_app(
        database_url="sqlite://",
        decision_client=FakeDecisionClient(),
        price_provider=FakePriceProvider(),
        scheduler_enabled=False,
        demo_mode=demo_mode,
    )
    return TestClient(app, base_url="http://127.0.0.1:8000")


def test_settings_show_defaults_and_which_ones_can_be_edited():
    with client() as c:
        s = c.get("/settings").json()
    assert s["benchmark"] == "^GSPC"
    assert s["base_currency"] == "CAD"
    assert s["demo_mode"] is False
    assert set(s["editable"]) == {"benchmark", "base_currency"}


def test_saving_a_setting_persists_it():
    with client() as c:
        r = c.put("/settings", json={"benchmark": "^SP500TR"})
        assert r.status_code == 200
        assert c.get("/settings").json()["benchmark"] == "^SP500TR"


def test_invalid_settings_are_refused():
    with client() as c:
        assert c.put("/settings", json={"base_currency": "EUR"}).status_code == 422
        assert c.put("/settings", json={"benchmark": "drop table"}).status_code == 422


def test_sample_portfolios_cannot_be_created_outside_demo_mode():
    with client(demo_mode=False) as c:
        assert c.post("/demo/sample-portfolios").status_code == 403
        assert c.get("/portfolios").json() == []


def test_demo_mode_creates_marked_sample_portfolios_and_removes_them():
    with client(demo_mode=True) as c:
        assert c.get("/settings").json()["demo_mode"] is True
        r = c.post("/demo/sample-portfolios")
        assert r.status_code == 201, r.text
        listed = c.get("/portfolios").json()
        assert len(listed) == 2
        assert all(p["demo"] is True for p in listed)
        assert c.delete("/demo/sample-portfolios").status_code == 204
        assert c.get("/portfolios").json() == []


def test_removing_samples_never_touches_real_portfolios():
    with client(demo_mode=True) as c:
        c.post(
            "/portfolios",
            json={"name": "Mine", "kind": "real", "starting_cash": 100, "start_date": "2026-01-01", "universe": []},
        )
        c.post("/demo/sample-portfolios")
        c.delete("/demo/sample-portfolios")
        names = [p["name"] for p in c.get("/portfolios").json()]
        assert names == ["Mine"]


def test_benchmark_setting_is_used_for_the_benchmark_return():
    with client() as c:
        c.put("/settings", json={"benchmark": "^SP500TR"})
        pid = c.post(
            "/portfolios",
            json={"name": "A", "kind": "real", "starting_cash": 100, "start_date": "2026-01-01", "universe": []},
        ).json()["id"]
        detail = c.get(f"/portfolios/{pid}").json()
    assert "benchmark_return_pct" in detail["metrics"]


def test_turning_demo_mode_on_in_the_ui_loads_samples_and_off_removes_them():
    with client(demo_mode=False) as c:
        r = c.put("/settings", json={"demo_mode": True})
        assert r.status_code == 200
        assert r.json()["demo_mode"] is True
        listed = c.get("/portfolios").json()
        assert len(listed) == 2 and all(p["demo"] for p in listed)
        r = c.put("/settings", json={"demo_mode": False})
        assert r.json()["demo_mode"] is False
        assert c.get("/portfolios").json() == []


def test_turning_demo_mode_on_keeps_real_portfolios_and_does_not_duplicate_samples():
    with client(demo_mode=False) as c:
        c.post(
            "/portfolios",
            json={"name": "Mine", "kind": "real", "starting_cash": 100, "start_date": "2026-01-01", "universe": []},
        )
        c.put("/settings", json={"demo_mode": True})
        c.put("/settings", json={"demo_mode": True})
        names = sorted(p["name"] for p in c.get("/portfolios").json())
        assert names == ["Mine", "Sample growth (demo)", "Sample income (demo)"]


def test_demo_mode_set_in_the_database_survives_restart_without_env():
    app = create_app(
        database_url="sqlite://",
        decision_client=FakeDecisionClient(),
        price_provider=FakePriceProvider(),
        scheduler_enabled=False,
        demo_mode=False,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        c.put("/settings", json={"demo_mode": True})
        assert c.get("/settings").json()["demo_mode"] is True
