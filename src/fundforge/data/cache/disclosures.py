"""Public reports are dated disclosures. Never reconstruct a period by joining providers."""

from datetime import datetime, timezone

from sqlalchemy.dialects.sqlite import insert

from fundforge.core.json import _json_dumps, _json_loads
from fundforge.data.cleaning.series import day
from fundforge.data.funds import fund_research
from fundforge.infrastructure.database.models import FundDisclosure


def store_report(db, code, report):
    if not report.get("success") or not report.get("report_date") or report.get("cached"):
        return
    existing = db.get(FundDisclosure, (code, report["report_date"], report["source"]))
    if existing:
        previous = _json_loads(existing.payload, {})
        if any(previous.get(k) and not report.get(k) for k in ("stock_codes", "bond_codes", "fund_codes")):
            # The mobile feed and historical tables may expose different asset classes.
            return
    payload = {
        k: v
        for k, v in report.items()
        if k not in ("failed_sources", "available_dates", "allocation_history")
    }
    statement = insert(FundDisclosure).values(
        fund_code=code,
        report_date=report["report_date"],
        source=report["source"],
        captured_at=datetime.now(timezone.utc).replace(tzinfo=None),
        payload=_json_dumps(payload),
    )
    db.execute(
        statement.on_conflict_do_update(
            index_elements=["fund_code", "report_date", "source"],
            set_={"captured_at": statement.excluded.captured_at, "payload": statement.excluded.payload},
            where=FundDisclosure.payload != statement.excluded.payload,
        )
    )


def cached_report(db, code, stamp="", source="auto"):
    query = db.query(FundDisclosure).filter_by(fund_code=code)
    if source != "auto":
        query = query.filter_by(source=source)
    if stamp:
        query = query.filter_by(report_date=stamp)
    row = query.order_by(FundDisclosure.report_date.desc(), FundDisclosure.captured_at.desc()).first()
    if not row:
        return None
    result = _json_loads(row.payload, {})
    if (
        result.get("success")
        and result.get("report_date") == row.report_date
        and result.get("source") == row.source
    ):
        return dict(result, cached=True, captured_at=row.captured_at.replace(tzinfo=timezone.utc).isoformat())


def load_holdings(db, code, report_date, source):
    code = fund_research.fund_code(code)
    result = fund_research.holdings(code, report_date, source)
    if result["success"]:
        store_report(db, code, result)
        result["cached"] = False
    elif report_date:
        # An undated online query must never advertise an old report as the latest one.
        cached = cached_report(db, code, day(report_date), source)
        if cached:
            result = dict(cached, failed_sources=result["failed_sources"])
    return result
