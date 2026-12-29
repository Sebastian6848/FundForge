import logging

from fundforge.core.errors import ServiceError
from fundforge.data.providers.data_bridge.api import DataServiceError, search_funds
from fundforge.infrastructure.cache.fund_list import get_fund_list_cache

logger = logging.getLogger(__name__)


def search(keyword: str) -> list:
    if not keyword:
        raise ServiceError({"error": "Keyword is required"}, 400)

    # 1) Try DataService first
    try:
        funds = search_funds(keyword)
        if funds:
            return funds
    except DataServiceError as e:
        logger.warning(f"fund search: DataService unavailable, fallback to local cache: {e}")

    # 2) Fallback to local cache
    funds = get_fund_list_cache().search(keyword, limit=20)
    return funds
