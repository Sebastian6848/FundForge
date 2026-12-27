from fundforge.data.cleaning.series import day, number


def with_cumulative(units, accumulated):
    """Associate optional accumulated NAV by date, without modifying or extending unit NAV."""
    by_date = {}
    for row in accumulated or []:
        if not isinstance(row, dict):
            continue
        value = number(row.get("position_percentage"))
        if value is None or value <= 0:
            continue
        try:
            by_date[day(row.get("date"))] = value
        except ValueError:
            continue
    if not by_date:
        return units
    rows = []
    for row in units or []:
        if not isinstance(row, dict):
            continue
        try:
            value = by_date.get(day(row.get("date")))
        except ValueError:
            value = None
        rows.append(dict(row, cumulative_nav=value) if value is not None else row)
    return rows
