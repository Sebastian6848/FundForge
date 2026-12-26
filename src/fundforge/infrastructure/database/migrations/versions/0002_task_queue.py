"""Keep task history and enforce a single active task per workload."""

import sqlalchemy as sa
from alembic import op

revision = "0002_task_queue"
down_revision = "0001_dashboard"


def upgrade():
    inspector = sa.inspect(op.get_bind())
    columns = {col["name"] for col in inspector.get_columns("data_fetch_task")}
    if "attempts" not in columns:
        op.add_column(
            "data_fetch_task", sa.Column("attempts", sa.Integer, nullable=False, server_default="0")
        )
    if "active_group" not in columns:
        op.add_column("data_fetch_task", sa.Column("active_group", sa.String(50)))
        op.execute(
            "UPDATE data_fetch_task SET status='failed', message='旧版进程任务已中断' WHERE status='running'"
        )
    indices = inspector.get_indexes("data_fetch_task") + inspector.get_unique_constraints("data_fetch_task")
    if not any(item["column_names"] == ["active_group"] for item in indices):
        op.create_index("uq_data_fetch_active_group", "data_fetch_task", ["active_group"], unique=True)


def downgrade():
    # Legacy code ignores these columns. Removing them would lose recovery state.
    pass
