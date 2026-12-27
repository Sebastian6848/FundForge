from .client import get_data_service_client
from .mapper import map_fund_detail


def search_funds(keyword):
    ds_payload = get_data_service_client().search_funds(keyword)
    ds_data = ds_payload.get("data", {}) if isinstance(ds_payload, dict) else {}
    ds_items = ds_data.get("items", []) if isinstance(ds_data, dict) else []

    if ds_items:
        # Map DataService DTO back to Frontend-expected format
        funds = []
        for item in ds_items:
            if not isinstance(item, dict) or not item.get("code") or not item.get("name"):
                continue
            funds.append(
                {
                    "CODE": item.get("code", ""),
                    "NAME": item.get("name", ""),
                    "SHORTNAME": item.get("shortName", ""),
                    "TYPE": item.get("type", ""),
                    "PINYIN": item.get("pinyin", ""),
                }
            )
        if funds:
            return funds[:20]
    return []


def fund_detail(fund_code: str) -> dict:
    """Fetch fund detail from DataService and map to the common schema."""
    client = get_data_service_client()
    ds_payload = client.get_fund_detail(fund_code)
    result = map_fund_detail(ds_payload)
    result["_data_source"] = {
        "mode": "data_service",
        "used": "data_service",
        "fallback": False,
    }
    return result


def screening_snapshot(type_code):
    result = get_data_service_client().get_fund_screening_snapshot([type_code], page_size=500, sort="1nzf")[
        "data"
    ]
    return result
