from fundforge.infrastructure.http.rss import headlines


def business_news():
    return headlines("https://www.ecb.europa.eu/rss/press.html", "欧洲央行")
