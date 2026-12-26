from alembic import context

from fundforge.infrastructure.database.models import Base


def apply(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if "connection" in context.config.attributes:
    apply(context.config.attributes["connection"])
else:
    from fundforge.core.settings import ensure_storage
    from fundforge.infrastructure.database.session import engine

    ensure_storage()
    with engine.begin() as connection:
        Base.metadata.create_all(connection)
        apply(connection)
