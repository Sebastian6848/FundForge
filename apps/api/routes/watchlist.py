from flask import Blueprint, jsonify, request

from apps.api.dependencies import get_db
from fundforge.portfolio import watchlist

bp = Blueprint('watchlist', __name__)


@bp.route('/api/watchlist', methods=['GET'])
def get_watchlist():
    return jsonify(watchlist.get_watchlist(get_db()))


@bp.route('/api/watchlist/<fund_code>', methods=['GET'])
def check_watchlist(fund_code):
    return jsonify(watchlist.check_watchlist(get_db(), fund_code))


@bp.route('/api/watchlist', methods=['POST'])
def add_to_watchlist():
    return jsonify(watchlist.add_to_watchlist(get_db(), request.get_json())), 201


@bp.route('/api/watchlist/<fund_code>', methods=['DELETE'])
def remove_from_watchlist(fund_code):
    return jsonify(watchlist.remove_from_watchlist(get_db(), fund_code))


@bp.route('/api/watchlist/batch-delete', methods=['POST'])
def batch_delete_from_watchlist():
    return jsonify(watchlist.batch_delete_from_watchlist(get_db(), request.get_json()))


@bp.route('/api/watchlist/reorder', methods=['PUT'])
def reorder_watchlist():
    return jsonify(watchlist.reorder_watchlist(get_db(), request.get_json()))


@bp.route('/api/watchlist/groups', methods=['GET'])
def get_groups():
    return jsonify(watchlist.get_groups(get_db()))


@bp.route('/api/watchlist/groups', methods=['POST'])
def create_group():
    return jsonify(watchlist.create_group(get_db(), request.get_json())), 201


@bp.route('/api/watchlist/groups/<int:group_id>', methods=['PUT'])
def update_group(group_id):
    return jsonify(watchlist.update_group(get_db(), group_id, request.get_json()))


@bp.route('/api/watchlist/groups/<int:group_id>', methods=['DELETE'])
def delete_group(group_id):
    return jsonify(watchlist.delete_group(get_db(), group_id))


@bp.route('/api/watchlist/groups/reorder', methods=['PUT'])
def reorder_groups():
    return jsonify(watchlist.reorder_groups(get_db(), request.get_json()))


@bp.route('/api/watchlist/move', methods=['PUT'])
def move_fund_to_group():
    return jsonify(watchlist.move_fund_to_group(get_db(), request.get_json()))


@bp.route('/api/watchlist/refresh-estimates', methods=['GET', 'POST'])
def refresh_watchlist_estimates():
    return jsonify(watchlist.refresh_watchlist_estimates(get_db()))
