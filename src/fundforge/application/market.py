from datetime import datetime

from fundforge.data.providers.data_bridge.client import DataServiceError, get_data_service_client
from fundforge.market.indices import indices as index_client
from fundforge.market.news import news
from fundforge.market.service import get_market_data_service


def get_flash_news(count=30, page=1):
    """
    获取7x24快讯 – DataService first, Python fallback
    GET /api/market/news?count=30&page=1
    """

    try:
        ds_payload = get_data_service_client().get_flash_news(count=count, page=page)
        ds_data = ds_payload.get('data', {}) if isinstance(ds_payload, dict) else {}
        ds_items = ds_data.get('items', []) if isinstance(ds_data, dict) else []

        if ds_items:
            news_list = []
            for item in ds_items:
                if not isinstance(item, dict):
                    continue
                news_list.append(
                    {
                        'title': item.get('title', ''),
                        'evaluate': item.get('summary', ''),
                        'publish_time': item.get('publishedAt', ''),
                        'related_stocks': [],
                        'source': item.get('source', ''),
                    }
                )
            meta = ds_payload.get('meta', {}) if isinstance(ds_payload.get('meta'), dict) else {}
            sources = sorted({item.get('source', '') for item in news_list if item.get('source')})
            print(
                f"market news: DataService success, {len(news_list)} items (page={page}, total={ds_data.get('total', len(news_list))}, sources={sources})"
            )
            return {
                'success': True,
                'data': news_list,
                'update_time': meta.get('updatedAt', ''),
                'total': ds_data.get('total', len(news_list)),
                'hasMore': ds_data.get('hasMore', False),
                'sources': sources,
                'source': meta.get('provider') or 'data_service',
            }
    except DataServiceError as e:
        print(f"market news: DataService unavailable, using Python provider: {e}")

    return news.get_flash_news(count=count)


def get_sector_constituents(code):
    """
    获取板块成分股 – DataService first, Python fallback
    GET /api/market/sector/<code>/constituents
    """
    try:
        ds_payload = get_data_service_client().get_market_sector_constituents(code)
        ds_data = ds_payload.get('data', {}) if isinstance(ds_payload, dict) else {}
        ds_items = ds_data.get('items', []) if isinstance(ds_data, dict) else []

        if ds_items:
            constituents = []
            for item in ds_items:
                if not isinstance(item, dict):
                    continue
                constituents.append(
                    {
                        'code': item.get('code', ''),
                        'name': item.get('name', ''),
                        'price': _safe_float(item.get('price')),
                        'change_pct': _fmt_pct(item.get('changePercent')),
                        'market_value': _safe_float(item.get('marketValue')),
                        'pe': _safe_float(item.get('pe')),
                    }
                )
            print(f"sector constituents: DataService success, {len(constituents)} items for {code}")
            return {
                'success': True,
                'data': constituents,
            }
    except DataServiceError as e:
        print(f"sector constituents: DataService unavailable, using Python provider: {e}")

    return get_market_data_service().get_industry_constituents(code)


def get_market_index():
    """
    获取市场指数汇总 – DataService first, Python fallback
    GET /api/market/index
    """
    try:
        ds_payload = get_data_service_client().get_market_indices()
        ds_data = ds_payload.get('data', {}) if isinstance(ds_payload, dict) else {}
        ds_items = ds_data.get('items', []) if isinstance(ds_data, dict) else []

        if ds_items:
            indices = []
            for item in ds_items:
                if not isinstance(item, dict):
                    continue
                change_num = _safe_float(item.get('changePercent'))
                price_num = _safe_float(item.get('price'))
                indices.append(
                    {
                        'name': item.get('name', ''),
                        'price': f"{price_num:.2f}" if price_num is not None else '-',
                        'change_pct': f"{'+' if (change_num or 0) >= 0 else ''}{change_num:.2f}%"
                        if change_num is not None
                        else '0.00%',
                        'market': item.get('market', ''),
                        'raw_change': change_num or 0.0,
                    }
                )
            print(f"market index: DataService success, {len(indices)} indices")
            return {
                'success': True,
                'data': indices,
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            }
    except DataServiceError as e:
        print(f"market index: DataService unavailable, using Python provider: {e}")

    return index_client.get_market_index()


def _safe_float(value) -> float:
    """Convert value to float, returning 0.0 on failure."""
    if value is None or value == '' or value == '-':
        return 0.0
    try:
        return float(value)
    except (ValueError, TypeError):
        return 0.0


def _fmt_pct(value) -> str:
    """Format a number as a signed percentage string."""
    num = _safe_float(value)
    return f"{'+' if num >= 0 else ''}{num:.2f}%"
