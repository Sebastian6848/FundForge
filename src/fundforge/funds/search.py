from fundforge.core.errors import ServiceError
from fundforge.data.providers.data_bridge.client import DataServiceError, get_data_service_client
from fundforge.infrastructure.cache.fund_list import get_fund_list_cache


def search(keyword: str) -> list:
    if not keyword:
        raise ServiceError({"error": "Keyword is required"}, 400)

    # 1) Try DataService first
    try:
        ds_payload = get_data_service_client().search_funds(keyword)
        ds_data = ds_payload.get('data', {}) if isinstance(ds_payload, dict) else {}
        ds_items = ds_data.get('items', []) if isinstance(ds_data, dict) else []

        if ds_items:
            # Map DataService DTO back to Frontend-expected format
            funds = []
            for item in ds_items:
                if not isinstance(item, dict):
                    continue
                funds.append(
                    {
                        'CODE': item.get('code', ''),
                        'NAME': item.get('name', ''),
                        'TYPE': item.get('type', ''),
                        'PINYIN': item.get('pinyin', ''),
                    }
                )
            print(f"fund search: DataService success, {len(funds)} results for '{keyword}'")
            return funds
    except DataServiceError as e:
        print(f"fund search: DataService unavailable, fallback to local cache: {e}")

    # 2) Fallback to local cache
    funds = get_fund_list_cache().search(keyword, limit=20)
    return funds
