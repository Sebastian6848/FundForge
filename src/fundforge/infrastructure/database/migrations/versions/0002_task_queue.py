"""Keep the existing Alembic revision chain without modifying retired task tables."""

revision = "0002_task_queue"
down_revision = "0001_dashboard"


def upgrade():
    pass


def downgrade():
    pass
