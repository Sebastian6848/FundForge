import json
import zlib
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fundforge.core.errors import ServiceError
from fundforge.infrastructure.database.models import FundDetailSnapshot

RETENTION = timedelta(hours=24)


def save_snapshot(db, code, detail):
    now = datetime.now(timezone.utc)
    snapshot_id = uuid4().hex
    source = detail["_data_source"]
    detail["_snapshot"] = {
        "id": snapshot_id,
        "provider": source.get("used", source["mode"]),
        "captured_at": now.isoformat(),
        "nav_as_of": (detail.get("realtime_estimate") or {}).get("net_worth_date"),
    }
    db.query(FundDetailSnapshot).filter(FundDetailSnapshot.created_at < now - RETENTION).delete(
        synchronize_session=False
    )
    db.add(
        FundDetailSnapshot(
            id=snapshot_id,
            fund_code=code,
            created_at=now,
            payload=zlib.compress(json.dumps(detail, ensure_ascii=False).encode()),
        )
    )
    db.commit()
    return detail


def read_snapshot(db, code, snapshot_id):
    snapshot = (
        db.query(FundDetailSnapshot)
        .filter(
            FundDetailSnapshot.id == snapshot_id,
            FundDetailSnapshot.fund_code == code,
            FundDetailSnapshot.created_at >= datetime.now(timezone.utc) - RETENTION,
        )
        .first()
    )
    if not snapshot:
        raise ServiceError({"error": "基金快照已失效或不匹配，请刷新基金详情"}, 409)
    return json.loads(zlib.decompress(snapshot.payload))


def latest_report(db, code, mode):
    """Keep the original capture time and expiry when serving an offline report."""
    snapshots = (
        db.query(FundDetailSnapshot)
        .filter(
            FundDetailSnapshot.fund_code == code,
            FundDetailSnapshot.created_at >= datetime.now(timezone.utc) - RETENTION,
        )
        .order_by(FundDetailSnapshot.created_at.desc())
        .yield_per(1)
    )
    for snapshot in snapshots:
        detail = json.loads(zlib.decompress(snapshot.payload))
        if detail.get("_data_source", {}).get("mode") == mode:
            return detail
    return None
