from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import Base
from app.ledger_service import derive
from app.main import create_app
from app.models import Account, SymbolQuote
from app.portfolio_view import cash_cad
from app.wealthsimple import WealthsimpleError, import_holdings, parse_holdings, preview
from tests.conftest import FakeDecisionClient, FakePriceProvider

FAKE_ACCOUNT_NUMBER = "TEST0000ACCT"
HEADER = (
    "Account Name,Account Type,Account Classification,Account Number,Symbol,Exchange,MIC,Name,Security Type,"
    "Quantity,Position Direction,Market Price,Market Price Currency,Book Value (CAD),Book Value Currency (CAD),"
    "Book Value (Market),Book Value Currency (Market),Market Value,Market Value Currency,"
    "Market Unrealized Returns,Market Unrealized Returns Currency"
)


def row(account, acct_type, symbol, name, security, qty, price, book, market_value, currency="CAD"):
    return (
        f'"{account}","{acct_type}","Trade","{FAKE_ACCOUNT_NUMBER}","{symbol}","TSX","XTSE","{name}","{security}",'
        f'"{qty}","LONG","{price}","{currency}","{book}","{currency}","{book}","{currency}",'
        f'"{market_value}","{currency}","0","{currency}"'
    )


def report(*rows, as_of="2026-12-01 14:54 GMT-05:00"):
    lines = [HEADER, *rows, "", f'"As of {as_of}"']
    return "\n".join(lines) + "\n"


SAMPLE = report(
    row("TFSA", "TFSA", "AAA", "Alpha Corp", "EQUITY", "10", "50.00", "400.00", "500.00"),
    row("TFSA", "TFSA", "CAD", "CAD", "CURRENCY", "25.00", "1", "25.00", "25.00"),
    row("TFSA", "TFSA", "BBB", "Beta Inc", "EQUITY", "5", "20.00", "90.00", "100.00", currency="USD"),
    row("TFSA", "TFSA", "FND1", "Some mutual fund", "MUTUAL_FUND", "3", "10.00", "30.00", "31.00"),
    row("RRSP", "RRSP", "CAD", "CAD", "CURRENCY", "10.00", "1", "10.00", "10.00"),
)


def test_preview_reads_accounts_cash_and_positions_and_skips_what_it_cannot_import():
    out = preview(SAMPLE)
    assert out["report_at"] == "2026-12-01T14:54"
    accounts = {a["name"]: a for a in out["accounts"]}
    assert set(accounts) == {"TFSA", "RRSP"}
    assert accounts["TFSA"]["type"] == "TFSA"
    assert accounts["TFSA"]["cash"] == 25.0
    assert [p["symbol"] for p in accounts["TFSA"]["positions"]] == ["AAA"]
    assert accounts["TFSA"]["positions"][0]["quantity"] == 10.0
    reasons = {s["symbol"]: s["reason"] for s in out["skipped"]}
    assert "not in CAD" in reasons["BBB"]
    assert "MUTUAL_FUND" in reasons["FND1"]


def test_account_number_is_never_returned_by_the_preview():
    assert FAKE_ACCOUNT_NUMBER not in str(preview(SAMPLE))


def test_account_number_is_never_stored(session_factory):
    with session_factory() as s:
        import_holdings(s, "Imported", SAMPLE)
        for table in Base.metadata.sorted_tables:
            for r in s.execute(text(f"select * from {table.name}")).fetchall():
                assert FAKE_ACCOUNT_NUMBER not in str(tuple(r)), table.name


def test_import_creates_a_real_portfolio_with_the_holdings_and_cash_in_the_report(session_factory):
    with session_factory() as s:
        p = import_holdings(s, "Imported", SAMPLE)
        assert p.kind == "real"
        assert p.start_date == date(2026, 12, 1)
        state = derive(s, p.id)
        held = {sym: pos.quantity for (_acct, sym), pos in state.holdings.items()}
        assert held == {"AAA": Decimal("10")}
        assert cash_cad(state) == Decimal("35")  # 25 in TFSA + 10 in RRSP
        names = sorted(a.name for a in s.query(Account).all())
        assert names == ["RRSP", "TFSA"]
        quote = s.query(SymbolQuote).filter_by(symbol="AAA").one()
        assert quote.close == Decimal("50.00")
        assert quote.as_of.isoformat() == "2026-12-01T14:54:00"


def test_import_records_the_market_value_as_the_day_snapshot(session_factory):
    from app.models import Snapshot

    with session_factory() as s:
        p = import_holdings(s, "Valued", SAMPLE)
        snap = s.query(Snapshot).filter_by(portfolio_id=p.id, date=date(2026, 12, 1)).one()
        # AAA: 10 units at the market price 50.00, plus 35 cash
        assert snap.holdings_value == Decimal("500.00")
        assert snap.total_value == Decimal("535.00")


def test_unit_cost_is_rounded_so_the_cash_balance_is_exact(session_factory):
    # 100 / 3 does not divide evenly; the ledger must still balance to the cent
    csv_text = report(row("TFSA", "TFSA", "AAA", "Alpha", "EQUITY", "3", "40.00", "100.00", "120.00"))
    with session_factory() as s:
        import_holdings(s, "Odd", csv_text)
        state = derive(s, 1)
        assert cash_cad(state) == Decimal("0")


def test_missing_columns_and_missing_date_are_rejected():
    with pytest.raises(WealthsimpleError, match="Missing columns"):
        parse_holdings('"Account Name","Symbol"\n"TFSA","AAA"\n"As of 2026-12-01 14:54"')
    with pytest.raises(WealthsimpleError, match="As of"):
        parse_holdings(HEADER + "\n")


def test_nothing_importable_is_rejected(session_factory):
    only_skips = report(row("TFSA", "TFSA", "BBB", "Beta", "EQUITY", "5", "20.00", "90.00", "100.00", currency="USD"))
    with session_factory() as s, pytest.raises(WealthsimpleError, match="No importable"):
        import_holdings(s, "Nothing", only_skips)


@pytest.fixture
def client():
    app = create_app(
        database_url="sqlite://",
        decision_client=FakeDecisionClient({}),
        price_provider=FakePriceProvider({}),
        scheduler_enabled=False,
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


def test_preview_endpoint_returns_rows_and_rejects_other_files(client):
    r = client.post("/portfolios/import/wealthsimple/preview", json={"csv": SAMPLE})
    assert r.status_code == 200
    assert r.json()["accounts"][0]["positions"][0]["symbol"] == "AAA"
    bad = client.post("/portfolios/import/wealthsimple/preview", json={"csv": "a,b,c\n1,2,3\nnothing here\n"})
    assert bad.status_code == 422


def test_import_endpoint_creates_the_portfolio(client):
    r = client.post("/portfolios/import/wealthsimple", json={"name": "Imported book", "csv": SAMPLE})
    assert r.status_code == 201
    assert r.json()["kind"] == "real"
    assert r.json()["name"] == "Imported book"
    detail = client.get(f"/portfolios/{r.json()['id']}").json()
    assert [h["symbol"] for h in detail["holdings"]] == ["AAA"]
    assert FAKE_ACCOUNT_NUMBER not in r.text
    assert FAKE_ACCOUNT_NUMBER not in client.get(f"/portfolios/{r.json()['id']}").text
