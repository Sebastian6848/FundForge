"""Sort normalized sector quotes, placing unknown changes after all real values."""

from .series import number


def normalize_boards(frame, limit, columns, *, scales=None):
    if frame is None or frame.empty:
        return []
    scales = scales or {}
    rows = []
    for record in frame.to_dict("records"):
        row = {}
        for field, column in columns.items():
            value = record.get(column)
            if field in {"name", "code", "leadingStock"}:
                row[field] = value.strip() if isinstance(value, str) else ""
            else:
                value = number(value)
                row[field] = value * scales.get(field, 1) if value is not None else None
        if row.get("name"):
            rows.append(row)
    rows.sort(key=lambda r: (r["changePercent"] is not None, r["changePercent"]), reverse=True)
    return rows[:limit]
