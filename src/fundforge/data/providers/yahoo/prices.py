import logging
from datetime import date, timedelta

from fundforge.data.cleaning.series import is_mainland, number


def yahoo_symbol(code):
    if is_mainland(code):
        return code[2:] + "." + {"sh": "SS", "sz": "SZ", "bj": "BJ"}[code[:2]]
    return code


def yahoo_quote(code):
    import yfinance as yf

    from fundforge.data.providers.yahoo import equity as yahoo

    try:
        snapshot = yahoo.quote(code)
        if (number(snapshot.get("price")) or 0) > 0:
            return snapshot
    except Exception as exc:  # noqa: BLE001 - provider-specific errors vary by yfinance release
        logging.getLogger(__name__).debug(
            "Yahoo quote unavailable (%s), trying daily bars", type(exc).__name__
        )

    ticker = yf.Ticker(yahoo_symbol(code))
    frame = ticker.history(period="5d", auto_adjust=False, timeout=8)
    row = frame.iloc[-1]
    meta = ticker.history_metadata
    return {
        "code": code[2:] if is_mainland(code) else code,
        "name": meta.get("shortName"),
        "exchange": meta.get("exchangeName"),
        "currency": meta.get("currency"),
        "price": row.Close,
        "prevClose": frame.iloc[-2].Close if len(frame) > 1 else None,
        "high": row.High,
        "low": row.Low,
        "open": row.Open,
        "volume": row.Volume,
        "as_of": str(frame.index[-1].date()),
        "kind": "daily_bar",
    }


def yahoo_bars(code, period, adjust, start, end):
    import yfinance as yf

    kwargs = {
        "interval": {"daily": "1d", "weekly": "1wk", "monthly": "1mo"}[period],
        "auto_adjust": adjust == "qfq",
        "timeout": 8,
    }
    if start or end:
        kwargs.update(
            start=start or "1970-01-01",
            end=(date.fromisoformat(end) + timedelta(days=1)).isoformat() if end else None,
        )
    else:
        kwargs["period"] = "5y"
    frame = yf.Ticker(yahoo_symbol(code)).history(**kwargs)
    return [
        {
            "date": r.Index.date(),
            "open": r.Open,
            "high": r.High,
            "low": r.Low,
            "close": r.Close,
            "volume": r.Volume,
        }
        for r in frame.itertuples()
    ]


def minute_prices(code):
    import yfinance as yf

    frame = yf.Ticker(yahoo_symbol(code)).history(
        period="1d", interval="1m", auto_adjust=False, prepost=False, timeout=6
    )
    for row in frame.itertuples():
        yield {
            "date": row.Index.date(), "time": row.Index.strftime("%H:%M"),
            "price": row.Close, "volume": row.Volume,
        }
