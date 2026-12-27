from collections import defaultdict
from datetime import UTC, datetime

from fundforge.data.cache.dashboard import read
from fundforge.data.cleaning.series import invalid
from fundforge.data.providers.tradingview.api import board


def _summary(name, rows):
    cap = sum(row["cap"] for row in rows)
    previous = sum(row["cap"] / (1 + row["pct"] / 100) for row in rows)
    return {
        "name": name,
        "cap": cap,
        "pct": (cap / previous - 1) * 100,
        "count": len(rows),
        "gainers": sum(row["pct"] > 0 for row in rows),
    }


def _industries(rows):
    groups = defaultdict(list)
    for item in rows:
        groups[item["industry"]].append(item)
    result = []
    for name, members in groups.items():
        group = _summary(name, members)
        group["stocks"] = [
            {key: r[key] for key in ("code", "name", "pct", "price", "cap")}
            for r in sorted(members, key=lambda r: -r["pct"])
        ]
        result.append(group)
    return sorted(result, key=lambda group: -group["pct"])


def _aggregate(market):
    groups = defaultdict(list)
    for item in board.members(market):
        groups[item["sector"]].append(item)
    sectors = []
    for name, rows in groups.items():
        sector = _summary(name, rows)
        sector["movers"] = sorted(
            (r for r in rows if r.get("name")), key=lambda r: (-abs(r["pct"]), -r["cap"])
        )[:5]
        sector["leaders"] = sorted(rows, key=lambda row: -row["cap"])[:5]
        if market == "cn":
            sector["industries"] = _industries(rows)
        sectors.append(sector)
    if sectors:
        return {
            "data": sorted(sectors, key=lambda item: -item["cap"]),
            "source": "TradingView",
            "currency": "CNY" if market == "cn" else "USD",
            "captured_at": datetime.now(UTC).isoformat(),
        }


def heatmap(market):
    if market not in {"cn", "sp500", "adr"}:
        raise invalid("Unknown heatmap market")
    result, stale = read(("heat", market), lambda: _aggregate(market), 300)
    return dict(result or {"data": []}, success=bool(result), stale=stale)
