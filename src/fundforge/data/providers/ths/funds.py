"""Tonghuashun fund disclosures, NAV and peer comparisons."""

import json
import re
from collections import defaultdict

from bs4 import BeautifulSoup

from fundforge.data.cache.http import get
from fundforge.data.cleaning.funds import percent, portfolio, stock_market
from fundforge.data.cleaning.series import day, number, series

BASE = "https://fund.10jqka.com.cn"
PERIODS = {
    "week": "1_week_return",
    "month": "1_month_return",
    "tmonth": "3_month_return",
    "hyear": "6_month_return",
    "year": "1_year_return",
    "twoyear": "2_year_return",
    "tyear": "3_year_return",
    "fyear": "5_year_return",
    "nowyear": "ytd_return",
    "now": "since_inception_return",
}


def _page(code, path):
    text = get(f"{BASE}/{code}/{path}", ttl=1800)
    if not re.search(rf"""\bfundCode\s*=\s*['"]{code}['"]""", text):
        raise ValueError("Unexpected fund identity")
    return text


def _variable(text, name):
    match = re.search(rf"\bvar\s+{name}\s*=\s*", text)
    return json.JSONDecoder().raw_decode(text, match.end())[0] if match else {}


def profile(code):
    soup = BeautifulSoup(_page(code, "interduce.html"), "html.parser")
    fields = {}
    for li in soup.select("ul.g-dialog li"):
        key, value = li.select_one(".key"), li.select_one(".value")
        if key and value:
            fields[key.get_text(strip=True)] = value.get_text(strip=True)
    if fields.get("基金代码") != code or not fields.get("基金简称"):
        raise ValueError("Missing fund profile")
    info = {
        "fund_code": code,
        "fund_name": fields["基金简称"],
        "fund_type": fields.get("投资类型"),
        "full_name": fields.get("基金全称"),
        "inception_date": fields.get("成立日期"),
        "company": fields.get("基金管理人"),
        "custodian": fields.get("基金托管人"),
        "benchmark": fields.get("业绩比较基准"),
        "share_size": fields.get("份额规模"),
        "min_subscription_amount": number(fields.get("首次最低金额（元）")),
        "is_hb": "货币" in (fields.get("投资类型") or ""),
    }
    fees = {
        name: percent(fields.get(label))
        for name, label in [
            ("management", "管理费"),
            ("custody", "托管费"),
            ("subscription_max", "最高申购费"),
            ("redemption_max", "最高赎回费"),
            ("sales_service", "销售服务费"),
        ]
    }
    investment = {}
    for block in soup.select(".o-title"):
        title = block.get_text(strip=True)
        article = block.find_next_sibling()
        if (
            title in ("投资理念", "投资范围", "投资策略", "风险收益特征")
            and article
            and "g-article" in article.get("class", [])
        ):
            investment[title] = article.get_text("\n", strip=True)
    managers = [
        {"name": name}
        for name in re.split(r"[,、，\s]+", fields.get("基金经理", ""))
        if name and name != "--"
    ]
    return dict(basic_info=info, fees_pct=fees, investment=investment, fund_managers=managers)


def overview(code):
    text = _page(code, "")
    holder = _variable(text, "ownerconstr")
    dates = sorted(holder) if isinstance(holder, dict) else []
    structure = dict(
        categories=dates,
        series=[
            dict(name=name, data=[number(holder[d][i]) for d in dates])
            for i, name in enumerate(["机构持有比例", "个人持有比例"])
        ],
    )
    notices = []
    soup = BeautifulSoup(text, "html.parser")
    for link in soup.select('p.line a[href*="notice.10jqka.com.cn/"]'):
        url = link["href"].replace("http://", "https://")
        stamp = link.parent.select_one(".date")
        if stamp and re.fullmatch(r"https://notice\.10jqka\.com\.cn/api/pdf/[\w.-]+\.pdf", url):
            notices.append(dict(title=link.get_text(strip=True), date=stamp.get_text(strip=True), url=url))
    return dict(announcements=notices, holder_structure=structure)


def nav_rows(code, kind="dwjz"):
    text = get(f"{BASE}/{code}/json/json{kind}.json")
    rows = _variable(text, kind + "_" + code)
    return [dict(date=d, nav=n) for d, n in rows] if isinstance(rows, list) else []


def accumulated(code):
    return [
        dict(date=r["date"], position_percentage=r["net_worth"])
        for r in series(nav_rows(code, "ljjz"), nav=True)
    ]


def _period(data, key, period):
    value = number((data.get(key + "FqNetRate") or {}).get(period))
    peer = number((data.get(key + "CommonTypeAvgRate") or {}).get(period))
    ranks = data.get(key + "CommonTypeRank" + ("Info" if key == "quarter" else "")) or {}
    row = ranks.get(period) or []
    rank, total = (number(row[0]), number(row[1])) if len(row) >= 2 else (None, None)
    if not rank or not total or not 1 <= rank <= total:
        rank = total = None
    return dict(
        return_pct=value,
        peer_avg_pct=peer,
        rank=int(rank) if rank else None,
        total=int(total) if total else None,
    )


def performance(code):
    raw = json.loads(get(f"{BASE}/ifindRank/quarter_year_{code}.json"))
    result = {"trailing": {name: _period(raw, "now", key) for key, name in PERIODS.items()}}
    for key in ("quarter", "year"):
        result[key] = {
            d: _period(raw, key, d) for d in sorted(raw.get(key + "FqNetRate") or {}, reverse=True)
        }
    if not any(r["return_pct"] is not None or r["rank"] for r in result["trailing"].values()):
        raise ValueError("Empty peer report")
    return result


def _quarters(data):
    if isinstance(data, dict):
        for year in data.values():
            if isinstance(year, dict):
                yield from year.values()


def _holding(row, kind):
    fof = kind == "fund"
    code = str(row.get("zcCode" if fof else kind + "code") or "").strip()
    if not code:
        return None
    return dict(
        code=code,
        name=row.get("zcName" if fof else kind + "name"),
        market=stock_market(code) if kind == "stock" else None,
        ratio=percent(row.get("ccRate" if fof else "ratio")),
        quantity_10k=number(row.get("hold")),
        market_value_10k_cny=number(row.get("totalPrice" if fof else "mv")),
        change_pct_points=number(row.get("changeRage" if fof else "zjzbbd")),
    )


def disclosures(code):
    text = _page(code, "portfolioindex.html")
    reports = defaultdict(lambda: dict(stock=[], bond=[], fund=[], industry=[]))
    for variable, kind in [
        ("stockList", "stock"),
        ("bondList", "bond"),
        ("zcFundList", "fund"),
        ("industry", "industry"),
    ]:
        for items in _quarters(_variable(text, variable)):
            if not isinstance(items, list):
                continue
            for row in items:
                try:
                    stamp = day(row.get("date") or row.get("enddate"))
                except ValueError:
                    continue
                if kind == "industry":
                    item = dict(
                        name=row.get("hytype"), ratio=percent(row.get("ratio")), code=row.get("hycode")
                    )
                else:
                    item = _holding(row, kind)
                if item:
                    reports[stamp][kind].append(item)
    for row in _quarters(_variable(text, "fundconfig")):
        if isinstance(row, dict) and row.get("date"):
            reports[day(row["date"])]["allocation"] = dict(
                stock_pct=number(row.get("gpzjb")),
                bond_pct=number(row.get("zqzjb")),
                cash_pct=number(row.get("xjzjb")),
                other_pct=number(row.get("qtzjb")),
                net_assets_100m_cny=number(row.get("jzc")),
            )
    return dict(sorted(reports.items(), reverse=True))


def holdings(code, report_date=""):
    reports = disclosures(code)
    dates = [d for d, r in reports.items() if r["stock"] or r["bond"] or r["fund"]]
    date = report_date or next(iter(dates), "")
    if date not in reports:
        return {}
    row = reports[date]
    result = portfolio(row["stock"], row["bond"], row["fund"], date, "ths")
    result.update(
        industry_weights=row["industry"],
        allocation=row.get("allocation", {}),
        available_dates=dates,
        allocation_history=[
            dict(date=d, **r["allocation"]) for d, r in reports.items() if r.get("allocation")
        ],
    )
    return result
