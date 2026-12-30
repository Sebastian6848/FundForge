from concurrent.futures import ThreadPoolExecutor

from fundforge.data.cleaning.equity import hk_currency
from fundforge.data.cleaning.series import number
from fundforge.data.providers.tencent import client as tencent


def _scaled(raw, scale):
    value = number(raw)
    return value * scale if value is not None else None


def _volume_in_shares(code, raw):
    # Tencent reports STAR quotes and candles in shares, other A shares in lots.
    return _scaled(raw, 1 if code.startswith(("sh688", "sh689")) else 100)


def tencent_quote(code):
    row = tencent.get_realtime_quote(code)
    if row:
        return dict(
            row,
            volume=_volume_in_shares(code, row.get("volume")),
            amount=_scaled(row.get("amount"), 10000),
            marketCap=_scaled(row.get("marketCap"), 1e8),
        )


def mainland_rank_quotes(codes):
    """Use the same total market value (in 100 million yuan) as individual quotes."""
    batches = [codes[i:i + 500] for i in range(0, len(codes), 500)]
    quotes = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch, rows in zip(batches, pool.map(tencent.get_realtime_quotes, batches), strict=True):
            if not rows:
                raise ValueError("Missing Tencent quote batch")
            requested = set(batch)
            for row in rows:
                code = row["code"]
                cap = _scaled(row.get("marketCap"), 1e8)
                price = number(row.get("price"))
                pct = number(row.get("changePercent"))
                if code in requested and (cap or 0) > 0 and (price or 0) > 0 and pct is not None and pct > -100:
                    quotes[code] = {"price": price, "cap": cap, "pct": pct}
    return quotes


def hk_quote(code):
    row = tencent.get_realtime_quote("hk" + code[:-3].zfill(5))
    if row and row["code"] == code[:-3].zfill(5):
        return dict(
            row,
            exchange="hk",
            currency=row.get("currency") or hk_currency(code),
            marketCap=_scaled(row.get("marketCap"), 1e8),
            kind="delayed",
        )


def hk_bars(code, period, adjust, start, end):
    return tencent.get_kline(
        "hk" + code[:-3].zfill(5), period=period, adjust=adjust, start_date=start, end_date=end
    )


def us_quote(code):
    row = tencent.get_realtime_quote("us" + code)
    if row and row["code"].split(".")[0] == code:
        return dict(
            row, exchange="us", currency="USD", marketCap=_scaled(row.get("marketCap"), 1e8), kind="delayed"
        )


def us_bars(code, period, adjust, start, end):
    row = us_quote(code)
    if not row:
        return []
    return tencent.get_kline("us" + row["code"], period=period, adjust=adjust, start_date=start, end_date=end)


def mainland_bars(code, period, adjust, start, end):
    rows = tencent.get_kline(code, period=period, adjust=adjust, start_date=start, end_date=end)
    # Beijing's endpoint can return just today's quote for every period.
    if code.startswith("bj") and len(rows) == 1 and not (start and start == end and period == "daily"):
        return
    for row in rows:
        yield dict(row, volume=_volume_in_shares(code, row.get("volume")))


def minute_prices(code):
    """Tencent minute volumes are cumulative, with the same units as quotes."""
    hk = code.endswith(".HK")
    key = "hk" + code[:-3].zfill(5) if hk else code
    payload = tencent.get_json(
        "https://web.ifzq.gtimg.cn/appstock/app/minute/query",
        params={"code": key}, referer=tencent.TENCENT_REFERER, timeout=5, max_retries=0,
    )
    session = payload["data"][key]["data"]
    previous = 0
    last_time = ""
    for line in session["data"]:
        fields = line.split()
        if len(fields) < 3:
            previous = None
            continue
        stamp, price, total = fields[:3]
        if len(stamp) != 4 or not stamp.isdigit() or stamp <= last_time:
            continue
        last_time = stamp
        current = number(total) if hk else _volume_in_shares(code, total)
        volume = None
        if current is not None and previous is not None and current >= previous:
            volume = current - previous
        previous = current if current is not None and current >= 0 else None
        yield {"date": session["date"], "time": stamp[:2] + ":" + stamp[2:], "price": price, "volume": volume}
