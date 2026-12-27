from fundforge.data.cleaning.series import number
from fundforge.data.providers.akshare.runtime import run_js_provider


def fetch_holdings(stamp, scope, limit):
    def fetch():
        import akshare as ak

        fn = ak.fund_report_stock_cninfo if scope == "stock" else ak.fund_report_industry_allocation_cninfo
        return run_js_provider(fn, date=stamp.replace("-", "")).to_dict("records")

    def normalize(records):
        items = []
        for r in records:
            if str(r.get("报告期")) != stamp or not number(r.get("基金覆盖家数")):
                continue
            row = dict(report_date=stamp, fund_count=int(r["基金覆盖家数"]))
            if scope == "stock":
                row.update(
                    code=str(r["股票代码"]).zfill(6),
                    name=r["股票简称"],
                    shares=number(r.get("持股总数")),
                    market_value_10k_cny=number(r.get("持股总市值")),
                )
            else:
                row.update(
                    code=r["行业编码"],
                    name=r["证监会行业名称"],
                    weight_pct=number(r.get("占净资产比例")),
                    size_100m_cny=number(r.get("行业规模")),
                )
            items.append(row)
        return sorted(items, key=lambda row: -row["fund_count"])[:limit]

    return normalize(fetch())
