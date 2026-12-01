import sqlite3

from app.backups import backup_database, check_integrity, restore_database


def make_db(path, value):
    con = sqlite3.connect(path)
    con.execute("create table t (id integer primary key, v text)")
    con.execute("insert into t (v) values (?)", (value,))
    con.commit()
    con.close()


def read_values(path):
    con = sqlite3.connect(path)
    rows = [r[0] for r in con.execute("select v from t order by id")]
    con.close()
    return rows


def test_backup_is_dated_and_holds_the_same_data(tmp_path):
    db = tmp_path / "portfolio.db"
    make_db(db, "original")
    backup_dir = tmp_path / "backups"
    path = backup_database(db, backup_dir, label="manual")
    assert path.parent == backup_dir
    assert path.name.startswith("manual-") and path.suffix == ".db"
    assert read_values(path) == ["original"]


def test_restore_puts_the_backup_back_in_place(tmp_path):
    db = tmp_path / "portfolio.db"
    make_db(db, "original")
    backup = backup_database(db, tmp_path / "backups", label="manual")
    con = sqlite3.connect(db)
    con.execute("update t set v = 'changed'")
    con.commit()
    con.close()
    restore_database(backup, db)
    assert read_values(db) == ["original"]
    assert check_integrity(db) == "ok"


def test_restore_refuses_a_file_that_is_not_a_valid_database(tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_text("not a database")
    target = tmp_path / "portfolio.db"
    make_db(target, "keep me")
    import pytest

    with pytest.raises(ValueError):
        restore_database(bad, target)
    assert read_values(target) == ["keep me"]
