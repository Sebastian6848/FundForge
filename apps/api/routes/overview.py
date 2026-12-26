from flask import Blueprint, jsonify, request

from fundforge.application import market
from fundforge.market.indices import indices
from fundforge.market.metals import metals
from fundforge.market.overview import get_market_overview
from fundforge.market.service import get_market_data_service
from fundforge.market.volume import volume

bp = Blueprint("overview", __name__, url_prefix="/api/market")


@bp.get("/overview")
def overview():
    return jsonify(get_market_overview())


@bp.get("/news")
def flash_news():
    return jsonify(
        market.get_flash_news(request.args.get("count", 30, type=int), request.args.get("page", 1, type=int))
    )


@bp.get("/sectors")
def sector_rank():
    limit = max(1, min(request.args.get("limit", 90, type=int), 120))
    result = get_market_data_service().get_industry_boards(page_size=limit)
    # This endpoint reports net flows in hundreds of millions of yuan.
    rows = [dict(row, raw_main_inflow=row["raw_main_inflow"] / 1e8) for row in result.get("data", [])[:limit]]
    return jsonify(dict(result, data=rows, total_count=len(rows), is_stale=result.get("is_stale", False)))


@bp.get("/sector/<code>/constituents")
def constituents(code):
    return jsonify(market.get_sector_constituents(code))


@bp.get("/index")
def market_index():
    return jsonify(market.get_market_index())


@bp.get("/gold/realtime")
def gold_realtime():
    return jsonify(metals.get_gold_realtime())


@bp.get("/gold/history")
def gold_history():
    return jsonify(metals.get_gold_history(days=request.args.get("days", 10, type=int)))


@bp.get("/volume")
def trading_volume():
    return jsonify(volume.get_a_volume_7days())


@bp.get("/indices/intraday")
def intraday():
    return jsonify(indices.get_indices_intraday())
