"""Shared writes for research and comparison. The caller owns the transaction."""

from datetime import datetime

from fundforge.core.json import _json_dumps, _json_loads
from fundforge.data.cache.disclosures import store_report
from fundforge.data.cleaning.series import number
from fundforge.infrastructure.database.models import FundBasicInfo, FundExtraData, FundTrend

TREND_FIELDS = (
    "net_worth_trend",
    "accumulated_net_worth",
    "position_trend",
    "total_return_trend",
    "ranking_trend",
    "ranking_percentage",
    "scale_fluctuation",
)
EXTRA_FIELDS = (
    "holder_structure",
    "asset_allocation",
    "performance_evaluation",
    "fund_managers",
    "subscription_redemption",
    "same_type_funds",
)


def save_basic(db, code, info, performance, record):
    if record is None:
        record = FundBasicInfo(fund_code=code, fund_name=code)
        db.add(record)
    basic = _json_loads(record.basic_json, {})
    basic.update({k: v for k, v in info.items() if v not in (None, "", "--", "-")})
    basic["fund_code"] = code
    if basic.get("fund_name") == code and record.fund_name:
        basic["fund_name"] = record.fund_name
    for key in (
        "fund_name",
        "fund_type",
        "original_rate",
        "current_rate",
        "min_subscription_amount",
        "is_hb",
    ):
        if key in basic:
            setattr(record, key, basic[key])
    record.basic_json = _json_dumps(basic)
    # Period returns must stay together. Never splice numbers from different ranking universes.
    if any(number(value) is not None for value in performance.values()):
        record.performance_json = _json_dumps(performance)
        record.return_1y = number(performance.get("1_year_return"))
    record.updated_time = datetime.now()


def save_sections(db, code, data):
    if db.get_bind().dialect.name == "sqlite":
        # Serialize competing first writes before reading the dependent section rows.
        from sqlalchemy.dialects.sqlite import insert

        db.execute(
            insert(FundBasicInfo).values(fund_code=code, fund_name=code)
            .on_conflict_do_nothing(index_elements=["fund_code"])
        )
    record = db.query(FundBasicInfo).filter_by(fund_code=code).first()
    save_basic(db, code, data.get("basic_info") or {}, data.get("performance") or {}, record)
    store_report(db, code, data.get("portfolio") or {})
    for model, keys in ((FundTrend, TREND_FIELDS), (FundExtraData, EXTRA_FIELDS)):
        record = db.query(model).filter_by(fund_code=code).first()
        for key in keys:
            section = data.get(key)
            if not section or (
                isinstance(section, dict) and (section.get("missing") or not any(section.values()))
            ):
                continue
            if record is None:
                record = model(fund_code=code)
                db.add(record)
            setattr(record, key + "_json", _json_dumps(section))
            # Identical JSON does not trigger SQLAlchemy onupdate.
            if key == "net_worth_trend" or model is FundExtraData:
                record.updated_time = datetime.now()
