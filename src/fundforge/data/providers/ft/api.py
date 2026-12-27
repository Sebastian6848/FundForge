from fundforge.infrastructure.http.rss import headlines


def business_news():
    return headlines("https://www.ft.com/markets?format=rss", "金融时报")
