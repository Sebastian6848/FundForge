import json
import re

from fundforge.data.cache.http import get
from fundforge.data.cleaning.funds import percent
from fundforge.data.cleaning.rankings import FIELDS, _nav_date
from fundforge.data.cleaning.series import number

PERIODS = {
    "1m": "1yzf",
    "3m": "3yzf",
    "6m": "6yzf",
    "1y": "1nzf",
    "2y": "2nzf",
    "3y": "3nzf",
    "ytd": "jnzf",
    "since": "lnzf",
}


def eastmoney_page(category, period, page, size, *, fresh=False):
    label = "" if category == "all" else category
    url = (
        "https://fund.eastmoney.com/data/rankhandler.aspx?op=ph&dt=kf"
        f"&ft={label}&rs=&gs=0&sc={PERIODS[period]}&st=desc&sd=&ed=&qdii=&tabSubtype=,,,,,&pi={page}&pn={size}&dx=1"
    )
    text = get(url, ttl=0 if fresh else 300, referer="https://fund.eastmoney.com/data/fundranking.html")
    match = re.search(r"\bdatas\s*:\s*", text)
    total = re.search(r"\ballRecords\s*:\s*(\d+)", text)
    if not match or not total:
        raise ValueError("Incomplete ranking payload")
    items = []
    for row in json.JSONDecoder().raw_decode(text, match.end())[0]:
        r = row.split(",")
        if len(r) < 16:
            raise ValueError("Truncated ranking row")
        items.append(
            dict(
                code=r[0],
                name=r[1],
                type=None,
                navDate=_nav_date(r[3]),
                nav=number(r[4]),
                cumulative_nav=number(r[5]),
                daily_return=percent(r[6]),
                purchase=None,
                redemption=None,
                fee=r[20] if len(r) > 20 else None,
                source="eastmoney",
                **dict(zip(FIELDS, map(percent, r[7:16]))),
            )
        )
    return items, int(total[1])
