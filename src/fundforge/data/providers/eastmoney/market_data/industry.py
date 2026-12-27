import time

import requests

from fundforge.data.providers.akshare.rows import value


def hk_page(page, page_size):
    url = "https://datacenter.eastmoney.com/securities/api/data/v1/get"
    columns = "SECUCODE,SECURITY_CODE,ORG_NAME,ORG_EN_ABBR,BELONG_INDUSTRY,REG_PLACE"
    params = {
        "reportName": "RPT_HKF10_INFO_ORGPROFILE",
        "columns": columns,
        "quoteColumns": "",
        "pageNumber": str(page),
        "pageSize": str(page_size),
        "sortTypes": "",
        "sortColumns": "",
        "source": "F10",
        "client": "PC",
        "v": str(int(time.time() * 1000)),
    }
    response = requests.get(url, params=params, timeout=12)
    response.raise_for_status()
    result = response.json().get("result") or {}
    rows = [
        dict(
            code=row.get("SECURITY_CODE"),
            name=row.get("ORG_NAME"),
            industry=row.get("BELONG_INDUSTRY"),
            region=row.get("REG_PLACE"),
        )
        for row in result.get("data") or []
        if isinstance(row, dict)
    ]
    return rows, int(result.get("pages") or 0)


def boards():
    import akshare as ak

    board_df = ak.stock_board_industry_name_em()
    if board_df is None or board_df.empty:
        return []
    boards = []
    for _, row in board_df.iterrows():
        name = value(row, 1, "板块名称", "行业名称", "名称", "name")
        code = value(row, 0, "板块代码", "代码", "code")
        if name:
            boards.append({"name": str(name), "code": str(code or "")})
    return boards


def members(board):
    import akshare as ak

    cons_df = ak.stock_board_industry_cons_em(symbol=board["name"])
    if cons_df is None or cons_df.empty:
        return []
    return [
        (value(stock_row, 1, "代码", "股票代码", "code"), value(stock_row, 2, "名称", "股票名称", "name"))
        for _, stock_row in cons_df.iterrows()
    ]
