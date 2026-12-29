from fundforge.core.fund_codes import normalize_fund_code
from fundforge.data.cleaning.series import number as _to_float


def etf_quotes(limit=500):
    import akshare as ak

    frame = ak.fund_etf_category_sina(symbol="ETF基金")
    source = "akshare.sina"
    for _, r in frame.head(limit).iterrows():
        yield dict(
            fund_code=normalize_fund_code(str(r["代码"])[-6:]),
            fund_name=r["名称"],
            latest_price=_to_float(r["最新价"]),
            change_amount=_to_float(r["涨跌额"]),
            change_percent=_to_float(r["涨跌幅"]),
            volume=_to_float(float(r["成交量"]) / 100),
            amount=_to_float(r["成交额"]),
            source=source,
            fields=list(frame.columns),
            iopv=None,
            discount_rate=None,
            turnover_rate=None,
            fund_share=None,
            market_value=None,
            trade_time=None,
        )
