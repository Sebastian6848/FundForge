"""Official CSRC fund filings and recent daily disclosures, scoped to the requested share class."""

import json
import re

from bs4 import BeautifulSoup

from fundforge.data.cache import http
from fundforge.data.cleaning.funds import percent
from fundforge.data.cleaning.series import day, number

BASE = "https://eid.csrc.gov.cn/fund/disclose/"


def _rows(table):
    for tr in table.find_all("tr"):
        yield [td.get_text(strip=True) for td in tr.find_all(["td", "th"], recursive=False)]


def _daily(table):
    if not table:
        return []
    rows = _rows(table)
    header = next(rows, [])
    observations = {}
    for cells in rows:
        fields = dict(zip(header, cells))
        try:
            stamp = day(fields.get("估值日期"))
        except ValueError:
            continue
        if "每万份基金已实现收益" in fields:
            income = number(fields["每万份基金已实现收益"])
            if income is not None:
                observations[stamp] = dict(
                    date=stamp,
                    income_per_10k=income,
                    annualized_7d_pct=percent(fields.get("7日年化收益率")),
                )
        else:
            unit = number(fields.get("单位净值"))
            if unit and unit > 0:
                observations[stamp] = dict(
                    date=stamp, net_worth=unit, cumulative_nav=number(fields.get("累计净值"))
                )
    return [observations[d] for d in sorted(observations)]


def _documents(soup):
    documents = {}
    for link in soup.select("a[href]"):
        match = re.fullmatch(
            r"(?:\.\./disclose/|/fund/disclose/)?instance_show_pdf_id\.do\?instanceid=([0-9]+)", link["href"]
        )
        tr = link.find_parent("tr")
        if not match or not tr:
            continue
        title = "".join(link.get_text(strip=True).split())
        try:
            stamp = day(tr.find_all("td", recursive=False)[-1].get_text(strip=True))
        except (IndexError, ValueError):
            continue
        if not title:
            continue
        kind = next(
            (
                label
                for label in (
                    "季度报告",
                    "中期报告",
                    "年度报告",
                    "招募说明书",
                    "产品资料概要",
                    "基金合同",
                    "托管协议",
                )
                if label in title
            ),
            "其他公告",
        )
        documents[match[1]] = dict(
            title=title, date=stamp, kind=kind, url=BASE + "instance_show_pdf_id.do?instanceid=" + match[1]
        )
    return sorted(documents.values(), key=lambda r: r["date"], reverse=True)


def report(code):
    lookup = json.loads(
        http.get(BASE + "validate_fund.do?cFundCode=" + code, ttl=86400, referer=BASE + "index.html")
    )
    fund_id = str(lookup.get("fundId"))
    if lookup.get("isSuccess") is not True or not re.fullmatch("[0-9]+", fund_id):
        raise ValueError("Unknown CSRC fund")
    url = BASE + "fund_detail_search.do?cFundCode=" + fund_id
    soup = BeautifulSoup(http.get(url, ttl=1800, referer=BASE + "index.html"), "html.parser")
    parent = soup.select_one("#sp_fundCode")
    if not parent or not re.fullmatch("[0-9]{6}", parent.get_text(strip=True)):
        raise ValueError("No CSRC parent fund")
    primary = parent.get_text(strip=True)
    fields = {}
    for cells in _rows(parent.find_parent("table")):
        fields.update(zip(cells[::2], cells[1::2]))
    # A parent page may contain many classes, and the primary table can be empty.
    selected = generic = None
    name = None
    for link in soup.select('a[href*="list_net_"]'):
        heading = link.find_parent("tr").find("td").get_text(strip=True)
        if heading == "净值日报" and code == primary:
            generic = link.find_next("table")
        if heading.startswith("净值日报") and heading.endswith("(" + code + ")"):
            selected = link.find_next("table")
            name = heading[4:-8].strip()
            break
    if code != primary and selected is None:
        raise ValueError("Mismatched CSRC share class")
    daily = _daily(selected if selected is not None else generic)
    info = dict(
        fund_code=code,
        fund_name=name or fields["基金名称"],
        full_name=fields["基金名称"],
        fund_type=fields.get("基金类别"),
        company=fields.get("基金管理人"),
        custodian=fields.get("基金托管人"),
        inception_date=fields.get("基金合同生效日期") if code == primary else None,
        is_hb="货币" in fields.get("基金类别", "") or bool(daily and "income_per_10k" in daily[0]),
    )
    return dict(
        source="csrc",
        url=url,
        primary_code=primary,
        basic_info=info,
        operation=fields.get("基金运作方式"),
        contract_date=fields.get("基金合同生效日期"),
        recent=daily,
        documents=_documents(soup),
    )
