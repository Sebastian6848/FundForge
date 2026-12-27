from fundforge.data.cleaning.nav import with_cumulative
from fundforge.data.providers.ths import funds as ths


def ths_nav(code):
    if ths.profile(code)["basic_info"]["is_hb"]:
        return []
    units = ths.nav_rows(code)
    if not units:
        return []
    try:
        accumulated = ths.accumulated(code)
    except (OSError, ValueError, TypeError, KeyError):
        return units
    return with_cumulative(units, accumulated)
