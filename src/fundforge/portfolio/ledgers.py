"""Local CNY position snapshots. Reject concurrent replacement of a newer book."""

import re

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from fundforge.core.errors import ServiceError
from fundforge.data.cleaning.symbols import get_exchange
from fundforge.infrastructure.database.models import AssetLedger


def fail(message, status=400):
    raise ServiceError({"success": False, "error": message}, status)


def describe(book):
    return {"id": book.id, "name": book.name, "revision": book.revision, "positions": book.positions}


def list_ledgers(db):
    return {"items": [describe(book) for book in db.query(AssetLedger).order_by(AssetLedger.id)]}


def label(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 40:
        fail("名称需为 1 至 40 个字符")
    return value.strip()


def amount(value):
    if type(value) not in (int, float) or not 0 <= value <= 1e12:
        fail("请输入有效的非负数")
    return value


def normalize(positions):
    if not isinstance(positions, list):
        fail("持仓格式错误")
    rows, seen = [], set()
    for row in positions:
        if not isinstance(row, dict) or row.get("kind") not in ("cash", "stock", "fund"):
            fail("资产类型无效")
        kind = row["kind"]
        name = label(row.get("name"))
        code = "" if kind == "cash" else label(row.get("code"))
        if kind != "cash" and not re.fullmatch("[0-9]{6}", code):
            fail("请输入六位代码")
        if kind == "stock" and (not get_exchange(code) or code.startswith(("5", "15", "16"))):
            fail("股票仅支持沪深北 A 股")
        key = (kind, code or name)
        if key in seen:
            fail("同类代码或现金账户重复，请修改已有持仓")
        seen.add(key)
        units = amount(row.get("units"))
        if not units:
            fail("数量或余额须大于零")
        cost = 1 if kind == "cash" else amount(row.get("cost"))
        rows.append({"kind": kind, "name": name, "code": code, "units": units, "cost": cost})
    return rows


def save_ledger(db, name, positions, ledger_id=0, revision=0):
    name, positions = label(name), normalize(positions)
    if type(ledger_id) is not int or type(revision) is not int or min(ledger_id, revision) < 0:
        fail("账本编号或版本无效")
    try:
        if ledger_id:
            from fundforge.portfolio.account.journal import track_edit

            prior = db.get(AssetLedger, ledger_id)
            if prior and prior.revision == revision:
                track_edit(db, prior, positions)
            result = db.execute(
                update(AssetLedger)
                .filter_by(id=ledger_id, revision=revision)
                .values(name=name, positions=positions, revision=revision + 1)
            )
            if not result.rowcount:
                fail("账本已变化，请重新加载后再编辑", 409)
            book = db.get(AssetLedger, ledger_id)
        else:
            book = AssetLedger(name=name, positions=positions, revision=1)
            db.add(book)
        db.flush()
        return describe(book)
    except IntegrityError:
        fail("账本名称已存在", 409)
