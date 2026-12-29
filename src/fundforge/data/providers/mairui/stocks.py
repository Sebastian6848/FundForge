import logging

import requests

logger = logging.getLogger(__name__)


def fetch():
    stocks = {}
    url = "https://api.mairuiapi.com/hslt/list/LICENCE-66D8-9F96-0C7F0FBCD073"
    try:
        response = requests.get(url, timeout=30)
        if response.status_code == 200:
            data = response.json()
            for item in data:
                # dm format: "000001.SZ"
                full_code = str(item.get("dm", ""))
                name = item.get("mc", "")
                jys = item.get("jys", "")

                market = "A股"
                if jys == "BJ" or full_code.endswith(".BJ") or full_code.startswith("920"):
                    market = "北交所"
                elif jys == "SZ":
                    market = "深交所"
                elif jys == "SH" or full_code.endswith(".SH"):
                    market = "上交所"
                # Fallback based on code prefix if JYS not clear
                elif full_code.startswith("6") or full_code.startswith("9"):
                    market = "上交所"
                elif full_code.startswith("0") or full_code.startswith("3"):
                    market = "深交所"
                elif full_code.startswith("4") or full_code.startswith("8"):
                    market = "北交所"

                if full_code and name:
                    code = full_code.split(".")[0]
                    stocks[code] = {"name": name, "market": market}
    except Exception as e:
        logger.warning(f"Error fetching A-Share stocks: {e}")

    return stocks
