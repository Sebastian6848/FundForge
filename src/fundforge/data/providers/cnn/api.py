from datetime import datetime

from curl_cffi import requests

from fundforge.data.cleaning.series import number


def sentiment():
    response = requests.get(
        "https://production.dataviz.cnn.io/index/fearandgreed/graphdata", impersonate="chrome", timeout=6
    )
    response.raise_for_status()
    item = response.json()["fear_and_greed"]
    score, previous = number(item["score"]), number(item.get("previous_close"))
    if score is None or not 0 <= score <= 100:
        raise ValueError("Invalid CNN sentiment")
    return {
        "source": "CNN",
        "price": score,
        "rating": item["rating"],
        "as_of": datetime.fromisoformat(item["timestamp"]).isoformat(),
        "change": score - previous if previous is not None else None,
        "pct": None,
        "points": [],
    }
