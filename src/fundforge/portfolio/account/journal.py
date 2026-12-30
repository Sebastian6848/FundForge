"""Mutate holdings and the journal in one revision-checked SQL transaction."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import update

from fundforge.infrastructure.database.models import AssetLedger, LedgerEntry, LedgerValuation
from fundforge.portfolio.ledgers import describe, fail, normalize

from .entries import SHANGHAI, apply, day, effects, key, parse, today


def get_book(db, ledger_id):
    book = db.get(AssetLedger, ledger_id)
    if not book:
        fail("找不到该账本", 404)
    return book


def records(db, ledger_id):
    entries = db.query(LedgerEntry).filter_by(ledger_id=ledger_id)
    return sorted(
        (e.payload for e in entries), key=lambda t: (t["tradeDate"], t["createdAt"], t["id"]), reverse=True
    )


def read(db, ledger_id):
    book = get_book(db, ledger_id)
    return {"book": describe(book), "transactions": records(db, ledger_id)}


def track_edit(db, book, positions):
    # Once history has begun, quantity edits are in-kind transfers at closing prices.
    if not (db.query(LedgerEntry).filter_by(ledger_id=book.id).first() or db.get(LedgerValuation, book.id)):
        return
    prior = {key(p): p["units"] for p in book.positions}
    current = {key(p): p["units"] for p in positions}
    delta = {
        k: current.get(k, 0) - prior.get(k, 0)
        for k in prior.keys() | current.keys()
        if prior.get(k) != current.get(k)
    }
    if delta:
        uid = "edit_" + uuid4().hex
        payload = {
            "id": uid,
            "kind": "transfer",
            "type": "transfer",
            "status": "settled",
            "createdAt": datetime.now(SHANGHAI).isoformat(),
            "tradeDate": today(),
            "changes": delta,
        }
        db.add(LedgerEntry(ledger_id=book.id, entry_id=uid, payload=payload))


def _same(a, b):
    return (
        all(a.get(k) == b.get(k) for k in ("kind", "fundCode", "type", "tradeDate", "fee", "cashAccount"))
        and (a["fundName"] == b["fundName"] if a["kind"] == "cash" else True)
        and (a["share"] == b["share"] if a["type"] == "sell" else a["amount"] == b["amount"])
    )


def apply_trade(positions, entry, existing):
    # A late entry cannot be funded by a later deposit or retroactively change
    # the average cost of an already booked sale.
    changes, _ = effects(entry)
    balances = {key(p): p["units"] for p in positions}
    future = {}
    for row in existing.values():
        other = row.payload
        stamp = other["tradeDate"]
        if stamp <= entry["tradeDate"] or other["status"] != "settled":
            continue
        for symbol, delta in effects(other)[0].items():
            if symbol not in changes:
                continue
            if not symbol.startswith("cash:") and (
                changes[symbol] * delta < 0 or other["type"] == "transfer"
            ):
                fail("补录会改变后续交易成本，请按该资产的成交顺序记账")
            if changes[symbol] < 0:
                bucket = future.setdefault(stamp, {})
                bucket[symbol] = bucket.get(symbol, 0) + delta
    for stamp in sorted(future, reverse=True):
        for symbol, delta in future[stamp].items():
            balances[symbol] = balances.get(symbol, 0) - delta
            if balances[symbol] + changes[symbol] < -1e-9:
                fail(f"补录会导致 {stamp} 前 {symbol} 余额不足")
    return apply(positions, entry)


def write(db, ledger_id, revision, action, entries, positions=None):
    if type(revision) is not int or not isinstance(entries, list):
        fail("请提供账本版本和交易列表")
    if action not in ("record", "settle", "cancel", "migrate", "restore", "merge"):
        fail("未知交易操作")
    if action in ("record", "settle", "cancel") and len(entries) != 1:
        fail("请逐笔提交交易")
    book = get_book(db, ledger_id)
    if revision != book.revision:
        fail("账本已变化，请重新加载", 409)
    existing = {r.entry_id: r for r in db.query(LedgerEntry).filter_by(ledger_id=ledger_id)}
    next_positions = book.positions
    changed = False
    if action in ("merge", "restore"):
        next_positions = normalize(positions)
        if [p for p in next_positions if p["kind"] != "fund"] != [
            p for p in book.positions if p["kind"] != "fund"
        ]:
            fail("基金导入不能修改股票或现金")
        if action == "merge" and any(p not in next_positions for p in book.positions):
            fail("补入不能覆盖原持仓")
        if action == "restore":
            for uid, row in list(existing.items()):
                payload = row.payload
                if payload["kind"] == "fund":
                    if payload["cashAccount"]:
                        fail("有现金联动流水，不能单独替换基金历史")
                    db.delete(existing.pop(uid))
                elif payload["kind"] == "transfer" and any(k.startswith("fund:") for k in payload["changes"]):
                    fail("有基金实物转入转出，不能单独替换基金历史")
            db.flush()
        changed = True
    for raw in entries:
        if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
            fail("交易编号无效")
        row = existing.get(raw["id"])
        if action in ("settle", "cancel"):
            if not row or row.payload["status"] != "pending":
                fail("挂单已处理或不存在", 409)
            if action == "cancel":
                row.payload = {**row.payload, "status": "cancelled"}
            else:
                prior = row.payload
                if day(raw.get("tradeDate")) != prior["tradeDate"]:
                    fail("结算净值日期不匹配")
                settled = parse(
                    {
                        **prior,
                        "nav": raw.get("nav"),
                        "status": "settled",
                        "share": prior["share"] if prior["type"] == "sell" else 0,
                        "amount": prior["amount"] if prior["type"] == "buy" else 0,
                    }
                )
                next_positions = apply_trade(next_positions, settled, existing)
                row.payload = settled
            changed = True
            continue
        entry = parse(raw)
        if action != "record" and (entry["kind"] != "fund" or entry["cashAccount"]):
            fail("仅支持迁移独立结算的基金流水")
        if row:
            prior = row.payload
            if (
                action == "migrate"
                and _same(prior, entry)
                and (
                    entry["status"] == "pending"
                    or (entry["status"] == prior["status"] and entry["nav"] == prior["nav"])
                )
            ):
                continue
            fail("交易编号已存在或内容冲突", 409)
        if action == "record":
            if entry["status"] == "cancelled":
                fail("新交易不能直接撤单")
            if entry["status"] == "settled":
                next_positions = apply_trade(next_positions, entry, existing)
        row = LedgerEntry(ledger_id=ledger_id, entry_id=entry["id"], payload=entry)
        existing[entry["id"]] = row
        db.add(row)
        changed = True
    if changed:
        result = db.execute(
            update(AssetLedger)
            .filter_by(id=ledger_id, revision=revision)
            .values(revision=revision + 1, positions=next_positions)
        )
        if not result.rowcount:
            fail("账本已变化，请重新加载", 409)
        db.flush()
        db.refresh(book)
    return read(db, ledger_id)
