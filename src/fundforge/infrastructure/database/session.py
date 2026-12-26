import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from fundforge.core.settings import DATABASE_PATH, ensure_storage
from fundforge.infrastructure.database.models import Base

DATABASE_URL = os.environ.get("FUNDFORGE_DATABASE_URL", f"sqlite:///{DATABASE_PATH.as_posix()}")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False, "timeout": 30})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Serialize SQLite startup so the API and an external worker can start together."""
    ensure_storage()
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).with_name("migrations")))
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        Base.metadata.create_all(connection)
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
