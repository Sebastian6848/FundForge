from flask import Blueprint, jsonify, request

from apps.api.dependencies import get_db
from fundforge.backtesting.service import fixed_investment, run_backtest

bp = Blueprint('backtesting', __name__)


@bp.route('/api/backtest/strategy', methods=['POST'])
def backtest_strategy():
    return jsonify(run_backtest(get_db(), request.get_json() or {}))


@bp.route('/api/backtest/fixed-investment', methods=['POST'])
def backtest_fixed_investment():
    return jsonify(fixed_investment(get_db(), request.get_json() or {}))
