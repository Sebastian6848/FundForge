from flask import Blueprint, jsonify, request

from apps.api.dependencies import get_db
from fundforge.application import research

bp = Blueprint('research', __name__)


@bp.route('/api/research/market-stats', methods=['GET'])
def get_research_market_stats():
    return jsonify(research.market_stats(get_db()))


@bp.get('/api/research/fund-dashboard')
def get_research_fund_dashboard():
    return jsonify(research.fund_dashboard(get_db(), request.args.get('limit', 5, type=int)))


@bp.get('/api/research/etf-tracking')
def get_research_etf_tracking():
    refresh = request.args.get('refresh', '').lower() in ('1', 'true', 'yes')
    return jsonify(research.etf_tracking(get_db(), request.args.get('limit', 80, type=int), refresh))


@bp.get('/api/research/sector-summary')
def get_research_sector_summary():
    return jsonify(research.sector_summary(request.args.get('limit', 50, type=int)))


@bp.get('/api/research/industry-performance')
def get_research_industry_performance():
    return jsonify(research.industry_performance(get_db()))


@bp.post('/api/research/rebuild-industry-performance')
def rebuild_research_industry_performance():
    return jsonify(research.rebuild_industry_performance(get_db())), 202


@bp.route('/api/research/dashboard', methods=['GET'])
def get_research_dashboard():
    return jsonify(
        research.get_research_dashboard(
            get_db(), request.args.get('limit', 5, type=int), request.args.get('etf_limit', 80, type=int)
        )
    )
