from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from fundforge.data.providers.sse.api import calendar as shanghai_calendar

MARKETS = [
    ("上海", "XSHG", "Asia/Shanghai"),
    ("香港", "XHKG", "Asia/Hong_Kong"),
    ("东京", "XTKS", "Asia/Tokyo"),
    ("伦敦", "XLON", "Europe/London"),
    ("纽约", "XNYS", "America/New_York"),
]


def sessions(now=None):
    import exchange_calendars as calendars

    now = now or datetime.now(UTC)
    rows = []
    for city, exchange, zone in MARKETS:
        local = now.astimezone(ZoneInfo(zone))
        try:
            calendar = shanghai_calendar() if exchange == "XSHG" else calendars.get_calendar(exchange)
        except ValueError:
            calendar = None
        day = local.date().isoformat()
        status = "已休市"
        hours = ""
        if (
            calendar is None
            or not calendar.first_session.date() <= local.date() <= calendar.last_session.date()
        ):
            status = "日历待更新"
        elif calendar.is_session(day):
            session = calendar.schedule.loc[day]
            start, end = session.open, session.close
            hours = f"{start.tz_convert(zone):%H:%M}–{end.tz_convert(zone):%H:%M}"
            if session.break_start <= now < session.break_end:
                status = "午休"
            elif start <= now < end:
                status = "盘中"
            elif now < start and local.hour >= (4 if exchange == "XNYS" else 6):
                status = "盘前"
            elif now >= end and local.hour < (20 if exchange == "XNYS" else end.tz_convert(zone).hour + 2):
                status = "盘后"
        rows.append({"city": city, "zone": zone, "status": status, "hours": hours})
    return {"success": True, "data": rows}
