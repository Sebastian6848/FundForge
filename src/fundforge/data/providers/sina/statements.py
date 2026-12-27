from decimal import Decimal

from fundforge.data.cleaning.equity import BALANCE, CASH, INCOME, date_text, dividend, mapped, statement
from fundforge.data.cleaning.series import number

SINA = {
    INCOME: "营业总收入|营业成本||营业利润|利润总额|所得税费用|归属于母公司所有者的净利润|基本每股收益|稀释每股收益||研发费用",
    BALANCE: "资产总计|负债合计|归属于母公司股东权益合计|流动资产合计|流动负债合计|货币资金|存货|应收账款|长期借款|",
    CASH: "经营活动产生的现金流量净额|投资活动产生的现金流量净额|筹资活动产生的现金流量净额|购建固定资产、无形资产和其他长期资产所支付的现金|||现金及现金等价物净增加额",
}
TITLES = {INCOME: "利润表", BALANCE: "资产负债表", CASH: "现金流量表"}


def sina_statements(code, period, sections):
    import akshare as ak

    rows = []
    for section in sections:
        frame = ak.stock_financial_report_sina(symbol=code, indicator=TITLES[section])
        for r in frame.to_dict("records"):
            stamp = date_text(r.get("报告日"))
            if not stamp or (period == "annual" and not stamp.endswith("-12-31")):
                continue
            rows.append(
                statement(section, stamp, r.get("币种"), mapped(section, r, SINA[section]), r.get("公告日期"))
            )
    return rows


def cn_dividends(code):
    import akshare as ak

    frame = ak.stock_history_dividend_detail(symbol=code[2:], indicator="分红")
    rows = []
    for r in frame.to_dict("records"):
        if r.get("进度") != "实施":
            continue
        amount = number(r.get("派息"))
        if amount and amount > 0:
            rows.append(
                dividend(
                    r.get("除权除息日"),
                    Decimal(str(amount)) / 10,
                    "CNY",
                    r.get("派息日"),
                    r.get("股权登记日"),
                    r.get("公告日期"),
                )
            )
    return rows
