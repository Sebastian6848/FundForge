"""Use current exchange quotes without persisting snapshots or mixing in fund NAVs."""

from fundforge.data.gateway import gateway


def etf_tracking(limit=80):
    try:
        rows = list(gateway.etf_quotes(800))
    except Exception:
        rows = []
    items = [
        {key: row.get(key) for key in (
            "fund_code", "fund_name", "latest_price", "change_percent", "amount",
            "discount_rate", "turnover_rate", "iopv", "source",
        )}
        for row in rows if row.get("fund_code") and row.get("latest_price") is not None
    ]
    items.sort(key=lambda row: (row["amount"] is not None, row["amount"] or 0), reverse=True)
    changes = [row["change_percent"] for row in items if row["change_percent"] is not None]
    amounts = [row["amount"] for row in items if row["amount"] is not None]
    return {
        "items": items[:limit],
        "summary": {
            "total": len(items),
            "positive": sum(value > 0 for value in changes),
            "negative": sum(value < 0 for value in changes),
            "flat": changes.count(0),
            "total_amount": sum(amounts) if amounts else None,
            "source": items[0]["source"] if items else None,
        },
    }
