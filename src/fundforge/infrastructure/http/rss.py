"""Shared RSS 2.0 transport for publisher feeds."""

from datetime import UTC
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from xml.etree import ElementTree

from curl_cffi import requests


def headlines(url, source):
    response = requests.get(url, impersonate="chrome", timeout=6)
    response.raise_for_status()
    result = []
    for item in ElementTree.fromstring(response.content).findall("./channel/item")[:40]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
            if not title or urlsplit(link).scheme not in {"https", "http"} or not published.tzinfo:
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        result.append(
            {
                "title": title,
                "link": link,
                "source": source,
                "published": published.astimezone(UTC).isoformat(),
            }
        )
    return result
