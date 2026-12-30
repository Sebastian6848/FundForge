"""Canonical journal records and their inventory and external cash effects."""

from datetime import date, datetime
from math import isclose
from zoneinfo import ZoneInfo

from fundforge.portfolio.ledgers import amount, fail, label, normalize

SHANGHAI = ZoneInfo("Asia/Shanghai")


def today():
    return datetime.now(SHANGHAI).date().isoformat()


def day(value):
    try:
        result = date.fromisoformat(value).isoformat()
    except (ValueError, TypeError):
        fail("请输入有效的交易日期")
    if result > today():
        fail("交易日期不能晚于今天")
    return result


def key(position):
    return position["kind"] + ":" + (position["code"] or position["name"])


def parse(raw):
    if (
        not isinstance(raw, dict)
        or not isinstance(raw.get("id"), str)
        or not 1 <= len(raw["id"].strip()) <= 128
    ):
        fail("交易需要唯一编号")
    action = raw.get("type")
    kind = raw.get("kind", "fund")
    status = raw.get("status", "settled")
    cash = kind == "cash"
    if action not in (("deposit", "withdraw", "dividend") if cash else ("buy", "sell")):
        fail("交易类型无效")
    if status not in ("settled", "pending", "cancelled") or (status != "settled" and kind != "fund"):
        fail("交易状态无效")
    code = raw.get("fundCode", "")
    name = label(raw.get("fundName") or code)
    asset = normalize([{"kind": kind, "code": code, "name": name, "units": 1, "cost": 1}])[0]
    nav = 1 if cash else amount(raw.get("nav") or 0)
    if not nav and status == "settled":
        fail("成交单价必须大于零")
    value = amount(raw.get("amount", 0))
    units = amount(raw.get("share", 0))
    fee = amount(raw.get("fee", 0))
    if cash and (fee or raw.get("cashAccount")):
        fail("现金流水不支持手续费或指定结算账户")
    if action == "buy" or cash:
        if nav and units and not isclose(units * nav, value, abs_tol=1e-6):
            fail("金额、份额和成交单价不一致")
        units = value / nav if nav else 0
    else:
        if value and not isclose(units * nav, value, abs_tol=1e-6):
            fail("金额、份额和成交单价不一致")
        value = nav * units
    if not (units if action == "sell" else value) or (action == "sell" and nav and fee > value):
        fail("请输入有效的交易金额、份额和手续费")
    stamp = datetime.now(SHANGHAI).isoformat()
    return {
        "id": raw["id"],
        "kind": kind,
        "type": action,
        "status": status,
        "tradeDate": day(raw.get("tradeDate")),
        "fundCode": asset["code"],
        "fundName": name,
        "nav": nav,
        "share": amount(units),
        "amount": amount(value),
        "fee": fee,
        "cashAccount": label(raw["cashAccount"]) if raw.get("cashAccount") else "",
        "createdAt": str(raw.get("createdAt") or stamp),
        "settledAt": str(raw.get("settledAt") or stamp) if status == "settled" else "",
    }


def effects(entry):
    """Positive external money enters at the close. A cash-funded trade is internal."""
    if entry["status"] != "settled":
        return {}, 0
    if entry["type"] == "transfer":
        return entry["changes"], 0
    sign = -1 if entry["type"] in ("withdraw", "sell") else 1
    asset = entry["kind"] + ":" + (entry["fundCode"] or entry["fundName"])
    changes = {asset: sign * entry["share"]}
    flow = sign * entry["amount"] + entry["fee"]
    if entry["cashAccount"]:
        changes["cash:" + entry["cashAccount"]] = -flow
        flow = 0
    if entry["type"] == "dividend":
        flow = 0
    return changes, flow


def apply(positions, entry):
    rows = {key(p): dict(p) for p in positions}
    changes, _ = effects(entry)
    for symbol, delta in changes.items():
        if not delta:
            continue
        kind, code = symbol.split(":", 1)
        row = rows.setdefault(
            symbol,
            {
                "kind": kind,
                "code": "" if kind == "cash" else code,
                "name": code if kind == "cash" else entry["fundName"],
                "units": 0,
                "cost": 0,
            },
        )
        prior = row["units"]
        remaining = prior + delta
        if delta < 0 and isclose(prior, -delta, rel_tol=1e-15):
            del rows[symbol]
            continue
        if remaining < 0:
            fail("可用份额或现金不足")
        if delta > 0 and kind != "cash":
            row["cost"] = (prior * row["cost"] + entry["amount"] + entry["fee"]) / remaining
        row["units"] = remaining
    return normalize(list(rows.values()))
