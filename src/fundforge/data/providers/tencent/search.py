import json

import requests


def search(term):
    response = requests.get("https://smartbox.gtimg.cn/s3/", params={"q": term, "t": "all"}, timeout=(2, 3))
    response.raise_for_status()
    for entry in json.loads(response.text.split("=", 1)[1].strip().rstrip(";")).split("^"):
        fields = entry.split("~")
        if len(fields) < 5 or fields[4] not in ("GP", "GP-A", "GP-A-KCB"):
            continue
        exchange, code, name = fields[:3]
        venue = {"sh": "CN", "sz": "CN", "bj": "CN", "hk": "HK", "us": "US"}.get(exchange)
        if venue:
            yield code.split(".")[0], name, venue, None
