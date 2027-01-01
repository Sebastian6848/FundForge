"""Bounded historical research series. Dates are observation periods, not publication dates."""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fundforge.core.errors import ServiceError
from fundforge.data.cleaning.series import invalid, is_mainland, symbol
from fundforge.data.providers.csindex.api import INDICES, closes
from fundforge.data.providers.eastmoney.api import indicators
from fundforge.data.providers.ecb.api import exchange_history
from fundforge.data.providers.mofcom.api import financing
from fundforge.data.providers.sse.api import calendar

UNITS = {
    "calendar": "",
    "pmi": "点",
    "fx": "元",
    "credit": "亿元",
    "value": "倍",
    "holders": "户",
    "margin": "亿元",
    "dupont": "",
    "cash": "亿元",
    "block": "元",
    "bill": "元",
    "unlock": "万股",
    "changes": "万股",
}


def _sessions(today):
    cal = calendar()
    first = today - timedelta(days=1095)
    return [d.date().isoformat() for d in cal.sessions_in_range(first, min(today, cal.last_session.date()))]


def _load(group, code, today):
    if group == "fx":
        return "欧洲央行", exchange_history()
    if group == "credit":
        return "商务部商务数据中心", {"社会融资规模增量": financing()}
    if group in INDICES or group == "calendar":
        dates = _sessions(today)
        if group == "calendar":
            return "上交所 · exchange-calendars", {"沪市交易日": dict.fromkeys(dates, 1)}
        name, values = closes(group, dates[0], dates[-1])
        return "中证指数", {name: {d: values[d] for d in dates if d in values}}
    return "东方财富", indicators.observations(group, code)


def research_series(group, code=""):
    equity = group in indicators.EQUITY or group in indicators.EVENTS
    if equity:
        ticker = symbol(code)
        if not is_mainland(ticker):
            raise invalid("仅支持沪深北 A 股")
        code = ticker[2:]
    elif code or group not in {*INDICES, *indicators.MACRO, "fx", "credit", "calendar"}:
        raise invalid("不支持的指标")
    unit = "点" if group in INDICES else UNITS.get(group, "%")
    result = {"success": True, "group": group, "code": code, "unit": unit, "source": "东方财富"}
    try:
        if group in indicators.EVENTS:
            return dict(result, events=indicators.events(group, code))
        source, data = _load(group, code, datetime.now(ZoneInfo("Asia/Shanghai")).date())
        items = []
        for label, series in data.items():
            points = [[d, v] for d, v in sorted(series.items()) if v is not None]
            if not points:
                continue
            item = {"name": label, "points": points}
            if group == "value":
                positive = [v for _, v in points if v > 0]
                current = points[-1][1]
                if current > 0 and len(positive) >= 2:
                    item.update(
                        percentile=100 * sum(v <= current for v in positive) / len(positive),
                        sample=len(positive),
                    )
            items.append(item)
        return dict(result, source=source, items=items)
    except Exception as exc:
        logging.getLogger(__name__).warning("Series %s unavailable: %s", group, exc)
        error = {"success": False, "error": "暂时无法获取该指标，请稍后重试"}
        raise ServiceError(error, 502) from exc
