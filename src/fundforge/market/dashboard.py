from fundforge.core.json import _json_loads
from fundforge.infrastructure.database.models import (
    FundBasicInfo,
    FundEstimate,
    FundRiskMetrics,
    FundScreeningRank,
)

RESEARCH_FUND_GROUPS = [
    {"key": "equity", "name": "股票型", "keywords": ["股票"]},
    {"key": "hybrid", "name": "混合型", "keywords": ["混合"]},
    {"key": "bond", "name": "债券型", "keywords": ["债券", "债券型"]},
    {"key": "index", "name": "指数型", "keywords": ["指数", "联接"]},
    {"key": "qdii", "name": "QDII", "keywords": ["QDII"]},
    {"key": "fof", "name": "FOF", "keywords": ["FOF"]},
    {"key": "money", "name": "货币型（暂不支持）", "keywords": ["货币"]},
]


UNAVAILABLE_FUND_GROUPS = {"money"}  # 数据源不支持的分组


def _to_float(value):
    if value is None or value == '' or value == '--':
        return None
    try:
        text = str(value).replace('%', '').replace(',', '').strip()
        return float(text)
    except (TypeError, ValueError):
        return None


def _round_or_none(value, digits=2):
    num = _to_float(value)
    return round(num, digits) if num is not None else None


def _median(values):
    nums = sorted(v for v in (_to_float(item) for item in values) if v is not None)
    if not nums:
        return None
    mid = len(nums) // 2
    if len(nums) % 2:
        return round(nums[mid], 2)
    return round((nums[mid - 1] + nums[mid]) / 2, 2)


def _avg(values):
    nums = [v for v in (_to_float(item) for item in values) if v is not None]
    return round(sum(nums) / len(nums), 2) if nums else None


def _positive_rate(values):
    nums = [v for v in (_to_float(item) for item in values) if v is not None]
    return round(sum(1 for v in nums if v > 0) / len(nums) * 100, 2) if nums else None


def _sum(values):
    nums = [v for v in (_to_float(item) for item in values) if v is not None]
    return round(sum(nums), 2) if nums else None


def _fund_type_matches(fund_type, fund_name, keywords):
    text = f"{fund_type or ''} {fund_name or ''}".upper()
    return any(str(keyword).upper() in text for keyword in keywords)


def _fund_group_key(fund_type, fund_name):
    for group in RESEARCH_FUND_GROUPS:
        if _fund_type_matches(fund_type, fund_name, group["keywords"]):
            return group["key"]
    return "other"


def _research_fund_row(basic, risk=None, rank=None, estimate=None):
    perf = _json_loads(basic.performance_json, {}) if basic else {}
    return {
        "fund_code": basic.fund_code if basic else None,
        "fund_name": basic.fund_name if basic else None,
        "fund_type": basic.fund_type if basic else None,
        "return_1m": _round_or_none(perf.get("1_month_return")),
        "return_3m": _round_or_none(perf.get("3_month_return")),
        "return_6m": _round_or_none(perf.get("6_month_return")),
        "return_1y": _round_or_none(perf.get("1_year_return") if perf else basic.return_1y),
        "return_3y": _round_or_none(perf.get("3_year_return")),
        "max_drawdown_1y": _round_or_none(risk.max_drawdown_1y if risk else None),
        "volatility_1y": _round_or_none(risk.volatility_1y if risk else None),
        "sharpe_ratio_1y": _round_or_none(risk.sharpe_ratio_1y if risk else None),
        "calmar_ratio_1y": _round_or_none(risk.calmar_ratio_1y if risk else None),
        "rank_pct_1y": _round_or_none(rank.rank_pct_1y if rank else None),
        "pass_4433": bool(rank and rank.pass_4433 == 1),
        "estimate_change": _round_or_none(estimate.estimate_change if estimate else None),
        "estimate_time": estimate.estimate_time if estimate else None,
        "nav": _round_or_none(estimate.net_worth if estimate else None, 4),
        "nav_date": estimate.net_worth_date if estimate else None,
        "updated_time": basic.updated_time.isoformat() if basic and basic.updated_time else None,
    }


def _research_base_rows(db):
    return (
        db.query(
            FundBasicInfo,
            FundRiskMetrics,
            FundScreeningRank,
            FundEstimate,
        )
        .outerjoin(FundRiskMetrics, FundBasicInfo.fund_code == FundRiskMetrics.fund_code)
        .outerjoin(FundScreeningRank, FundBasicInfo.fund_code == FundScreeningRank.fund_code)
        .outerjoin(FundEstimate, FundBasicInfo.fund_code == FundEstimate.fund_code)
        .all()
    )


def _build_research_market_stats(db):
    rows = _research_base_rows(db)
    items = [_research_fund_row(basic, risk, rank, estimate) for basic, risk, rank, estimate in rows]
    total = len(items)
    risk_ready = sum(1 for _, risk, _, _ in rows if risk and risk.sharpe_ratio_1y is not None)
    rank_ready = sum(1 for _, _, rank, _ in rows if rank)
    pass_4433 = sum(1 for _, _, rank, _ in rows if rank and rank.pass_4433 == 1)

    # P2: QDII 子类型合并为 "QDII"，避免碎片化
    def _consolidate_type(fund_type):
        ft = fund_type or "未分类"
        if ft.startswith("QDII"):
            return "QDII"
        return ft

    type_map = {}
    group_map = {}
    all_sharpe_values = []
    all_volatility_values = []
    all_drawdown_values = []
    all_return_3y_values = []
    for item, (_, risk, _, _) in zip(items, rows):
        fund_type = _consolidate_type(item.get("fund_type"))
        type_stat = type_map.setdefault(
            fund_type,
            {
                "fund_type": fund_type,
                "count": 0,
                "pass_4433": 0,
                "return_1y_values": [],
                "return_3m_values": [],
            },
        )
        type_stat["count"] += 1
        type_stat["pass_4433"] += 1 if item.get("pass_4433") else 0
        type_stat["return_1y_values"].append(item.get("return_1y"))
        type_stat["return_3m_values"].append(item.get("return_3m"))

        group_key = _fund_group_key(item.get("fund_type"), item.get("fund_name"))
        group_stat = group_map.setdefault(
            group_key,
            {
                "key": group_key,
                "name": next((g["name"] for g in RESEARCH_FUND_GROUPS if g["key"] == group_key), "其他"),
                "count": 0,
                "return_1y_values": [],
            },
        )
        group_stat["count"] += 1
        group_stat["return_1y_values"].append(item.get("return_1y"))

        if risk:
            all_sharpe_values.append(risk.sharpe_ratio_1y)
            all_volatility_values.append(risk.volatility_1y)
            all_drawdown_values.append(risk.max_drawdown_1y)
        all_return_3y_values.append(item.get("return_3y"))

    type_stats = []
    for stat in type_map.values():
        type_stats.append(
            {
                "fund_type": stat["fund_type"],
                "count": stat["count"],
                "ratio": round(stat["count"] / total * 100, 2) if total else 0,
                "pass_4433": stat["pass_4433"],
                "pass_rate": round(stat["pass_4433"] / stat["count"] * 100, 2) if stat["count"] else 0,
                "return_1y_median": _median(stat["return_1y_values"]),
                "return_3m_median": _median(stat["return_3m_values"]),
            }
        )
    type_stats.sort(key=lambda item: item["count"], reverse=True)

    group_stats = []
    for stat in group_map.values():
        group_stats.append(
            {
                "key": stat["key"],
                "name": stat["name"],
                "count": stat["count"],
                "ratio": round(stat["count"] / total * 100, 2) if total else 0,
                "return_1y_median": _median(stat["return_1y_values"]),
                "available": stat["key"] not in UNAVAILABLE_FUND_GROUPS,
            }
        )
    group_stats.sort(key=lambda item: item["count"], reverse=True)

    latest_update = max(
        (basic.updated_time for basic, _, _, _ in rows if basic and basic.updated_time),
        default=None,
    )

    # P2: 市场覆盖率（相对于天天基金全量列表）
    market_total = 27038  # 天天基金 fundcode_search.js 全量
    coverage_rate = round(total / market_total * 100, 2) if market_total else None

    return {
        "summary": {
            "total_funds": total,
            "market_total": market_total,
            "coverage_rate": coverage_rate,
            "risk_ready": risk_ready,
            "risk_ready_rate": round(risk_ready / total * 100, 2) if total else 0,
            "rank_ready": rank_ready,
            "rank_ready_rate": round(rank_ready / total * 100, 2) if total else 0,
            "pass_4433": pass_4433,
            "pass_4433_rate": round(pass_4433 / total * 100, 2) if total else 0,
            "return_1y_median": _median(item.get("return_1y") for item in items),
            "return_3m_median": _median(item.get("return_3m") for item in items),
            "return_3y_median": _median(all_return_3y_values),
            "sharpe_1y_median": _median(all_sharpe_values),
            "volatility_1y_median": _median(all_volatility_values),
            "max_drawdown_1y_median": _median(all_drawdown_values),
            "positive_1y_rate": _positive_rate(item.get("return_1y") for item in items),
            "latest_update": latest_update.isoformat() if latest_update else None,
        },
        "type_stats": type_stats[:30],
        "group_stats": group_stats,
    }


def _build_research_fund_dashboard(db, limit=5):
    rows = _research_base_rows(db)
    grouped = {
        group["key"]: {
            "key": group["key"],
            "name": group["name"],
            "items": [],
            "summary": {},
        }
        for group in RESEARCH_FUND_GROUPS
    }
    grouped["other"] = {"key": "other", "name": "其他", "items": [], "summary": {}}

    for basic, risk, rank, estimate in rows:
        item = _research_fund_row(basic, risk, rank, estimate)
        group_key = _fund_group_key(item.get("fund_type"), item.get("fund_name"))
        grouped.setdefault(group_key, {"key": group_key, "name": "其他", "items": [], "summary": {}})
        grouped[group_key]["items"].append(item)

    cards = []
    for group in grouped.values():
        items = group["items"]
        if not items:
            continue
        sorted_items = sorted(
            items,
            key=lambda item: (
                item.get("pass_4433") is True,
                item.get("sharpe_ratio_1y") if item.get("sharpe_ratio_1y") is not None else -999,
                item.get("return_1y") if item.get("return_1y") is not None else -999,
            ),
            reverse=True,
        )
        cards.append(
            {
                "key": group["key"],
                "name": group["name"],
                "available": group["key"] not in UNAVAILABLE_FUND_GROUPS,
                "summary": {
                    "total": len(items),
                    "pass_4433": sum(1 for item in items if item.get("pass_4433")),
                    "return_1y_avg": _avg(item.get("return_1y") for item in items),
                    "sharpe_1y_avg": _avg(item.get("sharpe_ratio_1y") for item in items),
                },
                "items": sorted_items[:limit],
            }
        )

    cards.sort(key=lambda card: card["summary"]["total"], reverse=True)
    return {"cards": cards, "limit": limit}
