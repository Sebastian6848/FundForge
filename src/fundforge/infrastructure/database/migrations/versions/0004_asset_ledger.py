"""Keep local multi-asset books separate from watchlists."""

import sqlalchemy as sa
from alembic import op

revision = "0004_asset_ledger"
down_revision = "0003_fund_disclosure"


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("asset_ledger"):
        op.create_table(
            "asset_ledger",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(40), unique=True, nullable=False),
            sa.Column("revision", sa.Integer(), nullable=False),
            sa.Column("positions", sa.JSON(), nullable=False),
        )


def downgrade():
    # Preserve user data for older clients.
    pass
