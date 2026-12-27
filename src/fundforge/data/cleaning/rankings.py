from fundforge.data.cleaning.series import day

CATEGORIES = frozenset(("all", "gp", "hh", "zq", "zs", "qdii", "lof", "fof"))
PERIODS = frozenset(("1m", "3m", "6m", "1y", "2y", "3y", "ytd", "since"))

FIELDS = (
    "return1w",
    "return1m",
    "return3m",
    "return6m",
    "return1y",
    "return2y",
    "return3y",
    "ytd",
    "sinceInception",
)


def _nav_date(value):
    try:
        return day(value)
    except ValueError:
        return None
