import json


def _json_dumps(data):
    return json.dumps(data, ensure_ascii=False) if data is not None else None


def _json_loads(data, default):
    if not data:
        return default
    try:
        return json.loads(data)
    except Exception:
        return default
