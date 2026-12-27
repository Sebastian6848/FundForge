import requests


def search(term):
    response = requests.get(
        "https://searchapi.eastmoney.com/api/suggest/get",
        params={"input": term, "type": 14, "count": 20},
        timeout=(2, 3),
    )
    response.raise_for_status()
    for row in response.json()["QuotationCodeTable"]["Data"] or []:
        venue = {"AStock": "CN", "HK": "HK", "UsStock": "US"}.get(row.get("Classify"))
        # Eastmoney groups Beijing listings with NEEQ and assigns STAR a numeric class.
        category = str(row.get("Classify"))
        code = str(row.get("Code") or "")
        if category == "23" and code.startswith(("688", "689")):
            venue = "CN"
        elif category == "NEEQ" and (str(row.get("JYS")) == "81" or row.get("SecurityTypeName") == "京A"):
            if code.startswith(("920", "4", "8")):
                venue = "CN"
        if venue:
            yield row["Code"], row["Name"], venue, row.get("JYS")
