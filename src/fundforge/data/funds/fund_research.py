"""Assemble a fund report by section, preserving the origin and date of each disclosure."""

import logging
import re
from concurrent.futures import ThreadPoolExecutor

from fundforge.analytics.risk import fund_risk
from fundforge.analytics.risk.core import levels
from fundforge.core.fund_codes import normalize_fund_code
from fundforge.data.cleaning.series import day, invalid, number, select, series
from fundforge.data.funds import fund_rankings, public_funds
from fundforge.data.providers.csrc.api import filings as csrc
from fundforge.data.providers.eastmoney.api import research as em
from fundforge.data.providers.ths.api import funds as ths

_pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="fund-report")


def fund_code(code):
    code = normalize_fund_code(code)
    if not re.fullmatch("[0-9]{6}", code):
        raise invalid("Invalid fund code")
    return code


def holdings(code: str, report_date: str = "", source: str = "auto") -> dict:
    code = fund_code(code)
    if source not in ("auto", "ths", "eastmoney"):
        raise invalid("Invalid holdings source")
    if report_date:
        try:
            report_date = day(report_date)
        except ValueError:
            raise invalid("Invalid report date") from None
    candidates = []
    if source != "eastmoney":
        candidates.append(("ths", lambda: ths.holdings(code, report_date)))
    if source != "ths":
        candidates.append(
            (
                "eastmoney",
                lambda: (
                    em.historical_holdings(code, report_date)
                    if report_date
                    else public_funds.eastmoney_holdings(code)
                ),
            )
        )

    def validate(data):
        if not data or (report_date and data.get("report_date") != report_date):
            return None
        if any(data.get(key) for key in ("stock_codes", "bond_codes", "fund_codes")):
            return data
        return None

    result = select(candidates, validate)
    if not result["success"]:
        return dict(
            public_funds.portfolio([], [], [], None, None),
            success=False,
            failed_sources=result["failed_sources"],
        )
    return dict(result["data"], success=True, failed_sources=result["failed_sources"])


def filings(code: str) -> dict:
    code = fund_code(code)
    result = select([("csrc", lambda: csrc.report(code))], lambda report: report)
    if result["success"]:
        result["total_count"] = len(result["data"]["documents"])
    return result


def qdii(region: str = "A") -> dict:
    if region not in ("A", "E"):
        raise invalid("Expected QDII group A or E")
    return select([("jisilu", lambda: public_funds.qdii_list(region))], lambda rows: rows)


def _status(code):
    rows, _ = fund_rankings.ths_page("all", "1y", 1, 1, code)
    return next((row for row in rows if row["code"] == code), None)


def _optional(name, fetch):
    try:
        return fetch()
    except Exception as exc:
        logging.getLogger(__name__).debug("Unavailable fund section %s (%s)", name, type(exc).__name__)
        return None


def _add_estimate(detail, status, sina, origins):
    estimate = detail.get("realtime_estimate") or {}
    points = detail["net_worth_trend"]
    if points:
        last = points[-1]
        if last["date"] >= (estimate.get("net_worth_date") or ""):
            estimate.update(net_worth=last["net_worth"], net_worth_date=last["date"])
            origins["realtime_estimate.net_worth"] = origins.get("net_worth_trend")
        if status and status["navDate"] == estimate.get("net_worth_date"):
            estimate["official_change_pct"] = status["daily_return"]
    if sina:
        detail["intraday_estimate"] = sina
        origins["intraday_estimate"] = "sina"
        if not estimate.get("estimate_value") and sina["estimate_time"][:10] > (
            estimate.get("net_worth_date") or ""
        ):
            origins["realtime_estimate.estimate_value"] = "sina"
            estimate.update({k: sina[k] for k in ("estimate_value", "estimate_change", "estimate_time")})
    detail["realtime_estimate"] = estimate


def _income_series(code, kind):
    points = {}
    for row in ths.nav_rows(code, kind):
        value = number(row.get("nav"))
        if value is not None:
            points[day(row["date"])] = value
    return [dict(date=d, value=points[d]) for d in sorted(points)[-90:]]


def _detail_holdings(code, ths_only):
    report = holdings(code, source="ths" if ths_only else "auto")
    stocks = report.get("stock_codes") or []
    if ths_only or report.get("source") != "ths" or not report.get("report_date") or not stocks:
        return report

    # Preserve THS weights, changes and values. Only supplement matching disclosure rows.
    extra = _optional("portfolio.industry", lambda: public_funds.eastmoney_holdings(code))
    if not extra or extra.get("report_date") != report["report_date"]:
        return report
    industries = {
        row["code"]: row["industry"] for row in extra.get("stock_codes", [])
        if row.get("code") and row.get("industry") not in (None, "", "-", "--")
    }
    if not any(not row.get("industry") and row["code"] in industries for row in stocks):
        return report
    enriched = [
        dict(row, industry=industries[row["code"]])
        if not row.get("industry") and row["code"] in industries else row
        for row in stocks
    ]
    return dict(report, stock_codes=enriched, stock_codes_new=enriched, industry_source="eastmoney")


def _collect(code, legacy, ths_only):
    tasks = {
        "profile": lambda: ths.profile(code),
        "overview": lambda: ths.overview(code),
        "peer_performance": lambda: ths.performance(code),
        "trading": lambda: _status(code),
        "portfolio": lambda: _detail_holdings(code, ths_only),
    }
    if not ths_only:
        tasks["eastmoney"] = lambda: legacy(code)
        tasks["regulatory"] = lambda: csrc.report(code)
        tasks["archive"] = lambda: em.profile(code)
        tasks["actions"] = lambda: em.actions(code)
        tasks["scale_history"] = lambda: em.scale_history(code)
        tasks["asset_allocation"] = lambda: em.allocation_history(code)
        tasks["holder_structure"] = lambda: em.holder_history(code)
    jobs = {key: _pool.submit(_optional, key, fetch) for key, fetch in tasks.items()}
    return {key: job.result() for key, job in jobs.items()}


def _extend_charts(detail, sections, origins):
    charts = {
        **(sections.get("scale_history") or {}),
        "asset_allocation": sections.get("asset_allocation"),
        "holder_structure": sections.get("holder_structure"),
    }
    for key, archive in charts.items():
        if not archive or not archive["categories"]:
            continue
        recent = detail.get(key) or {}
        dates = recent.get("categories") or []
        if not dates or not recent.get("series"):
            detail[key] = archive
        else:
            # Keep the original precision and latest disclosures even when F10 lags.
            prefix = [d for d in archive["categories"] if d < dates[0]]
            if not prefix:
                continue
            n = len(prefix)
            if key == "scale_fluctuation":
                items = archive["series"][:n] + recent["series"]
            else:
                columns = {item["name"]: item["data"] for item in archive["series"]}
                if any(item.get("name") not in columns for item in recent["series"]):
                    continue
                items = [
                    dict(item, data=columns[item["name"]][:n] + item["data"])
                    for item in recent["series"]
                ]
            detail[key] = dict(recent, categories=prefix + dates, series=items)
        origins[key] = "eastmoney"


def _add_holdings(detail, pf, origins):
    if pf and pf["success"]:
        detail["portfolio"] = pf
        origins["portfolio"] = pf["source"]
        if pf.get("industry_source"):
            origins["portfolio.industry"] = pf["industry_source"]
        history = pf.get("allocation_history", [])[::-1]
        if history and not (detail.get("asset_allocation") or {}).get("series"):
            detail["asset_allocation"] = dict(
                categories=[r["date"] for r in history],
                series=[
                    dict(name=title, data=[r[key] for r in history])
                    for key, title in [
                        ("stock_pct", "股票占比"),
                        ("bond_pct", "债券占比"),
                        ("cash_pct", "现金占比"),
                        ("other_pct", "其他占比"),
                    ]
                ],
            )
            origins["asset_allocation"] = "ths"


def _reinvested(detail, points):
    """Anchor to the first NAV. Never infer distributions from accumulated NAV."""
    events = detail.get("dividends") or []
    if not points or not events or detail.get("splits"):
        return
    count = re.search(r"(\d+)次", str(detail["basic_info"].get("dividend_summary")))
    dates = {row["date"] for row in points if row.get("cash_dividend", 0) > 0}
    if (count and int(count[1]) != len(events)) or len(dates) != len(events) or points[0]["date"] in dates:
        return
    adjusted = levels(points, basis="reinvest")
    for row in points:
        row["reinvested_nav"] = adjusted[row["date"]]


def _add_history(code, detail, status, ths_only, origins):
    points = series(detail.get("net_worth_trend") or [], nav=True)
    is_money = (
        detail["basic_info"].get("is_hb") in (True, 1, "1", "true")
        or "货币" in str(detail["basic_info"].get("fund_type"))
        or "货币" in str(detail["basic_info"].get("fund_name"))
    )
    if is_money:
        # THS uses the same endpoints for income per 10,000 units and 7-day annualized yield.
        detail["basic_info"]["is_hb"] = True
        detail["realtime_estimate"] = {}
        detail["money_market"] = {}
        for key, kind in (("income_per_10k", "dwjz"), ("annualized_7d_pct", "ljjz")):
            detail["money_market"][key] = _optional(kind, lambda: _income_series(code, kind)) or []
        if not ths_only and not all(detail["money_market"].values()):
            alternate = _optional("money_market", lambda: public_funds.money_market(code))
            if alternate and all(alternate.values()):
                detail["money_market"] = alternate
                origins["money_market"] = "eastmoney"
        if any(detail["money_market"].values()):
            origins.setdefault("money_market", "ths")
        points = []
        detail["accumulated_net_worth"] = []
        detail["risk_metrics"] = {}
    else:
        if not points or (status and status.get("navDate") and points[-1]["date"] < status["navDate"]):
            alternate = _optional("unit_nav", lambda: series(ths.nav_rows(code), nav=True)) or []
            if alternate and (not points or alternate[-1]["date"] > points[-1]["date"]):
                points = alternate
                origins["net_worth_trend"] = "ths"
        if not detail.get("accumulated_net_worth") or origins.get("net_worth_trend") == "ths":
            accumulated = _optional("cumulative_nav", lambda: ths.accumulated(code))
            if accumulated:
                detail["accumulated_net_worth"] = accumulated
                origins["accumulated_net_worth"] = "ths"
        dividends = {item["ex_date"]: item["cash_per_10"] / 10
                     for item in detail.get("dividends") or []
                     if item.get("ex_date") and isinstance(item.get("cash_per_10"), (int, float))}
        for point in points:
            if point["date"] in dividends:
                point["cash_dividend"] = dividends[point["date"]]
        _reinvested(detail, points)
        detail["risk_metrics"] = fund_risk(points)
    detail["net_worth_trend"] = points
    sina = None
    if not is_money and not ths_only and not (detail.get("realtime_estimate") or {}).get("estimate_value"):
        sina = _optional("estimate", lambda: public_funds.sina_estimate(code))
    _add_estimate(detail, status, sina, origins)
    return is_money


def _attach_filings(detail, official, origins, is_money):
    # Recent disclosures can verify an observation, but must not replace an entire backtest history.
    detail["regulatory"] = official
    origins["regulatory"] = "csrc"
    if not detail.get("announcements") and official["documents"]:
        detail["announcements"] = official["documents"]
        origins["announcements"] = "csrc"
    if is_money:
        if not any(detail["money_market"].values()) and official["recent"]:
            for field in ("income_per_10k", "annualized_7d_pct"):
                detail["money_market"][field] = [
                    dict(date=r["date"], value=r[field])
                    for r in official["recent"]
                    if r.get(field) is not None
                ]
            origins["money_market"] = "csrc"
        return
    units = {p["date"]: p["net_worth"] for p in detail["net_worth_trend"]}
    for row in official["recent"]:
        value = units.get(row["date"])
        if value is not None and row.get("net_worth") is not None:
            row["history_net_worth"] = value
            row["difference"] = round(value - row["net_worth"], 8)
    if not units and official["recent"]:
        last = official["recent"][-1]
        estimate = detail["realtime_estimate"]
        if last.get("net_worth") and last["date"] > (estimate.get("net_worth_date") or ""):
            estimate.update(net_worth=last["net_worth"], net_worth_date=last["date"])
            estimate.pop("official_change_pct", None)
            origins["realtime_estimate.net_worth"] = "csrc"


def integrated_detail(code, legacy, mode):
    """Combine complementary data. Preserve whole report periods and whole NAV series."""
    ths_only = mode == "ths"
    sections = _collect(code, legacy, ths_only)
    base = sections.get("eastmoney") or {}
    info = base.get("basic_info") or {}
    if normalize_fund_code(info.get("fund_code")) != code or not info.get("fund_name"):
        base = {}
        info = {}
    profile = sections.get("profile") or {}
    archive = sections.get("archive") or {}
    profile_source = "ths" if profile else "eastmoney"
    if not profile:
        profile = archive
    official = sections.get("regulatory")
    if not profile and official:
        profile = {"basic_info": official["basic_info"]}
        profile_source = "csrc"
    overview = sections.get("overview") or {}
    extra = {}
    if not info and not profile:
        return None
    if not ths_only and (not sections.get("peer_performance") or not overview.get("announcements")):
        extra = _optional("eastmoney_overview", lambda: em.overview(code)) or {}
    detail = dict(base)
    detail["basic_info"] = {
        **info,
        **{k: v for k, v in profile.get("basic_info", {}).items() if v not in (None, "", "--")},
    }
    origins = {k: "eastmoney" for k, v in base.items() if v and not k.startswith("_")}
    if profile:
        origins["basic_info"] = profile_source
        detail.setdefault("fees_pct", {})
        for key in ("fees_pct", "investment", "fund_managers"):
            if profile.get(key) and not detail.get(key):
                detail[key] = profile[key]
                origins[key] = profile_source
    if official:
        for key, value in official["basic_info"].items():
            if value and not detail["basic_info"].get(key):
                detail["basic_info"][key] = value
                origins["basic_info." + key] = "csrc"
    if archive and profile_source == "ths":
        for k in ("full_name", "tracking", "dividend_summary"):
            if archive["basic_info"].get(k):
                detail["basic_info"][k] = archive["basic_info"][k]
                origins["basic_info." + k] = "eastmoney"
        for key, value in archive["fees_pct"].items():
            if value is not None and detail["fees_pct"].get(key) is None:
                detail["fees_pct"][key] = value
                origins["fees_pct." + key] = "eastmoney"
    if sections.get("actions"):
        detail.update(sections["actions"])
        origins.update(dividends="eastmoney", splits="eastmoney")
    if extra.get("announcements") and not overview.get("announcements"):
        detail["announcements"] = extra["announcements"]
        origins["announcements"] = "eastmoney"
    for key, value in overview.items():
        if value and not detail.get(key):
            detail[key] = value
            origins[key] = "ths"
    status = sections["trading"]
    if not status and not ths_only:
        status = _optional("trading", lambda: public_funds.trading(code))
    if status:
        detail["trading"] = {
            k: status.get(k) for k in ("code", "navDate", "purchase", "redemption", "daily_return")
        }
        origins["trading"] = "ths" if sections["trading"] else "eastmoney"
    report = sections["peer_performance"] or extra.get("peer_performance")
    peer_source = "ths" if sections["peer_performance"] else "eastmoney"
    if report:
        detail["peer_performance"] = report
        origins["peer_performance"] = peer_source
        returns = {
            key: r["return_pct"] for key, r in report["trailing"].items() if r["return_pct"] is not None
        }
        if returns:
            detail["performance"] = returns
            origins["performance"] = peer_source
    _extend_charts(detail, sections, origins)
    pf = sections["portfolio"]
    _add_holdings(detail, pf, origins)
    if info.get("is_hb") in (True, 1, "1", "true"):
        detail["basic_info"]["is_hb"] = True
    if official and official["basic_info"].get("is_hb"):
        detail["basic_info"]["is_hb"] = True
    is_money = _add_history(code, detail, status, ths_only, origins)
    if official:
        _attach_filings(detail, official, origins, is_money)
    for key in (
        "fund_managers",
        "accumulated_net_worth",
        "ranking_trend",
        "ranking_percentage",
        "same_type_funds",
        "position_trend",
        "total_return_trend",
        "announcements",
    ):
        detail.setdefault(key, [])
    for key in (
        "holder_structure",
        "subscription_redemption",
        "asset_allocation",
        "performance",
        "performance_evaluation",
        "scale_fluctuation",
    ):
        detail.setdefault(key, {})
    detail.setdefault("portfolio", public_funds.portfolio([], [], [], None, None))
    origins = {
        key: value
        for key, value in origins.items()
        if value and detail.get(key.split(".")[0]) and key != "cleaning_timestamp"
    }
    detail["_data_source"] = dict(
        mode=mode,
        used="eastmoney" if base else profile_source,
        fallback=not base and not ths_only,
        sections=origins,
        missing=[
            name
            for name in ("net_worth_trend", "trading", "peer_performance", "announcements", "fees_pct")
            if not detail.get(name) and not (is_money and name == "net_worth_trend")
        ]
        + ([] if pf and pf["success"] else ["portfolio"])
        + (["regulatory"] if not official and not ths_only else [])
        + (["money_market"] if is_money and not all(detail["money_market"].values()) else []),
    )
    return detail


def institutional_holdings(report_date: str, scope: str = "stock", limit: int = 100) -> dict:
    """CNInfo aggregates across funds, not positions in an individual fund."""
    try:
        stamp = day(report_date)
    except ValueError:
        raise invalid("Invalid report date") from None
    if (
        stamp[5:] not in ("03-31", "06-30", "09-30", "12-31")
        or scope not in ("stock", "industry")
        or not 1 <= limit <= 500
    ):
        raise invalid("Expected a quarter end, stock or industry, and limit 1..500")

    from fundforge.data.providers.cninfo.api import fetch_holdings

    return select([("cninfo", lambda: fetch_holdings(stamp, scope, limit))], lambda rows: rows)
