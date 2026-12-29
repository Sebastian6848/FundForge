import logging

import requests

logger = logging.getLogger(__name__)


def fetch():
    stocks = {}
    url = "https://api.biyingapi.com/hk/list/all/biyinglicence"
    try:
        response = requests.get(url, timeout=30)
        if response.status_code == 200:
            data = response.json()
            for item in data:
                # dm format: "00001.HK"
                full_code = str(item.get("dm", ""))
                name = item.get("mc", "")
                if full_code and name:
                    code = full_code.split(".")[0]
                    stocks[code] = {"name": name, "market": "港交所"}
    except Exception as e:
        logger.warning(f"Error fetching HK stocks: {e}")

    return stocks
