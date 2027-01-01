from flask import Blueprint, jsonify, request

from fundforge.data.cleaning.series import invalid, is_mainland
from fundforge.data.gateway import gateway

bp = Blueprint('market', __name__)


@bp.get('/api/stock/overview')
def stock_overview():
    try:
        page = int(request.args.get("page", "1"))
        size = int(request.args.get("page_size", "20"))
    except ValueError as exc:
        raise invalid("页码和每页数量必须为整数") from exc
    return jsonify(gateway.stock_overview(
        request.args.get("exchange", "all"), request.args.get("mode", "cap"), page, size
    ))


@bp.get('/api/stock/search')
def search_stocks():
    return jsonify(gateway.search_stocks(request.args.get("q","")))


def _display_row(row, mainland):
    """Existing mainland charts label volume in lots."""
    if mainland and row.get("volume") is not None:
        return dict(row, volume=row["volume"] / 100)
    return row


@bp.get('/api/stock/<code>/quote')
def get_stock_quote(code):
    result = gateway.quote(code, **_options())
    if not result["success"]:
        return jsonify(result), 404
    row = result["data"]
    return jsonify(dict(result, data=_display_row(row, row["exchange"] in ("sh", "sz", "bj"))))


@bp.get('/api/stock/<code>/intraday')
def get_stock_intraday(code):
    result = gateway.stock_intraday(code, **_options())
    mainland = is_mainland(result["symbol"])
    return _response(dict(result, data=[_display_row(row, mainland) for row in result["data"]]))


@bp.get('/api/stock/<code>/kline')
def get_stock_kline(code):
    result = gateway.kline(
        code,
        request.args.get('period', 'daily'),
        request.args.get('adjust', 'qfq'),
        request.args.get('startDate', ''),
        request.args.get('endDate', ''),
        technical=request.args.get('technical') == '1',
        **_options(),
    )
    rows = [
        dict(_display_row(row, is_mainland(result["symbol"])), date=row["date"].replace("-", ""))
        for row in result["data"]
    ]
    return jsonify(dict(result, data=rows)), 200 if result["success"] else 404


def _options():
    return {
        'source': request.args.get("source", "auto"),
        'refresh': request.args.get("refresh", "").lower() in ("true", "1"),
    }


def _limit():
    try:
        return int(request.args.get("limit", "5"))
    except ValueError:
        raise invalid("Invalid limit") from None


def _response(result):
    return jsonify(result), 200 if result["success"] else 404


@bp.get('/api/stock/<code>/profile')
def get_stock_profile(code):
    return _response(gateway.company_profile(code, **_options()))


@bp.get('/api/stock/<code>/valuation')
def get_stock_valuation(code):
    return _response(gateway.valuation(code, **_options()))


@bp.get('/api/stock/<code>/financials')
def get_stock_financials(code):
    return _response(
        gateway.financial_statements(
            code,
            request.args.get("period", "annual"),
            request.args.get("statement", "all"),
            _limit(),
            **_options(),
        )
    )


@bp.get('/api/stock/<code>/dividends')
def get_stock_dividends(code):
    return _response(
        gateway.dividends(
            code, request.args.get("startDate", ""), request.args.get("endDate", ""), **_options()
        )
    )


@bp.get('/api/stock/<code>/detail')
def get_stock_detail(code):
    return _response(
        gateway.stock_detail(
            code, request.args.get("period", "annual"), _limit(), refresh=_options()["refresh"]
        )
    )
