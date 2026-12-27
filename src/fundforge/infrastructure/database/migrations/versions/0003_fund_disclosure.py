"""Preserve reported holdings separately from short-lived research snapshots."""

import sqlalchemy as sa
from alembic import op

revision = "0003_fund_disclosure"
down_revision = "0002_task_queue"


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("fund_disclosure"):
        op.create_table(
            "fund_disclosure",
            sa.Column("fund_code", sa.String(6), primary_key=True),
            sa.Column("report_date", sa.String(10), primary_key=True),
            sa.Column("source", sa.String(32), primary_key=True),
            sa.Column("captured_at", sa.DateTime(), nullable=False),
            sa.Column("payload", sa.Text(), nullable=False),
        )


def downgrade():
    # Earlier clients ignore this table. Keep downloaded reports for offline research.
    pass
