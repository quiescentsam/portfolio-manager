import sqlite3
from decimal import Decimal

import pytest

from app.migrate import current_revision, downgrade_database, migrate_database, upgrade_database

LEGACY_VALUES = {"starting_cash": 100000.0, "cash": 182.4, "position_pct": 0.1}


def sqlite_path(tmp_path):
    return tmp_path / "portfolio.db"


def url(path):
    return f"sqlite:///{path}"


def build_legacy_db(path):
    """Create the pre-2b schema (floats) and one populated portfolio, as the app left it."""
    upgrade_database(url(path), "0001")
    con = sqlite3.connect(path)
    con.execute(
        "insert into portfolios (id, name, kind, starting_cash, cash, start_date, end_date, current_date, "
        "position_pct, universe, status, last_error) values "
        "(1, 'Legacy', 'simulation', ?, ?, '2026-01-01', '2026-06-30', '2026-01-01', ?, 'AAPL', 'active', NULL)",
        (LEGACY_VALUES["starting_cash"], LEGACY_VALUES["cash"], LEGACY_VALUES["position_pct"]),
    )
    con.execute(
        "insert into trades (portfolio_id, date, symbol, side, quantity, price, amount, reason, source, fee, "
        "realized_pnl) "
        "values (1, '2026-01-02', 'AAPL', 'BUY', 10.5, 285.1, 2993.55, 'Momentum', 'simulation', 0.0, 0.0)"
    )
    con.commit()
    con.close()


def test_migration_converts_floats_to_exact_decimal_text(tmp_path):
    db = sqlite_path(tmp_path)
    build_legacy_db(db)
    migrate_database(url(db), tmp_path / "backups")

    con = sqlite3.connect(db)
    kind, value = con.execute("select typeof(starting_cash), starting_cash from portfolios").fetchone()
    assert kind == "text"
    assert Decimal(value) == Decimal("100000.0")
    cash_type, cash = con.execute("select typeof(cash), cash from portfolios").fetchone()
    assert (cash_type, cash) == ("text", "182.4")
    qty_type, qty, price = con.execute("select typeof(quantity), quantity, price from trades").fetchone()
    assert qty_type == "text"
    assert (Decimal(qty), Decimal(price)) == (Decimal("10.5"), Decimal("285.1"))
    con.close()
    assert current_revision(url(db)) == "0003"


def test_every_converted_value_matches_its_float_original(tmp_path):
    db = sqlite_path(tmp_path)
    build_legacy_db(db)
    con = sqlite3.connect(db)
    before = dict(con.execute("select 'cash', cash from portfolios"))
    con.close()
    migrate_database(url(db), tmp_path / "backups")
    con = sqlite3.connect(db)
    after = dict(con.execute("select 'cash', cash from portfolios"))
    con.close()
    for key in before:
        original = before[key]
        converted = Decimal(after[key])
        # The converted value must equal the float's shortest representation, not drift from it.
        assert converted == Decimal(repr(original))


def test_a_backup_is_taken_before_migrating_and_still_has_the_old_schema(tmp_path):
    db = sqlite_path(tmp_path)
    build_legacy_db(db)
    backups = tmp_path / "backups"
    migrate_database(url(db), backups)
    files = sorted(backups.glob("pre-migration-0001-*.db"))
    assert len(files) == 1
    con = sqlite3.connect(files[0])
    assert con.execute("select typeof(cash) from portfolios").fetchone()[0] == "real"
    assert con.execute("select count(*) from portfolios").fetchone()[0] == 1
    con.close()


def test_downgrade_restores_floats_and_keeps_values(tmp_path):
    db = sqlite_path(tmp_path)
    build_legacy_db(db)
    migrate_database(url(db), tmp_path / "backups")
    downgrade_database(url(db), "0001")
    con = sqlite3.connect(db)
    kind, value = con.execute("select typeof(cash), cash from portfolios").fetchone()
    con.close()
    assert kind == "real"
    assert value == pytest.approx(182.4)
    assert current_revision(url(db)) == "0001"


def test_database_created_before_alembic_is_stamped_then_upgraded(tmp_path):
    db = sqlite_path(tmp_path)
    build_legacy_db(db)
    con = sqlite3.connect(db)
    con.execute("drop table alembic_version")  # simulate a database made by the old create_all
    con.commit()
    con.close()
    migrate_database(url(db), tmp_path / "backups")
    assert current_revision(url(db)) == "0003"


def test_fresh_database_gets_the_full_schema_without_a_backup(tmp_path):
    db = sqlite_path(tmp_path)
    backups = tmp_path / "backups"
    migrate_database(url(db), backups)
    assert current_revision(url(db)) == "0003"
    assert not backups.exists() or not list(backups.glob("pre-migration-*"))


def test_existing_portfolios_get_the_default_strategy_trigger_and_no_parent(tmp_path):
    db = sqlite_path(tmp_path)
    build_legacy_db(db)
    migrate_database(url(db), tmp_path / "backups")
    con = sqlite3.connect(db)
    row = con.execute(
        "select strategy, trigger_json, parent_id, forked_on, changed from portfolios where id = 1"
    ).fetchone()
    con.close()
    assert row == ("Manual", '{"type":"daily","time":"16:30"}', None, None, None)


MONEY_COLUMNS = {
    "portfolios": ["starting_cash", "cash", "position_pct"],
    "holdings": ["quantity", "avg_cost"],
    "trades": ["quantity", "price", "amount", "fee", "realized_pnl"],
    "snapshots": ["cash", "holdings_value", "total_value"],
}


def add_holdings_and_snapshots(path):
    con = sqlite3.connect(path)
    con.execute(
        "insert into holdings (portfolio_id, symbol, quantity, avg_cost) values (1, 'RY.TO', 280.5, 162.1)"
    )
    con.execute(
        "insert into snapshots (portfolio_id, date, cash, holdings_value, total_value) "
        "values (1, '2026-01-02', 182.4, 52480.4, 52662.8)"
    )
    con.commit()
    con.close()


def column_types(path):
    con = sqlite3.connect(path)
    out = {}
    for table, columns in MONEY_COLUMNS.items():
        for col in columns:
            out[(table, col)] = con.execute(f"select typeof({col}) from {table} limit 1").fetchone()[0]
    con.close()
    return out


def test_every_money_column_in_every_table_converts_and_reverts(tmp_path):
    db = sqlite_path(tmp_path)
    build_legacy_db(db)
    add_holdings_and_snapshots(db)
    before = column_types(db)
    assert set(before.values()) == {"real"}

    migrate_database(url(db), tmp_path / "backups")
    after = column_types(db)
    assert set(after.values()) == {"text"}, after

    con = sqlite3.connect(db)
    assert Decimal(con.execute("select quantity from holdings").fetchone()[0]) == Decimal("280.5")
    assert Decimal(con.execute("select total_value from snapshots").fetchone()[0]) == Decimal("52662.8")
    con.close()

    downgrade_database(url(db), "0001")
    assert set(column_types(db).values()) == {"real"}
