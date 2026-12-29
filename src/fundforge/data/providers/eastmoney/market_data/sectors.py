from fundforge.data.cleaning.sectors import normalize_boards


def boards(limit):
    import akshare as ak

    return normalize_boards(ak.stock_board_industry_name_em(), limit, {
        "name": "板块名称",
        "code": "板块代码",
        "price": "最新价",
        "changePercent": "涨跌幅",
        "riseCount": "上涨家数",
        "fallCount": "下跌家数",
        "leadingStock": "领涨股票",
        "leadingStockChangePercent": "领涨股票-涨跌幅",
    })
