from fundforge.data.providers.akshare.sectors import _safe_float, normalize_boards


def boards(limit):
    import akshare as ak

    return normalize_boards(ak.stock_board_industry_summary_ths(), limit)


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
                "price": _safe_float(row.get("最新价", 0)),
                "changePercent": _safe_float(row.get("涨跌幅", 0)),
                "change": _safe_float(row.get("涨跌额", 0)),
            }
        )
    return rows[:limit]
