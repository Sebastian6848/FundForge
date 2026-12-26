import logging
import threading

from apps.worker.lifecycle import schedule_rankings
from fundforge.infrastructure.database.session import SessionLocal, init_db
from fundforge.jobs.research import run_industry_rebuild
from fundforge.jobs.screening import batch_fill_risk_metrics, batch_update_fund_data
from fundforge.jobs.state import INDUSTRY, TaskInterrupted, _set_screening_progress, claim

logger = logging.getLogger(__name__)
HANDLERS = {
    "screening_update": batch_update_fund_data,
    "fill_risk": batch_fill_risk_metrics,
    INDUSTRY: run_industry_rebuild,
}


def run_once(sessions=SessionLocal):
    with sessions() as db:
        job = claim(db)
        if not job:
            return False
        task_id, kind, options = job
        try:
            if db.info["attempt"] > 3:
                raise RuntimeError("连续中断三次，请检查数据源后重新启动任务")
            HANDLERS[kind](db, task_id=task_id, **options)
        except TaskInterrupted:
            logger.info("Stopped refresh %s", task_id)
        except Exception as exc:
            logger.exception("Refresh %s failed", task_id)
            db.rollback()
            try:
                _set_screening_progress(db, task_id, status="failed", message=str(exc)[:300])
            except TaskInterrupted:
                pass
        return True


def serve(stop):
    schedule_rankings(stop)
    while not stop.is_set():
        try:
            if run_once():
                continue
        except Exception:
            logger.exception("Unable to poll refresh queue")
        stop.wait(1)


def main():
    init_db()
    serve(threading.Event())


if __name__ == "__main__":
    main()
