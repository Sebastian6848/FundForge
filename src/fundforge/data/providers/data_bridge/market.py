from datetime import datetime

from .client import get_data_service_client


def news(count, page):
    ds_payload = get_data_service_client().get_flash_news(count=count, page=page)
    ds_data = ds_payload.get("data", {}) if isinstance(ds_payload, dict) else {}
    ds_items = ds_data.get("items", []) if isinstance(ds_data, dict) else []

    if ds_items:
        news_list = []
        for item in ds_items:
            if not isinstance(item, dict):
                continue
            news_list.append(
                {
                    "title": item.get("title", ""),
                    "evaluate": item.get("summary", ""),
                    "publish_time": item.get("publishedAt", ""),
                    "related_stocks": [],
                    "source": item.get("source", ""),
                }
            )
        meta = ds_payload.get("meta", {}) if isinstance(ds_payload.get("meta"), dict) else {}
        sources = sorted({item.get("source", "") for item in news_list if item.get("source")})
        print(
            f"market news: DataService success, {len(news_list)} items (page={page}, total={ds_data.get('total', len(news_list))}, sources={sources})"
        )
        return {
            "success": True,
            "data": news_list,
            "update_time": meta.get("updatedAt", ""),
            "total": ds_data.get("total", len(news_list)),
            "hasMore": ds_data.get("hasMore", False),
            "sources": sources,
            "source": meta.get("provider") or "data_service",
        }


def indices():
    ds_payload = get_data_service_client().get_market_indices()
    ds_data = ds_payload.get("data", {}) if isinstance(ds_payload, dict) else {}
    ds_items = ds_data.get("items", []) if isinstance(ds_data, dict) else []

    if ds_items:
        indices = []
        for item in ds_items:
            if not isinstance(item, dict):
                continue
            change_num = _safe_float(item.get("changePercent"))
            price_num = _safe_float(item.get("price"))
            indices.append(
                {
                    "code": item.get("code", ""),
                    "prev_close": item.get("prevClose"),
                    "name": item.get("name", ""),
                    "price": f"{price_num:.2f}" if price_num is not None else "-",
                    "change_pct": f"{'+' if (change_num or 0) >= 0 else ''}{change_num:.2f}%"
                    if change_num is not None
                    else "0.00%",
                    "market": item.get("market", ""),
                    "raw_change": change_num or 0.0,
                }
            )
        print(f"market index: DataService success, {len(indices)} indices")
        return {
            "success": True,
            "data": indices,
            "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }


def _safe_float(value) -> float:
    """Convert value to float, returning 0.0 on failure."""
    if value is None or value == "" or value == "-":
        return 0.0
    try:
        return float(value)
    except (ValueError, TypeError):
        return 0.0


def constituents(code):
    payload = get_data_service_client().get_market_sector_constituents(code)
    items = (payload.get("data") or {}).get("items")

    return items


def sectors():
    payload = get_data_service_client().get_market_sectors()
    data = payload.get("data", {}) if isinstance(payload, dict) else {}
    rows = data.get("items", []) if isinstance(data, dict) else []
    if not rows:
        raise ValueError("empty sector data")

    return rows
