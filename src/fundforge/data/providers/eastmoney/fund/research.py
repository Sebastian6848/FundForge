"""Fund archive tables, separate from the Eastmoney NAV script but the same upstream."""

import re
from datetime import date

from bs4 import BeautifulSoup

from fundforge.data.cache.http import get
from fundforge.data.cleaning.funds import percent
from fundforge.data.cleaning.series import day

TRAILING = {
    "近1周": "1_week_return",
    "近1月": "1_month_return",
    "近3月": "3_month_return",
    "近6月": "6_month_return",
    "近1年": "1_year_return",
    "近2年": "2_year_return",
    "近3年": "3_year_return",
    "今年来": "ytd_return",
    "近5年": "5_year_return",
    "成立来": "since_inception_return",
}


def _page(code, path):
    url = (
        f"https://fundf10.eastmoney.com/{path}_{code}.html"
        if path
        else f"https://fund.eastmoney.com/{code}.html"
    )
    soup = BeautifulSoup(get(url, ttl=1800), "html.parser")
    if not soup.title or code not in soup.title.get_text():
        raise ValueError("Mismatched archive")
    return soup


def profile(code):
    soup = _page(code, "jbgk")
    fields = {
        th.get_text(strip=True): th.find_next_sibling("td").get_text(strip=True)
        for th in soup.select("table.info th")
        if th.find_next_sibling("td")
    }
    if not fields.get("基金代码", "").startswith(code):
        raise ValueError("Incomplete profile")

    def fee(label):
        match = re.match(r"[\d.]+%", fields.get(label, ""))
        return percent(match[0]) if match else None

    inception = re.match(r"(\d+)年(\d+)月(\d+)日", fields.get("成立日期/规模", ""))
    info = dict(
        fund_code=code,
        fund_name=fields["基金简称"],
        full_name=fields.get("基金全称"),
        fund_type=fields.get("基金类型"),
        inception_date=date(*map(int, inception.groups())).isoformat() if inception else None,
        company=fields.get("基金管理人"),
        custodian=fields.get("基金托管人"),
        benchmark=fields.get("业绩比较基准"),
        share_size=fields.get("份额规模"),
        dividend_summary=fields.get("成立来分红"),
        tracking=fields.get("跟踪标的"),
        is_hb="货币" in fields.get("基金类型", ""),
    )
    fees = dict(
        management=fee("管理费率"),
        custody=fee("托管费率"),
        subscription_max=fee("最高申购费率"),
        redemption_max=fee("最高赎回费率"),
        sales_service=fee("销售服务费率"),
    )
    investment = {
        block.h4.get_text(strip=True): block.p.get_text("\n", strip=True)
        for block in soup.select(".boxitem")
        if block.h4 and block.p
    }
    return dict(
        basic_info=info,
        fees_pct=fees,
        investment=investment,
        fund_managers=[{"name": name} for name in re.split("[、,，]", fields.get("基金经理人", "")) if name],
    )


def actions(code):
    soup = _page(code, "fhsp")
    result = {"dividends": [], "splits": []}
    for table in soup.select("table.comm"):
        for tr in table.select("tr"):
            cells = [td.get_text(strip=True) for td in tr.select("td")]
            if len(cells) == 5:
                amount = re.search(r"每10份派现金([\d.]+)元", cells[3])
                if amount:
                    result["dividends"].append(
                        dict(
                            record_date=cells[1],
                            ex_date=cells[2],
                            cash_per_10=float(amount[1]),
                            payment_date=cells[4],
                        )
                    )
            elif len(cells) == 4 and "拆分折算日" in table.get_text():
                result["splits"].append(dict(date=cells[1], kind=cells[2], ratio=cells[3]))
    return result


def _period(label):
    if label in TRAILING:
        return "trailing", TRAILING[label]
    year = re.fullmatch(r"(\d{4})年度", label)
    if year:
        return "year", year[1] + "-12-31"
    quarter = re.fullmatch(r"(\d{2}|\d{4})年([1-4])季度", label)
    if quarter:
        return "quarter", "20" + quarter[1][-2:] + "-" + ["03-31", "06-30", "09-30", "12-31"][
            int(quarter[2]) - 1
        ]
    return None, None


def overview(code):
    soup = _page(code, "")
    report = {"trailing": {}, "year": {}, "quarter": {}}
    for table in soup.select("table.ui-table-hover"):
        rows = [[cell.get_text(strip=True) for cell in row.select("td,th")] for row in table.select("tr")]
        if not rows or not any(r and r[0] == "阶段涨幅" for r in rows):
            continue
        for i, label in enumerate(rows[0]):
            group, key = _period(label)
            if not group:
                continue
            item = dict(return_pct=None, peer_avg_pct=None, rank=None, total=None)
            for row in rows[1:]:
                if len(row) <= i:
                    continue
                if row[0] == "阶段涨幅":
                    item["return_pct"] = percent(row[i])
                elif row[0].startswith("同类平均"):
                    item["peer_avg_pct"] = percent(row[i])
                elif row[0].startswith("同类排名"):
                    match = re.fullmatch(r"(\d+)\s*[|/]\s*(\d+)", row[i])
                    if match and 0 < int(match[1]) <= int(match[2]):
                        item.update(rank=int(match[1]), total=int(match[2]))
            report[group][key] = item
    notices = []
    for link in soup.find_all(
        "a", href=re.compile(rf"^(?:https?:)?//fund\.eastmoney\.com/gonggao/{code},AN\d+\.html$")
    ):
        url = "https:" + link["href"].split(":", 1)[-1]
        match = re.search(r",AN(\d{8})", url)
        if match:
            notices.append(
                dict(title=link.get("title") or link.get_text(strip=True), url=url, date=day(match[1]))
            )
    return dict(peer_performance=report if report["trailing"] else None, announcements=notices)


def historical_holdings(code, stamp):
    """Read the requested period only. Do not silently substitute the mobile latest report."""
    from fundforge.data.cleaning.funds import portfolio, stock_market
    from fundforge.data.cleaning.series import number

    positions = {"jjcc": [], "zqcc": []}
    for kind, rows in positions.items():
        url = (
            "https://fundf10.eastmoney.com/FundArchivesDatas.aspx?"
            f"type={kind}&code={code}&topline=500&year={stamp[:4]}&month="
        )
        try:
            text = get(url, ttl=3600)
        except (OSError, ValueError):
            continue
        soup = BeautifulSoup(text, "html.parser")
        for block in soup.select(".boxitem"):
            date_cell = block.select_one("h4 .px12")
            if (
                not date_cell
                or date_cell.get_text(strip=True) != stamp
                or not block.select_one(f'h4 a[href$="/{code}.html"]')
            ):
                continue
            headers = [th.get_text(strip=True) for th in block.select("thead th")]
            for tr in block.select("tbody tr"):
                cells = [td.get_text(strip=True) for td in tr.select("td")]
                if len(cells) != len(headers) or len(cells) < 5 or not cells[1]:
                    continue
                fields = dict(zip(headers, cells))
                if "占净值比例" not in fields:
                    continue
                rows.append(
                    dict(
                        code=cells[1],
                        name=cells[2],
                        ratio=percent(fields["占净值比例"]),
                        market=stock_market(cells[1]) if kind == "jjcc" else None,
                        quantity_10k=number(fields.get("持股数（万股）", "").replace(",", "")),
                        market_value_10k_cny=number(fields.get("持仓市值（万元）", "").replace(",", "")),
                    )
                )
    return portfolio(positions["jjcc"], positions["zqcc"], [], stamp, "eastmoney")


def _history_rows(code, kind, headers):
    if kind == "zcpz":
        soup = _page(code, kind)
    else:
        mode = "&mode=0" if kind == "gmbd" else ""
        body = get(
            f"https://fundf10.eastmoney.com/FundArchivesDatas.aspx?type={kind}{mode}&code={code}",
            referer=f"https://fundf10.eastmoney.com/{kind}_{code}.html",
            ttl=3600,
        )
        soup = BeautifulSoup(body, "html.parser")
    for table in soup.select("table.comm"):
        if [th.get_text(strip=True) for th in table.select("th")] != headers:
            continue
        records = {}
        for tr in table.select("tr"):
            cells = [td.get_text(strip=True).replace(",", "") for td in tr.select("td")]
            if len(cells) != len(headers):
                continue
            try:
                stamp = day(cells[0])
            except ValueError:
                continue
            values = [percent(cell) for cell in cells[1:]]
            if any(value is not None for value in values):
                records[stamp] = values
        return sorted(records.items())
    raise ValueError("Unexpected fund history columns")


def _chart(rows, names):
    return {
        "categories": [stamp for stamp, _ in rows],
        "series": [
            {"name": name, "data": [values[i] for _, values in rows]}
            for i, name in enumerate(names)
        ],
    }


def scale_history(code):
    rows = _history_rows(code, "gmbd", [
        "日期", "期间申购（亿份）", "期间赎回（亿份）", "期末总份额（亿份）",
        "期末净资产（亿元）", "净资产变动率",
    ])
    flows = [(stamp, v) for stamp, v in rows if v[0] is not None or v[1] is not None]
    assets = [(stamp, v) for stamp, v in rows if v[3] is not None]
    return {
        "subscription_redemption": _chart(flows, ["期间申购", "期间赎回", "总份额"]),
        "scale_fluctuation": {
            "categories": [stamp for stamp, _ in assets],
            "series": [
                {"y": v[3], "mom": f"{v[4]:.2f}%" if v[4] is not None else None}
                for _, v in assets
            ],
        },
    }


def holder_history(code):
    names = ["机构持有比例", "个人持有比例", "内部持有比例"]
    rows = _history_rows(code, "cyrjg", ["公告日期", *names, "总份额（亿份）"])
    return _chart([(d, v) for d, v in rows if any(x is not None for x in v[:3])], names)


def allocation_history(code):
    names = ["股票占净比", "债券占净比", "现金占净比"]
    rows = _history_rows(code, "zcpz", ["报告期", *names, "净资产（亿元）"])
    chart = _chart(rows, [*names, "净资产"])
    for item in chart["series"]:
        line = item["name"] == "净资产"
        item.update(type="line" if line else None, yAxis=int(line))
    return chart
