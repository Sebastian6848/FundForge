"""Classify only the names returned by the current index fund leaderboard."""

from collections import defaultdict

from fundforge.analytics.fund_industry import fund_text_industry_fallback
from fundforge.data.gateway import gateway
from fundforge.market.dashboard import group_card


def industry_performance(limit=20):
    board = gateway.rankings("zs", "1y", page_size=500, fresh=True)
    groups = defaultdict(list)
    for row in board["data"]:
        tag = fund_text_industry_fallback(row["name"])
        if tag and row.get("return1y") is not None:
            groups[tag["name"]].append(row)
    cards = [
        group_card(name, name, board["source"], rows, limit)
        for name, rows in sorted(groups.items(), key=lambda entry: -len(entry[1]))
    ]
    return {"cards": cards, "source": board["source"], "sample_size": len(board["data"])}
