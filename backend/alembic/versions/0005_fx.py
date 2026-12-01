"""FX: a rate on each foreign-currency transaction, and a store of FX rates by day.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ledger_transactions", sa.Column("fx_rate", sa.Text(), nullable=True))
    op.create_table(
        "fx_rates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("pair", sa.String(6), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("rate", sa.Text(), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
    )
    op.create_index("ix_fx_rates_pair_date", "fx_rates", ["pair", "date"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_fx_rates_pair_date", table_name="fx_rates")
    op.drop_table("fx_rates")
    with op.batch_alter_table("ledger_transactions") as batch:
        batch.drop_column("fx_rate")
