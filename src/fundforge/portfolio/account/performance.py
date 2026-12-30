"""Reconstruct settled holdings from a book, then mark each observed close."""

from collections import defaultdict
from datetime import date, datetime
from math import fsum

from sqlalchemy import update

from fundforge.analytics.account import calculate_twr
from fundforge.analytics.account.attribution import contributions
from fundforge.analytics.risk.reports import analyze_performance, analyze_tail_risk
from fundforge.infrastructure.database.models import AssetLedger, LedgerValuation
from fundforge.portfolio.ledgers import fail

from .entries import SHANGHAI, day, effects, key, today
from .journal import read


def inventory(book, transactions):
    """Reverse daily changes, including positions that have since been closed."""
    units = {key(p): p["units"] for p in book["positions"]}
    events = defaultdict(list)
    for record in transactions:
        if record["status"] == "settled":
            events[record["tradeDate"]].append(record)
    closing = {}
    for stamp in sorted(events, reverse=True):
        closing[stamp] = units.copy()
        parts = defaultdict(list)
        for record in events[stamp]:
            for symbol, delta in effects(record)[0].items():
                parts[symbol].append(-delta)
        for symbol, changes in parts.items():
            balance = fsum([units.get(symbol, 0), *changes])
            if abs(balance) <= 1e-9:
                units.pop(symbol, None)
            elif balance < 0:
                fail(f"{stamp} 前 {symbol} 余额为负，请核对持仓与已结算流水")
            else:
                units[symbol] = balance
    return units, events, closing


def prices(sdk, symbol, start, end, refresh):
    kind, code = symbol.split(":", 1)
    if kind == "stock":
        result = sdk.data.kline(code, adjust="none", start_date=start, end_date=end)
        field = "close"
    else:
        with sdk.sessions() as db:
            result = sdk.data.nav_history(code, start, end, db=db)
            if refresh and result.get("source") == "database":
                local = result["data"]
                if local[0]["date"] > start or local[-1]["date"] < end:
                    fresh = sdk.data.nav_history(code, start, end, db=db, minimum=len(local) + 1)
                    if fresh.get("success"):
                        result = fresh
        field = "net_worth"
    rows = {
        p["date"]: p[field] for p in result.get("data") or [] if start <= p["date"] <= end and p[field] > 0
    }
    return rows, result.get("source")


def valuations(sdk, start, end, opening, events, closing, report, refresh):
    symbols = set(opening)
    for rows in events.values():
        for r in rows:
            symbols.update(effects(r)[0])
    history = {}
    dates = {start, end, *events}
    for symbol in sorted(symbols):
        if symbol.startswith("cash:"):
            continue
        rows, source = prices(sdk, symbol, start, end, refresh)
        history[symbol] = rows
        report["sources"][symbol] = {
            "source": source,
            "observations": len(rows),
            "last": max(rows, default=None),
        }
        dates.update(rows)
    units = opening
    points = []
    skipped = []
    for stamp in sorted(dates):
        units = closing.get(stamp, units)
        transfers = defaultdict(float)
        flows = []
        allocated = defaultdict(float)
        for r in events.get(stamp, []):
            changes, flow = effects(r)
            flows.append(flow)
            if r["type"] == "transfer":
                for k, v in changes.items():
                    transfers[k] += v
            elif r["type"] != "dividend":
                for symbol, units_delta in changes.items():
                    # Internal trades transfer the same consideration out of cash.
                    allocated[symbol] += (
                        units_delta if symbol.startswith("cash:") else units_delta * r["nav"] + r["fee"]
                    )
        required = units.keys() | transfers.keys()
        marks = {k: 1 if k.startswith("cash:") else history[k].get(stamp) for k in required}
        missing = [k for k, v in marks.items() if v is None]
        if missing:
            if stamp == start or stamp in events:
                fail(
                    f"{stamp} 缺少 {', '.join(sorted(missing))} 的收盘价或公布净值，无法核算该日流水或期初市值"
                )
            skipped.append(stamp)
            continue
        if stamp not in events and stamp not in (start, end) and not any(k in history for k in units):
            continue
        values = {k: v * marks[k] for k, v in units.items()}
        value = fsum(values.values())
        for symbol, delta in transfers.items():
            allocated[symbol] += delta * marks[symbol]
        previous = points[-1]["values"] if points else (values if opening else {})
        pnl = {
            k: fsum([values.get(k, 0), -previous.get(k, 0), -allocated[k]])
            for k in previous.keys() | values.keys() | allocated.keys()
        }
        flow = fsum(flows + [v * marks[k] for k, v in transfers.items()])
        points.append({"date": stamp, "value": value, "flow": flow, "pnl": pnl, "values": values})
    if skipped:
        report["warnings"].append(f"有 {len(skipped)} 个候选日期缺少共同报价，最近缺失日 {skipped[-1]}。")
    if not units and points[-1]["date"] not in events and len(points) > 1:
        points.pop()
    return points


def analyze(sdk, ledger_id, opening_date="", refresh=True):
    with sdk.sessions() as db:
        state = read(db, ledger_id)
        saved = db.get(LedgerValuation, ledger_id)
        revision = state["book"]["revision"]
        if saved and saved.revision == revision:
            if not refresh and not opening_date:
                return {**saved.report, "cached": True}
            opening_date = opening_date or saved.report.get("opening_date")
        previous = saved.report if saved else {}
    opening, events, closing = inventory(**state)
    if opening and opening == previous.get("opening") and previous.get("opening_date"):
        prior_date = previous["opening_date"]
        if not events or prior_date < min(events):
            opening_date = opening_date or prior_date
    report = {
        "ledger_id": ledger_id,
        "revision": revision,
        "opening": opening,
        "opening_date": None,
        "first_trade": min(events, default=None),
        "warnings": [],
        "sources": {},
        "cached": False,
        "series": [],
        "risk": None,
        "tail": None,
    }
    if opening:
        if not opening_date:
            return dict(report, status="opening_required")
        start = day(opening_date)
        if events and start >= min(events):
            fail("期初日期须早于第一笔结算流水")
        report["opening_date"] = start
    elif events:
        start = min(events)
    else:
        return dict(report, status="empty")
    points = valuations(sdk, start, today(), opening, events, closing, report, refresh)
    if not opening and points[0]["flow"] <= 0:
        fail("首日缺少净投入，请核对期初资产及分红、出入金流水")
    try:
        report.update(calculate_twr(points))
    except ValueError as exc:
        fail(str(exc))
    series = report["series"]
    warnings = report["warnings"]
    if report["reason"]:
        warnings.append(report["reason"])
    if series[0]["nav"] != 1:
        warnings.append("首日成交损益与费用计入 TWR，风险指标从首日收盘净值起算。")
    if len(series) < 2 or any(p["nav"] <= 0 for p in series):
        warnings.append("有效正净值不足或发生本金全损，暂不估算风险。")
    else:
        risk = analyze_performance(series)
        tail = analyze_tail_risk(series)
        days = (date.fromisoformat(series[-1]["date"]) - date.fromisoformat(start)).days
        if days < 365:
            warnings.append("不足一年，XIRR 和年化指标为区间外推。")
        if len(series) < 82:
            warnings.append("尾部样本不足 5 个，VaR 和 CVaR 估计不稳定。")
        if days > 2 * (len(series) - 1) + 5:
            warnings.append("估值间隔稀疏，省略按日频年化的指标。")
            for metric in (
                "annual_return",
                "volatility",
                "sharpe_ratio",
                "legacy_sharpe_ratio",
                "sortino_ratio",
                "calmar_ratio",
                "downside_deviation",
            ):
                risk[metric] = None
        report.update(risk=risk, tail=tail)
    report["contributions"] = contributions(points, series, report["risk"])
    report.update(status="ok", as_of=series[-1]["date"], computed_at=datetime.now(SHANGHAI).isoformat())
    with sdk.sessions() as db, db.begin():
        # Acquire the SQLite write lock only after fetching prices.
        if not db.execute(
            update(AssetLedger).filter_by(id=ledger_id, revision=revision).values(revision=revision)
        ).rowcount:
            fail("计算期间账本已变化，请重新加载", 409)
        db.merge(LedgerValuation(ledger_id=ledger_id, revision=revision, report=report))
    return report
