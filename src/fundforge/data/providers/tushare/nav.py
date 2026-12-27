import os

import requests


def tushare_nav(code, start, end):
    params = {"ts_code": code + ".OF"}
    if start:
        params["start_date"] = start.replace("-", "")
    if end:
        params["end_date"] = end.replace("-", "")
    resp = requests.post(
        "https://api.tushare.pro",
        json=dict(
            api_name="fund_nav", token=os.environ["TUSHARE_TOKEN"], params=params, fields="nav_date,unit_nav"
        ),
        timeout=8,
    )
    resp.raise_for_status()
    data = resp.json()["data"]
    if data.get("has_more"):
        return []
    return [dict(date=d, nav=n) for d, n in data["items"]]
