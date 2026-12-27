from fundforge.data.cleaning.symbols import SHANGHAI, _clean, get_exchange

EASTMONEY_SH = "1"  # 东方财富市场编码：上交所
EASTMONEY_SZ = "0"  # 东方财富市场编码：深交所


def to_eastmoney_secid(code: str) -> str:
    """
    纯数字代码 → 东方财富 secid 格式

    Examples:
        600519 → 1.600519
        000858 → 0.000858
        300750 → 0.300750
        688981 → 1.688981
        430047 → 0.430047
    """
    c = _clean(code)
    # 纯数字
    if c.isdigit() and len(c) >= 6:
        exchange = get_exchange(c)
        market = EASTMONEY_SH if exchange == SHANGHAI else EASTMONEY_SZ
        return f"{market}.{c}"

    # 已有 1./0./90. 前缀
    if "." in c:
        return c

    return c
