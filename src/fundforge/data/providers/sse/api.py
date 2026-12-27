"""Local calendar extension until exchange_calendars ships the 2027 SSE schedule."""

from functools import lru_cache


@lru_cache(maxsize=1)
def calendar():
    from exchange_calendars.exchange_calendar_xshg import XSHGExchangeCalendar

    if XSHGExchangeCalendar.bound_max().year >= 2027:
        return XSHGExchangeCalendar()

    class ShanghaiCalendar(XSHGExchangeCalendar):
        @classmethod
        def precomputed_holidays(cls):
            # https://www.sse.com.cn/disclosure/dealinstruc/closed/c/c_20261224_10842072.shtml
            import pandas as pd

            days = (
                "01-01 02-05 02-08 02-09 02-10 02-11 02-12 04-05 05-03 05-04 05-05 "
                "06-09 09-15 10-01 10-04 10-05 10-06 10-07"
            )
            return super().precomputed_holidays().union(pd.to_datetime(["2027-" + d for d in days.split()]))

    return ShanghaiCalendar(end="2027-12-31")
