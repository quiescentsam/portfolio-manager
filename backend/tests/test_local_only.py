import platform
import re

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import FakeDecisionClient, FakePriceProvider


@pytest.fixture
def app():
    return create_app(
        database_url="sqlite://",
        decision_client=FakeDecisionClient(),
        price_provider=FakePriceProvider(),
        scheduler_enabled=False,
    )


@pytest.fixture
def client(app):
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


def test_health_is_reachable_on_loopback(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["os"] == platform.system()
    assert re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d:[0-5]\d", body["time"])


@pytest.mark.parametrize("host", ["evil.example", "192.168.1.5", "example.com:8000"])
def test_foreign_host_header_is_rejected(app, host):
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        r = c.get("/health", headers={"Host": host})
    assert r.status_code == 400


def test_cross_site_origin_is_rejected(app):
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        r = c.get("/portfolios", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_cross_site_fetch_metadata_is_rejected(app):
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        r = c.get("/portfolios", headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403


def test_own_dev_origin_is_allowed(app):
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        r = c.get("/portfolios", headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 200
