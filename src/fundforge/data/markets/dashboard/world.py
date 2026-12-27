"""Global quote universe, shared by the dashboard and legacy market summaries."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

from fundforge.data.cache.dashboard import read
from fundforge.data.cleaning.series import invalid, number
from fundforge.data.providers.cnn.api import sentiment
from fundforge.data.providers.sina.api import indices as sina
from fundforge.data.providers.tradingview.api import board as scanner
from fundforge.data.providers.yahoo.api import board as yahoo

GROUPS = {
    "asia": {
        "SSE": "上证指数",
        "SZ": "深证成指",
        "CSI300": "沪深300",
        "CYB": "创业板指",
        "STAR50": "科创50",
        "A50": "富时中国A50",
        "HSI": "恒生指数",
        "HSTECH": "恒生科技",
        "N225": "日经225",
        "KOSPI": "韩国综合",
        "TWII": "台湾加权",
        "NIFTY": "印度 NIFTY 50",
    },
    "us": {
        "SPX": "标普500",
        "IXIC": "纳斯达克",
        "DJI": "道琼斯",
        "RUT": "罗素2000",
        "SOX": "费城半导体",
        "NDX": "纳斯达克100",
    },
    "europe": {
        "DAX": "德国DAX",
        "FTSE": "英国富时100",
        "CAC": "法国CAC40",
        "SX5E": "欧洲斯托克50",
        "IBEX": "西班牙 IBEX",
        "SMI": "瑞士 SMI",
    },
    "macro": {
        "CNN": "CNN 恐惧与贪婪",
        "VIX": "VIX 恐慌指数",
        "US10Y": "美债10年收益率",
        "DXY": "美元指数",
        "CNH": "美元 / 离岸人民币",
        "XAU": "现货黄金",
        "WTI": "WTI 原油",
        "BTC": "比特币",
        "JPY": "美元 / 日元",
        "EUR": "欧元 / 美元",
        "XAG": "现货白银",
        "BRENT": "布伦特原油",
        "ETH": "以太坊",
    },
}
ZONES = {
    "IBEX": "Europe/Madrid",
    "SMI": "Europe/Zurich",
    "HSI": "Asia/Hong_Kong",
    "HSTECH": "Asia/Hong_Kong",
    "N225": "Asia/Tokyo",
    "KOSPI": "Asia/Seoul",
    "TWII": "Asia/Taipei",
    "NIFTY": "Asia/Kolkata",
    "FTSE": "Europe/London",
    "DAX": "Europe/Berlin",
    "CAC": "Europe/Paris",
    "SX5E": "Europe/Paris",
}
_pool = ThreadPoolExecutor(max_workers=10, thread_name_prefix="world-quotes")


def _series(key):
    return read(("chart", key), lambda: yahoo.intraday(key), 120)


def _combine(key, name, region, snapshot, stale, chart, old):
    zone = ZONES.get(key, "Asia/Shanghai" if region == "asia" else "America/New_York")
    row = {"code": key, "name": name, "zone": zone, "points": []}
    if chart and (not snapshot or stale and not old):
        return row | chart | {"stale": old}
    if not snapshot:
        return row
    row.update(snapshot, stale=stale)
    if region == "macro":
        row["points"] = []
        return row
    if chart and chart["points"] and not old and snapshot.get("as_of"):
        local = ZoneInfo(zone)
        quote_day = datetime.fromisoformat(snapshot["as_of"]).astimezone(local).date()
        points = [pt for pt in chart["points"] if datetime.fromtimestamp(pt[0], local).date() == quote_day]
        if len(points) > 1:
            row.update(points=points, chart_source=chart["source"])
    return row


def _domestic_fallback(rows):
    missing = {row["name"]: row for row in rows if row.get("price") is None}
    if not missing:
        return
    data = sina.get_market_index()
    for quote in data.get("data", []):
        row = missing.get(quote["name"])
        price, prev = number(quote["price"]), number(quote.get("prev_close"))
        if row and price and price > 0 and prev and prev > 0:
            row.update(
                price=price,
                change=price - prev,
                pct=(price / prev - 1) * 100,
                source="新浪财经",
                stale=data.get("source") == "stale_cache",
            )


def world(region):
    if region not in GROUPS:
        raise invalid("Unknown market region")
    group = GROUPS[region]
    charts = {}
    if region == "macro":
        charts["CNN"] = _pool.submit(read, "sentiment", sentiment, 300)
    else:
        charts = {key: _pool.submit(_series, key) for key in group if key != "A50"}
    snapshots, stale = read("scanner", scanner.snapshots)
    snapshots = snapshots or {}
    for key in group:
        if key not in charts and key not in snapshots:
            charts[key] = _pool.submit(_series, key)
    rows = []
    for key, name in group.items():
        chart, old = charts[key].result() if key in charts else (None, False)
        rows.append(_combine(key, name, region, snapshots.get(key), stale, chart, old))
    if region == "asia":
        _domestic_fallback(rows)
    missing = [r["code"] for r in rows if r.get("price") is None]
    return {"success": len(missing) < len(group), "data": rows, "missing": missing}


def supplement(items):
    """Keep existing identifiers and fill absent markets even on bridge success."""
    snapshots, stale = read("scanner", scanner.snapshots)
    names = {item["name"] for item in items}
    for region in ("asia", "us", "europe"):
        for key, name in GROUPS[region].items():
            row = (snapshots or {}).get(key)
            if not row or name in names:
                continue
            market = {"us": "美股", "europe": "全球", "asia": "全球"}[region]
            if key in {"SSE", "SZ", "CYB", "CSI300", "STAR50"}:
                market = "A股"
            if key in {"HSI", "HSTECH"}:
                market = "港股"
            items.append(
                {
                    "code": key,
                    "name": name,
                    "market": market,
                    "price": f"{row['price']:.2f}",
                    "prev_close": row["price"] - row["change"],
                    "raw_change": row["pct"],
                    "change_pct": f"{row['pct']:+.2f}%",
                    "source": row["source"],
                    "stale": stale,
                }
            )
    return items
