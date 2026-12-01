"""Store money, quantities and rates as exact decimal text instead of REAL.

Values are copied by SQLite, which writes each REAL as its shortest text form (up to 15
significant digits). The migration test checks each converted value against its original.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# (table, [columns]) that hold money, quantities or rates
MONEY_COLUMNS = {
    "portfolios": ["starting_cash", "cash", "position_pct"],
    "holdings": ["quantity", "avg_cost"],
    "trades": ["quantity", "price", "amount", "fee", "realized_pnl"],
    "snapshots": ["cash", "holdings_value", "total_value"],
}


def _retype(new_type, old_type) -> None:
    for table, columns in MONEY_COLUMNS.items():
        with op.batch_alter_table(table) as batch:
            for column in columns:
                batch.alter_column(
                    column,
                    existing_type=old_type,
                    type_=new_type,
                    existing_nullable=False,
                )


def upgrade() -> None:
    _retype(sa.Text(), sa.Float())


def downgrade() -> None:
    _retype(sa.Float(), sa.Text())
