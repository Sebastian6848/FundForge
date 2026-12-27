def stock_references(unique_codes):
    ds_lookup = {}
    from fundforge.data.providers.data_bridge.client import get_data_service_client

    result = get_data_service_client().get_stock_references(unique_codes)
    items = result.get("data", {}).get("items", []) if isinstance(result, dict) else []
    for item in items or []:
        if isinstance(item, dict) and item.get("success"):
            data = item.get("data", {})
            if data and isinstance(data, dict):
                ds_lookup[item["code"]] = data
    return ds_lookup


def references(codes, timeout):
    from .client import DataServiceClient

    payload = DataServiceClient(timeout=timeout).get_stock_references(codes)
    return [
        item["data"]
        for item in payload["data"]["items"]
        if item.get("success") and isinstance(item.get("data"), dict)
    ]
