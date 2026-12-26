"""Adopt existing dashboard databases without rebuilding user tables."""

import sqlalchemy as sa
from alembic import op

revision = "0001_dashboard"
down_revision = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    additions = {
        "fund_watchlist": [sa.Column("group_id", sa.Integer)],
        "fund_basic_info": [sa.Column("return_1y", sa.Float)],
        "fund_risk_metrics": [sa.Column("calmar_ratio_1y", sa.Float), sa.Column("calmar_ratio_3y", sa.Float)],
    }
    for table, columns in additions.items():
        existing = {col["name"] for col in inspector.get_columns(table)}
        for column in columns:
            if column.name not in existing:
                op.add_column(table, column)


def downgrade():
    # Existing installations can already own these columns. Keep their data.
    pass
