from flask import Blueprint, jsonify, request

from apps.api.dependencies import get_db
from fundforge.application import funds
from fundforge.application.comparison import compare_peers
from fundforge.core.errors import ServiceError
from fundforge.data.gateway import gateway

bp = Blueprint('funds', __name__)


@bp.route('/api/fund/search', methods=['GET'])
def search_funds():
    """Search funds by keyword – DataService first, local cache fallback."""
    keyword = request.args.get('q', '')
    return jsonify({"data": gateway.search(keyword)})


@bp.route('/api/fund/search/status', methods=['GET'])
def get_search_status():
    """获取搜索数据库状态"""
    status = gateway.search_status()
    return jsonify(status)


@bp.route('/api/fund/search/update', methods=['POST'])
def update_search_database():
    """更新本地基金搜索数据库"""
    result = gateway.update_search()
    if result['success']:
        return jsonify(result)
    else:
        return jsonify(result), 500


@bp.route('/api/fund/<fund_code>', methods=['GET'])
def get_fund_detail(fund_code):
    return jsonify(gateway.fund_detail(fund_code, request.args.get("source", ""), db=get_db()))


@bp.route('/api/fund/<fund_code>/industry-exposure', methods=['GET'])
def get_fund_industry_exposure(fund_code):
    refresh = request.args.get('refresh', '').lower() in ('1', 'true', 'yes')
    return jsonify(funds.get_fund_industry_exposure(get_db(), fund_code, refresh))


@bp.route('/api/fund/<fund_code>/basic', methods=['GET'])
def get_fund_basic(fund_code):
    return jsonify(gateway.fund_basic(get_db(), fund_code))


@bp.get("/api/fund/<fund_code>/quote")
def get_fund_quote(fund_code):
    return jsonify(gateway.fund_quote(fund_code))


@bp.route('/api/fund/<fund_code>/trend', methods=['GET'])
def get_fund_trend(fund_code):
    return jsonify(gateway.fund_trend(get_db(), fund_code))


@bp.get("/api/fund/<fund_code>/nav-history")
def get_nav_history(fund_code):
    snapshot_id = request.args.get("snapshot_id")
    result = gateway.nav_history(
        fund_code,
        request.args.get("startDate", ""),
        request.args.get("endDate", ""),
        snapshot_id=snapshot_id,
        db=get_db() if snapshot_id else None,
    )
    return jsonify(result), 200 if result["success"] else 404


@bp.route('/api/fund/<fund_code>/compare-data', methods=['GET'])
def get_fund_compare_data(fund_code):
    force_refresh = request.args.get('refresh', 'false').lower() == 'true'
    return jsonify(gateway.compare_data(get_db(), fund_code, force_refresh))


@bp.route('/api/fund/<fund_code>/data-versions', methods=['GET'])
def get_fund_data_versions(fund_code):
    return jsonify(funds.get_fund_data_versions(get_db(), fund_code))


@bp.route('/api/data/stats', methods=['GET'])
def get_data_stats():
    return jsonify(funds.get_data_stats(get_db()))


@bp.get("/api/fund/<fund_code>/filings")
def get_filings(fund_code):
    result = gateway.filings(fund_code)
    return jsonify(result), 200 if result["success"] else 503


@bp.get("/api/fund/<fund_code>/holdings")
def get_holdings(fund_code):
    db = get_db()
    with db.begin():
        result = gateway.holdings(
            fund_code, request.args.get("report_date", ""), request.args.get("source", "auto"), db=db
        )
    return jsonify(result), 200 if result["success"] else 404


def _integer(name, default):
    try:
        return int(request.args.get(name, default))
    except ValueError:
        raise ServiceError({"success": False, "error": f"Invalid {name}"}, 400) from None


@bp.get("/api/fund/comparison")
def compare_funds():
    return jsonify(compare_peers(
        request.args.get("codes", "").split(","),
        request.args.get("period", "1y"),
        validate_only=request.args.get("validate") == "1",
        disclosures=request.args.get("disclosures") == "1",
    ))


@bp.get("/api/fund/rankings")
def get_rankings():
    result = gateway.rankings(
        request.args.get("category", "all"),
        request.args.get("period", "1y"),
        _integer("page", 1),
        _integer("page_size", 50),
        request.args.get("source", "auto"),
    )
    return jsonify(result), 200 if result["success"] else 404


@bp.get("/api/fund/qdii")
def get_qdii():
    result = gateway.qdii(request.args.get("region", "A"))
    return jsonify(result), 200 if result["success"] else 503


@bp.get("/api/fund/institutional-holdings")
def institutional_holdings():
    result = gateway.institutional_holdings(
        request.args.get("report_date", ""),
        request.args.get("scope", "stock"),
        _integer("limit", 100),
    )
    return jsonify(result), 200 if result["success"] else 503
