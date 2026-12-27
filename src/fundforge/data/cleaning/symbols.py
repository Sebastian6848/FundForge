"""Normalize exchange prefixes for mainland stock codes."""

from typing import Optional

# ── 交易所常量 ────────────────────────────────────────────────

SHANGHAI = "sh"
SHENZHEN = "sz"
BEIJING = "bj"


def _clean(code: str) -> str:
    """去除空格并统一为大写"""
    return str(code or "").strip().upper()


# ── 交易所判定 ────────────────────────────────────────────────


def get_exchange(code: str) -> Optional[str]:
    """根据纯数字代码判定交易所"""
    c = _clean(code)
    if not c.isdigit() or len(c) < 6:
        return None
    if c.startswith(("60", "68", "5")):
        return SHANGHAI
    if c.startswith(("00", "30", "15", "16")):
        return SHENZHEN
    if c.startswith(("4", "8")) or c.startswith("920"):
        return BEIJING
    return None


# ── sz/sh/bj 格式 ─────────────────────────────────────────────


def to_exchange_code(code: str) -> str:
    """
    纯数字代码 → 交易所前缀格式

    Examples:
        600519 → sh600519
        000858 → sz000858
        300750 → sz300750
        688981 → sh688981
        430047 → bj430047
    """
    c = _clean(code)
    # 已有前缀 → 直接返回
    if c.startswith(("SH", "SZ", "BJ")):
        return c.lower()
    # 东方财富板块格式
    if c.startswith("BK"):
        return c

    exchange = get_exchange(c)
    if not exchange:
        return c.lower()
    return f"{exchange}{c.lower()}"


def listed_board(code: str) -> str | None:
    """Return the board for a canonical mainland stock symbol."""
    if code.startswith("sz30"):
        return "创业板"
    if code.startswith(("sh688", "sh689")):
        return "科创板"
    if code.startswith("bj"):
        return "北交所"
    if code.startswith("sz00"):
        return "深市主板"
    if code.startswith("sh60"):
        return "沪市主板"
    return None
