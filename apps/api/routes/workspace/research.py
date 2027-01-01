from flask import Blueprint, jsonify, request

from fundforge.application import research

bp = Blueprint('research', __name__)


@bp.route('/api/research/market-stats', methods=['GET'])
def get_research_market_stats():
    return jsonify(research.market_stats())


@bp.get('/api/research/fund-dashboard')
def get_research_fund_dashboard():
    return jsonify(research.fund_dashboard(max(1, min(request.args.get('limit', 5, type=int), 100))))


@bp.get('/api/research/etf-tracking')
def get_research_etf_tracking():
    limit = max(10, min(request.args.get('limit', 80, type=int), 300))
    return jsonify(research.etf_tracking(limit))


@bp.get('/api/research/sector-summary')
def get_research_sector_summary():
    return jsonify(research.sector_summary(request.args.get('limit', 50, type=int)))


@bp.get('/api/research/industry-performance')
def get_research_industry_performance():
    return jsonify(research.industry_performance())


@bp.route('/api/research/dashboard', methods=['GET'])
def get_research_dashboard():
    return jsonify(
        research.get_research_dashboard(
            request.args.get('limit', 5, type=int), request.args.get('etf_limit', 80, type=int)
        )
    )


@bp.get('/api/research/ranking-overlap')
def ranking_overlap():
    return jsonify(research.ranking_overlap(request.args.get('category', 'gp'), request.args.get('period', '1m')))


@bp.get('/api/research/pulse')
def market_pulse():
    from fundforge.data.gateway import gateway

    return jsonify(gateway.market_pulse())


@bp.get('/api/research/series/<group>')
def research_series(group):
    from fundforge.data.gateway import gateway

    return jsonify(gateway.research_series(group, request.args.get('code', '')))
