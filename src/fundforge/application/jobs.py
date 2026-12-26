from sqlalchemy import desc, func

from fundforge.analytics.ranking import calculate_same_type_rankings
from fundforge.core.errors import ServiceError
from fundforge.infrastructure.database.models import (
    FundBasicInfo,
    FundIndustryTag,
    FundNavHistory,
    FundRiskMetrics,
    FundScreeningRank,
)
from fundforge.jobs.state import _latest_active_task, _task_to_update_status, enqueue, stop_screening


def start_fill_risk(db):
    task, _ = enqueue(db, "fill_risk", message="补充风险指标...")
    return {"message": "补充风险指标任务已启动", "task_id": task.id}


def get_screening_status(db):
    """获取筛选数据库状态"""

    # 统计各表数量
    basic_count = db.query(FundBasicInfo).count()
    risk_count = db.query(FundRiskMetrics).filter(FundRiskMetrics.sharpe_ratio_1y.isnot(None)).count()
    rank_count = db.query(FundScreeningRank).count()
    industry_tag_count = db.query(FundIndustryTag).count()
    nav_history_count = db.query(FundNavHistory).count()
    pass_4433_count = db.query(FundScreeningRank).filter(FundScreeningRank.pass_4433 == 1).count()

    # 获取最新更新时间
    latest = db.query(FundBasicInfo).order_by(desc(FundBasicInfo.updated_time)).first()
    latest_update = latest.updated_time.isoformat() if latest and latest.updated_time else None

    # 获取各类型数量
    type_counts = {}
    types = (
        db.query(FundBasicInfo.fund_type, func.count(FundBasicInfo.fund_code))
        .group_by(FundBasicInfo.fund_type)
        .all()
    )
    for t, c in types:
        if t:
            type_counts[t] = c

    latest_task = _latest_active_task(db)

    return {
        'basic_count': basic_count,
        'risk_metrics_count': risk_count,
        'ranking_count': rank_count,
        'industry_tag_count': industry_tag_count,
        'nav_history_count': nav_history_count,
        'pass_4433_count': pass_4433_count,
        'latest_update': latest_update,
        'type_counts': type_counts,
        'update_status': _task_to_update_status(latest_task),
    }


def get_screening_progress(db):
    return _task_to_update_status(_latest_active_task(db))


def start_screening_update(db, data):
    options = {
        "fund_types": data.get("fund_types") or [],
        "limit": data.get("limit"),
        "mode": data.get("mode") or "sync_nav",
        "industry_limit": data.get("industry_limit"),
        "build_industry_dictionary": bool(data.get("build_industry_dictionary", True)),
        "tasks": data.get("tasks") or {},
    }
    task, _ = enqueue(db, "screening_update", options, message="更新任务已启动")
    return {"message": "更新任务已启动", "task_id": task.id, **options}


def stop_screening_update(db):
    stop_screening(db)
    return {"message": "已停止并重置状态"}


def recalculate_rankings(db):
    """重新计算同类型排名和4433法则标记"""
    try:
        calculate_same_type_rankings(db)

        # 统计结果
        stats = (
            db.query(
                FundBasicInfo.fund_type,
                func.count(FundScreeningRank.fund_code).label('total'),
                func.sum(FundScreeningRank.pass_4433).label('pass_count'),
            )
            .join(FundScreeningRank, FundBasicInfo.fund_code == FundScreeningRank.fund_code)
            .group_by(FundBasicInfo.fund_type)
            .all()
        )

        type_stats = {}
        for fund_type, total, pass_count in stats:
            if fund_type:
                type_stats[fund_type] = {
                    'total': total,
                    'pass_4433': pass_count or 0,
                    'pass_rate': round((pass_count or 0) / total * 100, 2) if total > 0 else 0,
                }

        return {'success': True, 'message': '同类型排名计算完成', 'stats': type_stats}
    except Exception as e:
        raise ServiceError({'success': False, 'error': str(e)}, 500)
