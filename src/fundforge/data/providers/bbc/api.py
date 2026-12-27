from fundforge.infrastructure.http.rss import headlines


def business_news():
    return headlines("https://feeds.bbci.co.uk/news/business/rss.xml", "BBC")


def chinese():
    return headlines("https://feeds.bbci.co.uk/zhongwen/simp/rss.xml", "BBC 中文")
