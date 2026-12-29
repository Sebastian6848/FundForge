from fundforge.data.cleaning.sectors import normalize_boards
from fundforge.data.cleaning.series import number


def boards(limit):
    import akshare as ak

    return normalize_boards(ak.stock_board_industry_summary_ths(), limit, {
        "name": "板块",
        "changePercent": "涨跌幅",
        "price": "均价",
        "volume": "总成交量",
        "amount": "总成交额",
        "mainNetInflow": "净流入",
        "riseCount": "上涨家数",
        "fallCount": "下跌家数",
        "leadingStock": "领涨股",
        "leadingStockPrice": "领涨股-最新价",
        "leadingStockChangePercent": "领涨股-涨跌幅",
    }, scales={"amount": 1e8, "mainNetInflow": 1e8})


def constituents(board_code, limit):
    import akshare as ak

    df = ak.stock_board_cons_ths(board_code)
    if df is None or df.empty:
        return []
    rows = []
    for _, row in df.head(limit).iterrows():
        rows.append(
            {
                "code": str(row.get("代码", "")),
                "name": str(row.get("名称", "")),
                "price": number(row.get("最新价")),
                "changePercent": number(row.get("涨跌幅")),
                "change": number(row.get("涨跌额")),
            }
        )
    return rows[:limit]
