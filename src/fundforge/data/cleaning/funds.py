from fundforge.data.cleaning.series import number
from fundforge.data.cleaning.symbols import get_exchange


def percent(raw):
    return number(str(raw).strip().rstrip("%"))


def stock_market(code):
    if len(code) == 5 and code.isdigit():
        return "港交所"
    return {"sh": "上交所", "sz": "深交所", "bj": "北交所"}.get(get_exchange(code))


def portfolio(stocks, bonds, funds, report_date, source):
    known = [row["ratio"] for row in stocks[:10] if row["ratio"] is not None]
    return dict(
        stock_codes=stocks,
        stock_codes_new=stocks,
        bond_codes=bonds,
        bond_codes_new=bonds,
        fund_codes=funds,
        report_date=report_date,
        source=source,
        top10_stock_pct=round(sum(known), 4) if known and len(known) == len(stocks[:10]) else None,
    )
