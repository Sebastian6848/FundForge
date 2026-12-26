"""Durable work queue for existing dashboard refresh jobs."""

from datetime import datetime, timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError

from fundforge.core.errors import ServiceError
from fundforge.core.json import _json_dumps, _json_loads
from fundforge.infrastructure.database.models import DataFetchTask as Task

SCREENING = ("screening_update", "fill_risk")
INDUSTRY = "research_industry_performance"
ACTIVE = ("queued", "running")


class TaskInterrupted(Exception):
    """The user stopped this run or a replacement worker claimed it."""


def _latest_active_task(db):
    return db.scalar(select(Task).where(Task.task_type.in_(SCREENING)).order_by(Task.id.desc()).limit(1))


def _is_active_task(task):
    return task is not None and task.status in ACTIVE


def enqueue(db, task_type, options=None, message="等待执行"):
    group = "screening" if task_type in SCREENING else task_type
    task = Task(
        task_type=task_type,
        status="queued",
        active_group=group,
        options_json=_json_dumps(options or {}),
        message=message,
    )
    db.add(task)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Task).where(Task.active_group == group))
        if existing is None:
            raise
        if task_type == INDUSTRY:
            return existing, False
        raise ServiceError({"error": "更新任务正在进行中", "status": _task_to_update_status(existing)}, 409)
    return task, True


def claim(db):
    """Compare-and-set on a single eligible row. Interrupted jobs replay their upserts."""
    now = datetime.now()
    available = or_(
        Task.status == "queued", (Task.status == "running") & (Task.updated_time < now - timedelta(hours=1))
    )
    task_id = db.scalar(select(Task.id).where(available).order_by(Task.id).limit(1))
    if task_id is None:
        return None
    changed = db.execute(
        update(Task)
        .where(Task.id == task_id, available)
        .values(
            status="running",
            started_time=now,
            updated_time=now,
            attempts=Task.attempts + 1,
            message="开始执行",
            current_item="",
            current_count=0,
            success_count=0,
            fail_count=0,
        )
    )
    db.commit()
    if not changed.rowcount:
        return None
    task = db.get(Task, task_id)
    db.info["attempt"] = task.attempts
    return task_id, task.task_type, _json_loads(task.options_json, {})


def stop_screening(db):
    db.execute(
        update(Task)
        .where(Task.active_group == "screening")
        .values(status="stopped", active_group=None, finished_time=datetime.now(), message="已手动停止")
    )
    db.commit()


def _task_to_update_status(task):
    if not task:
        return dict(
            running=False, progress=0, total=0, current_fund="", success_count=0, fail_count=0, message=""
        )
    return dict(
        task_id=task.id,
        running=_is_active_task(task),
        progress=task.current_count or 0,
        total=task.target_count or 0,
        current_fund=task.current_item or "",
        success_count=task.success_count or 0,
        fail_count=task.fail_count or 0,
        message=task.message or "",
        status=task.status,
        started_time=task.started_time.isoformat() if task.started_time else None,
        finished_time=task.finished_time.isoformat() if task.finished_time else None,
    )


def _set_screening_progress(db=None, task_id=None, **fields):
    if not task_id:
        return
    fields["updated_time"] = datetime.now()
    if fields.get("status") in ("finished", "failed", "stopped"):
        fields.update(finished_time=fields["updated_time"], active_group=None)
    changed = db.execute(
        update(Task)
        .where(Task.id == task_id, Task.status == "running", Task.attempts == db.info["attempt"])
        .values(**fields)
    )
    if not changed.rowcount:
        db.rollback()
        raise TaskInterrupted()
    db.commit()
