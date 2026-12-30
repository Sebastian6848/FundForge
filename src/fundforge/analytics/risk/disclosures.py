"""Fund-specific risk observations from an existing, dated detail payload."""

from datetime import date
from math import isfinite

from fundforge.analytics.comparison import disclosure

from .core import pct


def _valid(value):
    return isinstance(value, (float, int)) and isfinite(value) and value >= 0


def _dates(chart, values):
    return sorted((d, v) for d, v in zip(chart.get("categories") or [], values) if d and _valid(v))


def analyze_fund_risk(detail: dict, valuation_date: date) -> dict:
    """分析所给基金详情快照的规模、机构占比、前十股票披露覆盖和报告期年龄。估值日仅用于计算时差。"""
    profile = disclosure((detail.get("basic_info") or {}).get("fund_code"), detail)
    report = profile["date"]
    age = (valuation_date - date.fromisoformat(report)).days if report else None
    if age is not None and age < 0:
        raise ValueError("Report date is after valuation_date")
    scale = detail.get("scale_fluctuation") or {}
    sizes = _dates(
        scale, (row.get("y") if isinstance(row, dict) else row for row in scale.get("series") or [])
    )
    holders = detail.get("holder_structure") or {}
    institution = next(
        (item.get("data") for item in holders.get("series") or [] if item.get("name") == "机构持有比例"), []
    )
    holdings = _dates(holders, institution or [])
    for observations in (sizes, holdings):
        if observations and observations[-1][0] > valuation_date.isoformat():
            raise ValueError("Disclosure is after valuation_date")
    change = None
    if len(sizes) > 1 and sizes[-2][1]:
        change = pct(sizes[-1][1] / sizes[-2][1] - 1)
    weights = [s["weight"] for s in profile["stocks"]]
    covered = (
        sum(weights) if report and profile["complete"] and weights and all(map(_valid, weights)) else None
    )
    return {
        "report_date": report,
        "report_age_days": age,
        "top_10_disclosed_pct": covered,
        "disclosed_count": len(weights),
        "size_date": sizes[-1][0] if sizes else None,
        "net_assets_100m_cny": sizes[-1][1] if sizes else None,
        "size_change_pct": change,
        "size_percentile": pct(sum(v <= sizes[-1][1] for _, v in sizes) / len(sizes)) if sizes else None,
        "size_sample_count": len(sizes),
        "institution_date": holdings[-1][0] if holdings else None,
        "institution_pct": holdings[-1][1] if holdings else None,
        "trading": detail.get("trading") or {},
    }
