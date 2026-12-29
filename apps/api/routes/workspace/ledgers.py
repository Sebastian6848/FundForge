from flask import Blueprint, jsonify, request

from apps.api import dependencies
from fundforge.sdk import FundForge

bp = Blueprint("ledgers", __name__, url_prefix="/api/ledgers")


def _sdk():
    return FundForge(dependencies.SessionLocal)


@bp.after_request
def private(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("")
def list_ledgers():
    return jsonify(_sdk().list_ledgers())


@bp.post("")
def save_ledger():
    body = request.get_json()
    if not isinstance(body, dict):
        return jsonify(error="请提供账本对象"), 400
    return jsonify(
        _sdk().save_ledger(
            body.get("name"), body.get("positions"), body.get("id", 0), body.get("revision", 0)
        )
    )


@bp.get("/<int:ledger_id>")
def analyze(ledger_id):
    return jsonify(_sdk().analyze_ledger(ledger_id, request.args.get("penetrate") == "1"))
