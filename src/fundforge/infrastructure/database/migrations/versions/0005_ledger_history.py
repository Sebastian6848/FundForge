"""Preserve existing positions. Browser journals arrive through an idempotent import."""
import sqlalchemy as sa
from alembic import op

revision = "0005_ledger_history"
down_revision = "0004_asset_ledger"


def upgrade():
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("ledger_entry"):
        op.create_table(
            "ledger_entry",
            sa.Column("ledger_id", sa.Integer(), primary_key=True),
            sa.Column("entry_id", sa.String(128), primary_key=True),
            sa.Column("payload", sa.JSON(), nullable=False),
        )
    if not inspector.has_table("ledger_valuation"):
        op.create_table(
            "ledger_valuation",
            sa.Column("ledger_id", sa.Integer(), primary_key=True),
            sa.Column("revision", sa.Integer(), nullable=False),
            sa.Column("report", sa.JSON(), nullable=False),
        )


def downgrade():
    # Downgrading must never discard a user's journal.
    pass
