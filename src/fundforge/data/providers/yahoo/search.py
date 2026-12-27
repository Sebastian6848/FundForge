def search(term):
    import yfinance as yf

    for row in yf.Search(term, max_results=20, news_count=0, timeout=4).quotes:
        if row.get("quoteType") == "EQUITY":
            yield row["symbol"], row.get("longname") or row.get("shortname"), None, row.get("exchDisp")
