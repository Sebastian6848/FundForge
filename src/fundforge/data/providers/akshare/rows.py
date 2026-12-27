def value(row, fallback_index, *names):
    for name in names:
        try:
            value = row.get(name)
            if value is not None:
                return value
        except Exception:
            pass
    try:
        return row.iloc[fallback_index]
    except Exception:
        return None
