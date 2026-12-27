from fundforge.data.providers.data_bridge.client import get_data_service_client


def bridge_nav(code, start, end):
    payload = get_data_service_client().get_fund_nav_history(
        code, start_date=start.replace("-", "") or None, end_date=end.replace("-", "") or None
    )
    data = payload.get("data", payload)
    section = data.get("navHistory", {}).get("data", data)
    if isinstance(section, list):
        return section
    if section.get("code", code) != code or "货币" in (section.get("name") or ""):
        return []
    return section.get("items", [])
