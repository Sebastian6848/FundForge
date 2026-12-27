from fundforge.infrastructure.http.rss import headlines


def business_news():
    return headlines("https://www.cnbc.com/id/100003114/device/rss/rss.html", "CNBC")
