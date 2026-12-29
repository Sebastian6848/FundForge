from flask import Blueprint, jsonify

from apps.api.dependencies import get_db, json_object
from fundforge.backtesting.service import fixed_investment, run_backtest

bp = Blueprint('backtesting', __name__)


@bp.route('/api/backtest/strategy', methods=['POST'])
def backtest_strategy():
    return jsonify(run_backtest(get_db(), json_object()))


@bp.route('/api/backtest/fixed-investment', methods=['POST'])
def backtest_fixed_investment():
    return jsonify(fixed_investment(get_db(), json_object()))
