import re
from decimal import Decimal

from fundforge.data.cleaning.equity import (
    dividend,
)


def hk_dividends(code):
    import akshare as ak

    frame = ak.stock_hk_fhpx_detail_ths(symbol=code[:-3])
    rows = []
    currencies = {"港币": "HKD", "港元": "HKD", "人民币": "CNY", "美元": "USD", "港仙": "HKD", "美分": "USD"}
    for r in frame.to_dict("records"):
        plan = str(r.get("方案")).replace(" ", "")
        match = re.fullmatch(r"每股(?:派)?(港币|人民币|美元)?([0-9.]+)(港元|美元|港仙|美分|元|人民币)", plan)
        if not match:
            continue
        currency = currencies.get(match[1] or match[3])
        if not currency:
            continue
        amount = Decimal(match[2]) / (100 if match[3] in ("港仙", "美分") else 1)
        rows.append(
            dividend(
                r.get("除净日"),
                amount,
                currency,
                r.get("派息日"),
                declared=r.get("公告日期"),
            )
        )
    return rows
