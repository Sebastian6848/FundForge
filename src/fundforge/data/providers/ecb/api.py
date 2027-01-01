from fundforge.infrastructure.http.rss import headlines


def business_news():
    return headlines("https://www.ecb.europa.eu/rss/press.html", "欧洲央行")


def exchange_history():
    """ECB EXR daily spot reference rates. Both observations must refer to the same euro."""
    import csv
    from io import StringIO

    from fundforge.data.cache.http import get
    from fundforge.data.cleaning.series import day, number

    url = "https://data-api.ecb.europa.eu/service/data/EXR/D.CNY+USD.EUR.SP00.A?lastNObservations=500&format=csvdata"
    rates = {"CNY": {}, "USD": {}}
    for row in csv.DictReader(StringIO(get(url, ttl=3600))):
        currency = row["CURRENCY"]
        if currency not in rates or row["KEY"] != f"EXR.D.{currency}.EUR.SP00.A":
            continue
        value = number(row["OBS_VALUE"])
        if value and value > 0:
            rates[currency][day(row["TIME_PERIOD"])] = value
    eur, usd = rates["CNY"], rates["USD"]
    return {"欧元兑人民币": eur, "美元兑人民币": {d: eur[d] / usd[d] for d in eur.keys() & usd.keys()}}
