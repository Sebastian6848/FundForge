from flask import Blueprint, jsonify, request

from apps.api.dependencies import get_db
from fundforge.application import research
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

bp = Blueprint('research', __name__)


@bp.route('/api/research/market-stats', methods=['GET'])
def get_research_market_stats():
    db = get_db()
    return jsonify(_build_research_market_stats(db))


@bp.route('/api/research/fund-dashboard', methods=['GET'])
def get_research_fund_dashboard():
    db = get_db()
    limit = request.args.get('limit', 5, type=int)
    return jsonify(_build_research_fund_dashboard(db, limit=max(1, min(limit, 20))))


@bp.route('/api/research/etf-tracking', methods=['GET'])
def get_research_etf_tracking():
    db = get_db()
    limit = request.args.get('limit', 80, type=int)
    refresh = str(request.args.get('refresh', '')).lower() in ('1', 'true', 'yes')
    if refresh:
        return jsonify(_build_etf_tracking_snapshot(db, limit=max(10, min(limit, 300)), refresh=True))
    return jsonify(_build_research_etf_tracking(db, limit=max(10, min(limit, 300))))


@bp.route('/api/research/sector-summary', methods=['GET'])
def get_research_sector_summary():
    limit = request.args.get('limit', 50, type=int)
    return jsonify(_build_research_sector_summary(limit=max(10, min(limit, 200))))


@bp.route('/api/research/industry-performance', methods=['GET'])
def get_research_industry_performance():
    db = get_db()
    payload = _industry_performance_payload(db)
    payload['task_status'] = _task_to_research_status(_latest_research_industry_task(db))
    return jsonify(payload)


@bp.route('/api/research/rebuild-industry-performance', methods=['POST'])
def rebuild_research_industry_performance():
    db = get_db()
    task, created = enqueue(db, INDUSTRY, message="后台汇总板块行情...")
    return jsonify(
        {
            "success": True,
            "accepted" if created else "already_running": True,
            "task_status": _task_to_research_status(task),
            "data": _industry_performance_payload(db),
        }
    ), 202


@bp.route('/api/research/dashboard', methods=['GET'])
def get_research_dashboard():
    return jsonify(
        research.get_research_dashboard(
            get_db(), request.args.get('limit', 5, type=int), request.args.get('etf_limit', 80, type=int)
        )
    )
