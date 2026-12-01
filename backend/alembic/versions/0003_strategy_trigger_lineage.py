"""Portfolios get a strategy, a trigger, and copy lineage (parent, date, what changed).

Existing portfolios get strategy "Manual" and the daily 16:30 trigger, and no parent.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

DEFAULT_TRIGGER = '{"type":"daily","time":"16:30"}'


def upgrade() -> None:
    with op.batch_alter_table("portfolios") as batch:
        batch.add_column(sa.Column("strategy", sa.String(60), nullable=False, server_default="Manual"))
        batch.add_column(sa.Column("trigger_json", sa.Text(), nullable=False, server_default=DEFAULT_TRIGGER))
        batch.add_column(sa.Column("parent_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("forked_on", sa.Date(), nullable=True))
        batch.add_column(sa.Column("changed", sa.Text(), nullable=True))
    op.create_index("ix_portfolios_parent_id", "portfolios", ["parent_id"])


def downgrade() -> None:
    op.drop_index("ix_portfolios_parent_id", table_name="portfolios")
    with op.batch_alter_table("portfolios") as batch:
        for column in ("changed", "forked_on", "parent_id", "trigger_json", "strategy"):
            batch.drop_column(column)
