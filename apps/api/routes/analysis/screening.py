from flask import Blueprint, jsonify, request

from apps.api.dependencies import get_db
from fundforge.application import screening
from fundforge.screening.engine import screen

bp = Blueprint('screening', __name__)


@bp.route('/api/screening/available-types', methods=['POST'])
def get_available_fund_types():
    return jsonify(screening.get_available_fund_types(get_db(), request.get_json() or {}))


@bp.route('/api/screening/industry-tags', methods=['GET'])
def get_screening_industry_tags():
    return jsonify(screening.get_screening_industry_tags(get_db()))


@bp.route('/api/screening/rebuild-industry-tags', methods=['POST'])
def rebuild_screening_industry_tags():
    return jsonify(screening.rebuild_screening_industry_tags(get_db(), request.get_json() or {}))


@bp.route('/api/screening/stock-industry/status', methods=['GET'])
def get_stock_industry_status():
    return jsonify(screening.get_stock_industry_status(get_db()))


@bp.route('/api/screening/stock-industry/warmup', methods=['POST'])
def warmup_stock_industry():
    return jsonify(screening.warmup_stock_industry(get_db(), request.get_json() or {}))


@bp.route('/api/screening/stock-industry/build-akshare', methods=['POST'])
def build_stock_industry_from_akshare():
    return jsonify(screening.build_stock_industry_from_akshare(get_db(), request.get_json() or {}))


@bp.route('/api/screening/query', methods=['POST'])
def query_screening_funds():
    return jsonify(screen(get_db(), request.get_json() or {}))


@bp.route('/api/screening/strategies', methods=['GET'])
def get_screening_strategies():
    return jsonify(screening.get_screening_strategies())


@bp.route('/api/screening/fund/<fund_code>', methods=['GET'])
def get_screening_fund_detail(fund_code):
    return jsonify(screening.get_screening_fund_detail(get_db(), fund_code))


@bp.route('/api/screening/update-single/<fund_code>', methods=['POST'])
def update_single_fund(fund_code):
    return jsonify(screening.update_single_fund(get_db(), fund_code))
