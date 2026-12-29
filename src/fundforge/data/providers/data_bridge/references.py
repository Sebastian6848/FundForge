import re

from .client import DataServiceClient


def stock_references(unique_codes, timeout=None):
    # One unsupported ticker would invalidate the entire bridge request.
    normalized = (str(code).strip() for code in unique_codes)
    codes = list(dict.fromkeys(code for code in normalized if re.fullmatch(r"\d{5,6}", code)))
    client = DataServiceClient(timeout=timeout)
    result = {}
    for start in range(0, len(codes), 100):
        payload = client.get_stock_references(codes[start:start + 100])
        for item in payload.get("data", {}).get("items") or []:
            if isinstance(item, dict) and item.get("success") and isinstance(item.get("data"), dict):
                result[item["code"]] = item["data"]
    return result


def references(codes, timeout):
    return list(stock_references(codes, timeout).values())
