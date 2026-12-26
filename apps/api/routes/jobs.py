from flask import Blueprint, jsonify, request

from apps.api.dependencies import get_db
from fundforge.application import jobs

bp = Blueprint('jobs', __name__)


@bp.route('/api/screening/fill-risk', methods=['POST'])
def start_fill_risk():
    return jsonify(jobs.start_fill_risk(get_db()))


@bp.route('/api/screening/status', methods=['GET'])
def get_screening_status():
    return jsonify(jobs.get_screening_status(get_db()))


@bp.route('/api/screening/progress', methods=['GET'])
def get_screening_progress():
    return jsonify(jobs.get_screening_progress(get_db()))


@bp.route('/api/screening/update', methods=['POST'])
def start_screening_update():
    return jsonify(jobs.start_screening_update(get_db(), request.get_json() or {}))


@bp.route('/api/screening/stop', methods=['POST'])
def stop_screening_update():
    return jsonify(jobs.stop_screening_update(get_db()))


@bp.route('/api/screening/recalculate-rankings', methods=['POST'])
def recalculate_rankings():
    return jsonify(jobs.recalculate_rankings(get_db()))
