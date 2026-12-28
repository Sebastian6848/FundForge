import json

from fundforge.data.cache.http import get
from fundforge.data.cleaning.funds import percent
from fundforge.data.cleaning.rankings import FIELDS, _nav_date
from fundforge.data.cleaning.series import number
from fundforge.data.providers.ths.funds import BASE

TYPES = {
    "all": "all",
    "gp": "gpx",
    "hh": "hhx",
    "zq": "zqx",
    "zs": "zsx",
    "qdii": "qdii",
    "lof": "lof",
    "fof": None,
}
PERIODS = {
    "1m": "F008",
    "3m": "F009",
    "6m": "F010",
    "1y": "F011",
    "2y": "F014N%20FUND33",
    "3y": "F015N%20FUND33",
    "ytd": "F005",
    "since": "F012",
}


def supports_category(category):
    return bool(TYPES.get(category))


def ths_page(category, period, page, size, code="0", *, fresh=False):
    key = PERIODS[period]
    url = f"{BASE}/data/Net/info/{TYPES[category]}_{key}_desc_0_0_{page}_{size}_0_{code}_0_jsonp_g.html"
    text = get(url, ttl=0 if fresh else 300)
    raw = json.JSONDecoder().raw_decode(text.strip().removeprefix("g("))[0]["data"]
    items = []
    for r in (raw.get("data") or {}).values():
        metrics = [
            r.get(k)
            for k in (
                "F003N_FUND33",
                "F008",
                "F009",
                "F010",
                "F011",
                "F014N_FUND33",
                "F015N_FUND33",
                "F005",
                "F012",
            )
        ]
        items.append(
            dict(
                code=r["code"],
                name=r["name"],
                type=r.get("typename"),
                nav=number(r.get("net")),
                navDate=_nav_date(r.get("newdate")),
                cumulative_nav=number(r.get("totalnet")),
                daily_return=percent(r.get("rate")),
                purchase=r.get("sgstat"),
                redemption=r.get("shstat"),
                fee=None,
                source="ths",
                **dict(zip(FIELDS, map(percent, metrics))),
            )
        )
    return items, int(raw["info"].get("count", len(items)))
