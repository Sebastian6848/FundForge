from datetime import datetime

from fundforge.jobs.research import (
    _latest_research_industry_task,
    _task_to_research_status,
)
from fundforge.jobs.state import INDUSTRY, enqueue
from fundforge.market.dashboard import (
    _build_research_fund_dashboard,
    _build_research_market_stats,
)
from fundforge.market.etf import (
    _build_etf_tracking_snapshot,
    _build_research_etf_tracking,
)
from fundforge.market.industry import _industry_performance_payload
from fundforge.market.sectors import _build_research_sector_summary


def get_research_dashboard(db, limit, etf_limit):
    return {
        "market_stats": _build_research_market_stats(db),
        "fund_dashboard": _build_research_fund_dashboard(db, limit=max(1, min(limit, 20))),
        "etf_tracking": _build_research_etf_tracking(db, limit=max(10, min(etf_limit, 300))),
        "industry_performance": _industry_performance_payload(db),
        "industry_performance_task": _task_to_research_status(_latest_research_industry_task(db)),
        "updated_at": datetime.now().isoformat(),
        "data_source": {
            "primary": "funds.db",
            "industry_performance": "funds.db fund industry tags + screening performance",
            "etf_net_flow": "not_available",
        },
    }


def market_stats(db):
    return _build_research_market_stats(db)


def fund_dashboard(db, limit=5):
    return _build_research_fund_dashboard(db, limit=max(1, min(limit, 20)))


def etf_tracking(db, limit=80, refresh=False):
    limit = max(10, min(limit, 300))
    if refresh:
        return _build_etf_tracking_snapshot(db, limit=limit, refresh=True)
    return _build_research_etf_tracking(db, limit=limit)


def sector_summary(limit=50):
    return _build_research_sector_summary(limit=max(10, min(limit, 200)))


def industry_performance(db):
    return dict(
        _industry_performance_payload(db),
        task_status=_task_to_research_status(_latest_research_industry_task(db)),
    )


def rebuild_industry_performance(db):
    task, created = enqueue(db, INDUSTRY, message="后台汇总板块行情...")
    return {
        "success": True,
        "accepted" if created else "already_running": True,
        "task_status": _task_to_research_status(task),
        "data": _industry_performance_payload(db),
    }
