import logging
import threading
from datetime import datetime, timedelta

from sqlalchemy import func, select

from fundforge.analytics.ranking import calculate_same_type_rankings
from fundforge.infrastructure.database.models import FundScreeningRank
from fundforge.infrastructure.database.session import SessionLocal


def schedule_rankings(stop):
    def refresh():
        while not stop.wait(3600):
            try:
                with SessionLocal.begin() as db:
                    latest = db.scalar(select(func.max(FundScreeningRank.updated_time)))
                    if latest is None or datetime.now() - latest > timedelta(days=7):
                        calculate_same_type_rankings(db)
            except Exception:
                logging.exception("每周同类排名计算失败")

    threading.Thread(target=refresh, daemon=True, name="weekly-ranking").start()
