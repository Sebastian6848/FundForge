from fundforge.infrastructure.http.rss import headlines


def business_news():
    return headlines("https://feeds.content.dowjones.io/public/rss/mw_topstories", "MarketWatch")


def wsj():
    return headlines("https://feeds.content.dowjones.io/public/rss/RSSMarketsMain", "华尔街日报")
