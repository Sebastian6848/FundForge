from fundforge.infrastructure.http.rss import headlines


def business_news():
    return headlines("https://www.federalreserve.gov/feeds/press_all.xml", "美联储")
