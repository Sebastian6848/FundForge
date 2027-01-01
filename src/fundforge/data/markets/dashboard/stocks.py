"""Exchange-filtered A-share rankings, independent of sector leader cutoffs."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from fundforge.data.cache.dashboard import read
from fundforge.data.cleaning.series import invalid
from fundforge.data.cleaning.symbols import get_exchange
from fundforge.data.providers.sina.api import beijing_quotes
from fundforge.data.providers.tencent.api import mainland_rank_quotes

from .heatmap import heatmap


def _beijing():
    rows = beijing_quotes()
    if rows:
        return {"data": rows, "captured_at": datetime.now(UTC).isoformat()}


def _mainland():
    # Heatmap weights are share-class values, not company capitalizations.
    board = heatmap("cn")
    stocks = {}
    for sector in board["data"]:
        for group in sector["industries"]:
            for row in group["stocks"]:
                code = row["code"]
                venue = get_exchange(code)
                if venue in ("sh", "sz"):
                    stocks[code] = dict(
                        row,
                        exchange=venue,
                        sector=sector["name"],
                        industry=group["name"],
                        sectorPct=sector["pct"],
                    )
    quotes = mainland_rank_quotes(sorted(stocks))
    if quotes:
        return {
            "data": {code: {**stocks[code], **quote} for code, quote in quotes.items()},
            "captured_at": datetime.now(UTC).isoformat(),
            "stale": board["stale"],
            "excluded": len(stocks) - len(quotes),
        }


def stock_overview(exchange: str = "all", mode: str = "cap", page: int = 1, page_size: int = 20):
    if exchange not in ("all", "sh", "sz", "bj") or mode not in ("cap", "gain"):
        raise invalid("无效的交易所或排序")
    if page < 1 or page_size not in (20, 50, 100):
        raise invalid("无效的页码或每页数量")
    with ThreadPoolExecutor(max_workers=2) as pool:
        task = pool.submit(read, ("stock_overview", "bj"), _beijing, 300)
        mainland, mainland_stale = read(("stock_overview", "sh_sz"), _mainland, 300)
        beijing, stale = task.result()
    stocks = (mainland or {}).get("data", {})
    for row in (beijing or {}).get("data", []):
        stocks.setdefault(row["code"], dict(row, exchange="bj"))
    counts = dict.fromkeys(("sh", "sz", "bj"), 0)
    has_exchange = set()
    rows = []
    breadth = [0] * 7
    for row in stocks.values():
        venue = row["exchange"]
        has_exchange.add(venue)
        if exchange in ("all", venue):
            pct = row["pct"]
            distance = 3 if abs(pct) >= 5 else 2 if abs(pct) >= 2 else 1 if pct else 0
            bucket = 3 + (distance if pct > 0 else -distance)
            breadth[bucket] += 1
        if mode == "gain" and row["pct"] <= 0:
            continue
        counts[venue] += 1
        if exchange in ("all", venue):
            rows.append(row)
    field = "cap" if mode == "cap" else "pct"
    rows.sort(key=lambda row: (-row[field], row["code"]))
    page = min(page, max(1, (len(rows) + page_size - 1) // page_size))
    start = (page - 1) * page_size
    stamps = [feed["captured_at"] for feed in (mainland, beijing) if feed and feed.get("captured_at")]
    return {
        "success": bool(stocks),
        "data": rows[start : start + page_size],
        "total": len(rows),
        "page": page,
        "counts": counts,
        "breadth": breadth,
        "excluded": (mainland or {}).get("excluded", 0),
        "missing": sorted(counts.keys() - has_exchange),
        "captured_at": min(stamps, default=None),
        "stale": bool((mainland and (mainland_stale or mainland["stale"])) or (beijing and stale)),
    }
