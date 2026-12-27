from flask import Blueprint, jsonify, request

from fundforge.data.gateway import gateway

bp = Blueprint("overview", __name__, url_prefix="/api/market")


@bp.get("/overview")
def overview():
    return jsonify(gateway.market_overview())


@bp.get("/news")
def flash_news():
    return jsonify(
        gateway.news(request.args.get("count", 30, type=int), request.args.get("page", 1, type=int))
    )


@bp.get("/sectors")
def sector_rank():
    return jsonify(gateway.sectors(request.args.get("limit", 90, type=int)))


@bp.get("/sector/<code>/constituents")
def constituents(code):
    return jsonify(gateway.constituents(code))


@bp.get("/index")
def market_index():
    return jsonify(gateway.market_index())


@bp.get("/gold/realtime")
def gold_realtime():
    return jsonify(gateway.gold())


@bp.get("/gold/history")
def gold_history():
    return jsonify(gateway.gold_history(days=request.args.get("days", 10, type=int)))


@bp.get("/volume")
def trading_volume():
    return jsonify(gateway.trading_volume())


@bp.get("/indices/intraday")
def intraday():
    return jsonify(gateway.intraday())


@bp.get("/sessions")
def sessions():
    return jsonify(gateway.market_sessions())


@bp.get("/world")
def world():
    return jsonify(gateway.world_market(request.args.get("region", "asia")))


@bp.get("/heatmap")
def heatmap():
    return jsonify(gateway.market_heatmap(request.args.get("market", "cn")))


@bp.get("/world-news")
def world_news():
    return jsonify(gateway.world_news())


@bp.get("/trends")
def trends():
    return jsonify(gateway.market_trends(request.args.get("group", "cn")))
