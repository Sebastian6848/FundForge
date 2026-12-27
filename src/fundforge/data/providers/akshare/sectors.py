def normalize_boards(df, limit):
    if df is None or df.empty:
        return []
    rows = []
    for _, row in df.head(max(limit, 80)).iterrows():
        name = row.get("板块") or row.get("板块名称") or row.get("名称")
        if not name:
            continue
        change = row.get("涨跌幅") or row.get("涨幅") or 0
        # 同花顺: 净流入(亿) / 东财可能有不同的列名
        net_inflow = row.get("净流入") or row.get("主力净流入") or 0
        # akshare 返回的 总成交额 和 净流入 单位都是 亿
        # 统一转为 元 存储（与 East Money f62 字段一致）
        amount_yi = _safe_float(row.get("总成交额", 0))
        inflow_yi = _safe_float(net_inflow)
        rows.append(
            {
                "name": str(name),
                "code": str(row.get("板块代码", row.get("代码", ""))),
                "changePercent": _safe_float(change),
                "price": _safe_float(row.get("均价", 0)),
                "volume": _safe_float(row.get("总成交量", 0)),
                "amount": amount_yi * 1e8,  # 亿 → 元
                "mainNetInflow": inflow_yi * 1e8,  # 亿 → 元
                "riseCount": int(_safe_float(row.get("上涨家数", 0))),
                "fallCount": int(_safe_float(row.get("下跌家数", 0))),
                "leadingStock": str(row.get("领涨股", "")),
                "leadingStockPrice": _safe_float(row.get("领涨股-最新价", 0)),
                "leadingStockChangePercent": _safe_float(row.get("领涨股-涨跌幅", 0)),
            }
        )
    rows.sort(key=lambda x: x["changePercent"], reverse=True)
    return rows[:limit]


def _safe_float(val, default=0.0):
    try:
        if val in (None, "", "-", "--"):
            return default
        return float(val)
    except (ValueError, TypeError):
        return default
