"""Provider selection and canonical, JSON-safe time series."""

import logging
import math
import re
from datetime import date, datetime

from fundforge.core.errors import ServiceError
from fundforge.core.nav import nav_point
from fundforge.data.cleaning.symbols import get_exchange, listed_board


def invalid(message):
    return ServiceError({"success": False, "error": message}, 400)


def is_mainland(code: str) -> bool:
    return bool(re.fullmatch(r"(sh|sz|bj)[0-9]{6}", code))


def symbol(value):
    code = str(value or "").strip().upper()
    match = re.fullmatch(r"(SH|SZ|BJ)?([0-9]{6})(?:\.(SH|SS|SZ|BJ))?", code)
    if match:
        prefix, digits, suffix = match.groups()
        exchange = get_exchange(digits)
        requested = prefix or ("SH" if suffix == "SS" else suffix)
        if not exchange or (prefix and suffix) or (requested and requested.lower() != exchange):
            raise invalid("Invalid mainland stock symbol")
        return exchange + digits
    hk = re.fullmatch(r"(?:HK)?([0-9]{4,5})(?:\.HK)?", code)
    if hk:
        return str(int(hk[1])).zfill(4) + ".HK"
    if (
        not re.fullmatch(r"\^?[A-Z0-9][A-Z0-9-]{0,15}(?:\.[A-Z0-9]{1,6})?", code)
        or code.isdigit()
        or code.endswith((".SS", ".SZ", ".SH", ".BJ", ".HK"))
    ):
        raise invalid("Invalid ticker")
    return code


def day(value):
    raw = str(value).replace("/", "-").split(" ")[0].split("T")[0]
    if not re.fullmatch(r"[0-9]{4}-?[0-9]{2}-?[0-9]{2}", raw):
        raise ValueError
    return date.fromisoformat(raw).isoformat()


def bounds(start, end):
    try:
        start, end = day(start) if start else "", day(end) if end else ""
    except ValueError:
        raise invalid("Invalid date") from None
    if end and start > end:
        raise invalid("Invalid date range")
    return start, end


def number(value):
    try:
        result = float(value)
        if math.isfinite(result):
            return result
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def series(rows, start="", end="", *, nav=False):
    points = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        if nav:
            observation = nav_point(row)
            if observation is None:
                continue
            key = observation.date
            point = {
                "net_worth": observation.nav,
                "equity_return": number(row.get("equity_return", row.get("dailyReturn"))),
                "dividend": row.get("dividend"),
            }
            for field in ("cash_dividend", "reinvested_nav"):
                value = number(row.get(field))
                if value is not None and value > 0:
                    point[field] = value
            cumulative = number(row.get("cumulative_nav", row.get("accNav")))
            if cumulative is not None and cumulative > 0:
                point["cumulative_nav"] = cumulative
        else:
            try:
                key = day(row.get("date"))
            except ValueError:
                continue
            point = {
                k: number(row.get(k))
                for k in (
                    "open",
                    "close",
                    "high",
                    "low",
                    "volume",
                    "amount",
                    "amplitude",
                    "changePercent",
                    "change",
                    "turnoverRate",
                )
            }
            o, c, h, l = (point[k] for k in ("open", "close", "high", "low"))
            if None in (o, c, h, l) or not 0 < l <= min(o, c) <= max(o, c) <= h or (point["volume"] or 0) < 0:
                continue
        if key < start or (end and key > end):
            continue
        points[key] = dict(date=key, **point)
    return [points[k] for k in sorted(points)]


def quote_time(value):
    if not value:
        return None
    try:
        raw = str(value).replace("/", "-")
        if len(raw) == 14 and raw.isdigit():
            return datetime.strptime(raw, "%Y%m%d%H%M%S").isoformat()
        return day(raw) if len(raw) <= 10 else datetime.fromisoformat(raw).isoformat()
    except ValueError:
        return None


def quote(row, code):
    if not row or (number(row.get("price")) or 0) <= 0:
        return None
    if is_mainland(code) and row.get("code") != code[2:]:
        return None
    if not is_mainland(code) and row.get("code") != code:
        raw = str(row.get("code", ""))
        if code.endswith(".HK"):
            if raw != code[:-3].zfill(5):
                return None
        elif not re.fullmatch(r"[A-Z]{1,6}", code) or raw.split(".")[0] != code:
            return None
    result = {
        k: number(row.get(k))
        for k in (
            "price",
            "prevClose",
            "open",
            "high",
            "low",
            "volume",
            "amount",
            "change",
            "changePercent",
            "turnoverRate",
            "amplitude",
            "pe",
            "marketCap",
        )
    }
    prev = result["prevClose"]
    if prev and result["change"] is None:
        result["change"] = round(result["price"] - prev, 8)
        result["changePercent"] = round(result["change"] / prev * 100, 4)
    return dict(
        result,
        code=code[2:] if is_mainland(code) else code,
        **({"board": board} if (board := listed_board(code)) else {}),
        name=row.get("name") or code,
        exchange=code[:2] if is_mainland(code) else row.get("exchange"),
        as_of=quote_time(row.get("as_of")),
        kind=row.get("kind", "quote"),
        currency=row.get("currency") or ("CNY" if is_mainland(code) else None),
    )


def select(candidates, normalize, minimum=1):
    """Try independently. Never splice price series across providers or expose upstream exceptions."""
    failed = []
    for name, fetch in candidates:
        try:
            data = normalize(fetch())
            if data and len(data) >= minimum:
                return {
                    "success": True,
                    "data": data,
                    "source": name,
                    "fallback": bool(failed),
                    "failed_sources": failed,
                    "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "total_count": len(data) if isinstance(data, list) else 1,
                }
        except Exception as exc:  # noqa: BLE001 - isolate provider exceptions and redact their payloads
            logging.getLogger(__name__).debug("Provider %s failed (%s)", name, type(exc).__name__)
        failed.append(name)
    return {
        "success": False,
        "fallback": len(failed) > 1,
        "data": [],
        "source": None,
        "failed_sources": failed,
        "total_count": 0,
        "error": "No valid data from available providers",
    }


def minute_series(rows):
    """Keep only the latest exchange-local session and one price per minute."""
    points = {}
    for row in rows:
        price = number(row.get("price"))
        stamp = row.get("time") or ""
        if not price or price <= 0 or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", stamp):
            continue
        try:
            session = day(row["date"])
        except (KeyError, ValueError):
            continue
        volume = number(row.get("volume"))
        points.setdefault(session, {})[stamp] = {
            "date": session, "time": stamp, "price": price,
            "volume": volume if volume is not None and volume >= 0 else None,
        }
    latest = points[max(points)] if points else {}
    return [latest[key] for key in sorted(latest)]
