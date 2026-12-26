from flask import Blueprint, jsonify, request

from apps.api.dependencies import get_db
from fundforge.application import funds
from fundforge.funds.comparison import compare_data
from fundforge.funds.detail import load_detail
from fundforge.funds.search import search
from fundforge.infrastructure.cache.fund_list import get_fund_list_cache

bp = Blueprint('funds', __name__)


@bp.route('/api/fund/search', methods=['GET'])
def search_funds():
    """Search funds by keyword – DataService first, local cache fallback."""
    keyword = request.args.get('q', '')
    return jsonify({"data": search(keyword)})


@bp.route('/api/fund/search/status', methods=['GET'])
def get_search_status():
    """获取搜索数据库状态"""
    status = get_fund_list_cache().get_status()
    return jsonify(status)


@bp.route('/api/fund/search/update', methods=['POST'])
def update_search_database():
    """更新本地基金搜索数据库"""
    result = get_fund_list_cache().update_from_api()
    if result['success']:
        return jsonify(result)
    else:
        return jsonify(result), 500


@bp.route('/api/fund/<fund_code>', methods=['GET'])
def get_fund_detail(fund_code):
    return jsonify(load_detail(get_db(), fund_code, request.args.get("source", "")))


@bp.route('/api/fund/<fund_code>/industry-exposure', methods=['GET'])
def get_fund_industry_exposure(fund_code):
    refresh = request.args.get('refresh', '').lower() in ('1', 'true', 'yes')
    return jsonify(funds.get_fund_industry_exposure(get_db(), fund_code, refresh))


@bp.route('/api/fund/<fund_code>/basic', methods=['GET'])
def get_fund_basic(fund_code):
    return jsonify(funds.get_fund_basic(get_db(), fund_code))


@bp.route('/api/fund/<fund_code>/trend', methods=['GET'])
def get_fund_trend(fund_code):
    return jsonify(funds.get_fund_trend(get_db(), fund_code))


@bp.route('/api/fund/<fund_code>/compare-data', methods=['GET'])
def get_fund_compare_data(fund_code):
    force_refresh = request.args.get('refresh', 'false').lower() == 'true'
    return jsonify(compare_data(get_db(), fund_code, force_refresh))


@bp.route('/api/fund/<fund_code>/data-versions', methods=['GET'])
def get_fund_data_versions(fund_code):
    return jsonify(funds.get_fund_data_versions(get_db(), fund_code))


@bp.route('/api/data/stats', methods=['GET'])
def get_data_stats():
    return jsonify(funds.get_data_stats(get_db()))
