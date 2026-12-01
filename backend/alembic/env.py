from sqlalchemy import engine_from_config, pool

from alembic import context

config = context.config
# Migrations are written by hand (no autogenerate), so there is no target metadata.
target_metadata = None


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        # render_as_batch: SQLite cannot alter column types in place, so Alembic recreates the table.
        context.configure(connection=connection, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Offline (SQL script) mode is not used by this app.")
run_migrations_online()
