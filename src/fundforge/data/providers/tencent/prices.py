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
