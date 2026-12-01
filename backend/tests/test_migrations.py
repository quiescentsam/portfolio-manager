import sqlite3

import pytest
from sqlalchemy import create_engine, inspect

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.db import Base
from app.migrate import HEAD, current_revision, downgrade_database, migrate_database


def url(path) -> str:
    return f"sqlite:///{path}"


def schema(path) -> dict[str, set[str]]:
    engine = create_engine(url(path))
    try:
        insp = inspect(engine)
        return {t: {c["name"] for c in insp.get_columns(t)} for t in insp.get_table_names() if t != "alembic_version"}
    finally:
        engine.dispose()


def test_a_fresh_database_gets_exactly_the_schema_of_the_models(tmp_path):
    db = tmp_path / "fresh.db"
    migrate_database(url(db), tmp_path / "backups")
    assert current_revision(url(db)) == HEAD == "0001"

    expected = {t.name: {c.name for c in t.columns} for t in Base.metadata.sorted_tables}
    assert schema(db) == expected


def test_a_fresh_database_is_not_backed_up(tmp_path):
    migrate_database(url(tmp_path / "fresh.db"), tmp_path / "backups")
    assert not (tmp_path / "backups").exists() or not any((tmp_path / "backups").iterdir())


def test_migrating_a_current_database_again_changes_nothing_and_backs_up_nothing(tmp_path):
    db = tmp_path / "app.db"
    backups = tmp_path / "backups"
    migrate_database(url(db), backups)
    migrate_database(url(db), backups)
    assert current_revision(url(db)) == HEAD
    assert not backups.exists() or not any(backups.iterdir())


def test_downgrade_to_nothing_removes_every_table_and_upgrade_restores_them(tmp_path):
    db = tmp_path / "round.db"
    migrate_database(url(db), tmp_path / "backups")
    downgrade_database(url(db), "base")
    assert schema(db) == {}
    migrate_database(url(db), tmp_path / "backups")
    assert set(schema(db)) == {t.name for t in Base.metadata.sorted_tables}


def test_a_database_from_an_earlier_build_is_refused_not_stamped(tmp_path):
    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE portfolios (id INTEGER PRIMARY KEY, name TEXT)")
    con.commit()
    con.close()
    with pytest.raises(RuntimeError, match="earlier build"):
        migrate_database(url(db), tmp_path / "backups")
    assert current_revision(url(db)) is None
