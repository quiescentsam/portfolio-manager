"""Run database migrations, with a backup taken first whenever the schema is about to change."""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from alembic import command
from app.backups import backup_database

BACKEND_DIR = Path(__file__).resolve().parents[1]
HEAD = "0001"


def _config(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return cfg


def _sqlite_file(url: str) -> Path | None:
    if url.startswith("sqlite:///") and ":memory:" not in url:
        return Path(url[len("sqlite:///") :])
    return None


def current_revision(url: str) -> str | None:
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            return MigrationContext.configure(conn).get_current_revision()
    finally:
        engine.dispose()


def _has_app_tables(url: str) -> bool:
    engine = create_engine(url)
    try:
        names = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
    return bool(names - {"alembic_version"})


def upgrade_database(url: str, revision: str = "head") -> None:
    command.upgrade(_config(url), revision)


def downgrade_database(url: str, revision: str) -> None:
    command.downgrade(_config(url), revision)


def migrate_database(url: str, backup_dir: Path) -> None:
    """Bring the database to HEAD. Backs up an existing database before changing it.

    A database with app tables but no version record came from an earlier build, before the
    migrations were merged. It cannot be upgraded in place, so it is refused with a clear message.
    """
    path = _sqlite_file(url)
    existing = path is not None and path.exists() and _has_app_tables(url)
    revision = current_revision(url) if existing else None

    if existing and revision is None:
        raise RuntimeError(
            "This database was made by an earlier build of the app and cannot be upgraded. "
            f"Move or delete {path} and start the app again to create a new one."
        )
    if existing and revision != HEAD:
        backup_database(path, backup_dir, label=f"pre-migration-{revision}")
    upgrade_database(url, "head")
