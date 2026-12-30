"""Resolve classifications by exact code before fetching NAV histories."""

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fundforge.analytics.comparison import (
    compare_disclosures,
    compare_series,
    disclosure,
    peer_group,
    period_start,
)
from fundforge.core.errors import ServiceError
from fundforge.core.fund_codes import normalize_fund_code
from fundforge.data.gateway import gateway


def compare_peers(codes, period="1y", *, validate_only=False, disclosures=False):
    if isinstance(codes, str):
        raise TypeError("Pass a sequence of fund codes")
    codes = list(dict.fromkeys(normalize_fund_code(code) for code in codes))
    if not (1 if validate_only else 2) <= len(codes) <= 5 or any(
        not re.fullmatch("[0-9]{6}", c) for c in codes
    ):
        raise ServiceError({"error": "请选择 2 至 5 只不同的基金"}, 400)
    labels = []
    for code in codes:
        match = next((row for row in gateway.search(code) if row.get("CODE") == code), {})
        labels.append(match.get("TYPE"))
    category, group = peer_group(labels)
    result = {"category": category, "group": group}
    if validate_only:
        return result

    if disclosures:
        with ThreadPoolExecutor(max_workers=min(3, len(codes))) as pool:
            return {**result, **compare_disclosures(list(pool.map(_profile, codes)))}

    end = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    start = period_start(end, period) - timedelta(days=31)

    def history(code):
        response = gateway.nav_history(code, start.isoformat(), end.isoformat(), minimum=2)
        if not response["success"]:
            raise ServiceError({"error": f"{code} 暂无可用净值，请重试或移除该基金"}, 422)
        return response["data"]

    with ThreadPoolExecutor(max_workers=len(codes)) as pool:
        histories = dict(zip(codes, pool.map(history, codes)))
    return {**result, **compare_series(histories, period)}


def _profile(code):
    try:
        return disclosure(code, gateway.fetch_detail(code) or {})
    except Exception:
        logging.getLogger(__name__).exception("Comparison details unavailable for %s", code)
        return disclosure(code, {})
