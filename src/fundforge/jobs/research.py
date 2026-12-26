from sqlalchemy import desc

from fundforge.infrastructure.database.models import DataFetchTask, FundIndustryTag
from fundforge.jobs.state import _is_active_task, _set_screening_progress
from fundforge.market.industry import rebuild_industry_performance_stats


def _latest_research_industry_task(db):
    return (
        db.query(DataFetchTask)
        .filter(DataFetchTask.task_type == 'research_industry_performance')
        .order_by(desc(DataFetchTask.started_time), desc(DataFetchTask.id))
        .first()
    )


def _task_to_research_status(task):
    if not task:
        return {'running': False, 'status': 'idle', 'message': ''}
    return {
        'task_id': task.id,
        'running': _is_active_task(task),
        'status': task.status,
        'progress': task.current_count or 0,
        'total': task.target_count or 0,
        'success_count': task.success_count or 0,
        'fail_count': task.fail_count or 0,
        'message': task.message or '',
        'started_time': task.started_time.isoformat() if task.started_time else None,
        'finished_time': task.finished_time.isoformat() if task.finished_time else None,
    }


def run_industry_rebuild(db, task_id):
    total = db.query(FundIndustryTag).count()
    _set_screening_progress(db, task_id, target_count=total, message="后台汇总板块行情...")
    count = rebuild_industry_performance_stats(db)
    _set_screening_progress(
        db,
        task_id,
        status="finished",
        current_count=total or count,
        success_count=count,
        message=f"板块行情汇总完成，共 {count} 个板块",
    )
