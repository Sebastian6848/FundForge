from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text

from .base import Base


class DataFetchTask(Base):
    """Persistent progress for long-running data refresh jobs."""

    __tablename__ = 'data_fetch_task'

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_type = Column(String(50), nullable=False, index=True)
    status = Column(String(20), default='running', index=True)
    target_count = Column(Integer, default=0)
    current_count = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    fail_count = Column(Integer, default=0)
    current_item = Column(String(200))
    message = Column(String(300))
    options_json = Column(Text)
    error_message = Column(Text)
    started_time = Column(DateTime, default=datetime.now)
    finished_time = Column(DateTime)
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    active_group = Column(String(50), unique=True)
    attempts = Column(Integer, nullable=False, default=0, server_default="0")
