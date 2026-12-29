"""Five Shanghai sessions. Missing feeds are distinct from confirmed empty pools."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fundforge.data.providers.eastmoney.api import pulse
from fundforge.data.providers.sse.api import calendar


def market_pulse() -> dict:
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    end = now.date() - timedelta(days=int((now.hour, now.minute) < (9, 25)))
    days = [d.date().isoformat() for d in calendar().sessions_in_range(end - timedelta(days=16), end)[-5:]]
    with ThreadPoolExecutor(max_workers=5) as executor:
        pending = {
            (day, kind): executor.submit(pulse.pool, day, kind)
            for day in days
            for kind in ("up", "broken", "down")
        }
        streams = {name: executor.submit(pulse.events, name) for name in pulse.EVENTS.values()}
    missing = [name for name, job in streams.items() if job.exception()]
    events = [row for job in streams.values() if not job.exception() for row in job.result()]
    events.sort(key=lambda row: row["time"] or "", reverse=True)
    pools, sectors, items = {}, {}, []
    for day in days:
        counts = {}
        for kind in ("up", "broken", "down"):
            job = pending[day, kind]
            rows = None if job.exception() else job.result()
            counts[kind] = None if rows is None else len(rows)
            if day == days[-1]:
                pools[kind] = rows
            if kind == "up":
                sectors[day] = None if rows is None else Counter(r["industry"] for r in rows)
        up, broken = counts["up"], counts["broken"]
        rate = up / (up + broken) if up is not None and broken is not None and up + broken else None
        items.append(dict(day=day, **counts, seal_rate=rate))
    names = {name for counts in sectors.values() if counts for name in counts}
    rotation = [
        {"name": name, "counts": [c[name] if c is not None else None for c in sectors.values()]}
        for name in sorted(names)
    ]
    rotation.sort(key=lambda r: list(reversed([n or 0 for n in r["counts"]])), reverse=True)
    return {
        "items": items,
        "pools": pools,
        "rotation": rotation,
        "source": "东方财富",
        "events": None if len(missing) == len(streams) else events,
        "missing_events": missing,
        "captured_at": now.isoformat(),
    }
