def _nav_history_payload_items(payload):
    data = payload.get('data', {}) if isinstance(payload, dict) else {}
    items = data.get('items', []) if isinstance(data, dict) else []
    return items if isinstance(items, list) else []
