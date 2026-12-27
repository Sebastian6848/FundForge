"""Isolate BaoStock's global socket and stdout from concurrent gateway calls."""

import json
import sys
from contextlib import redirect_stdout


def query(code, period, adjust, start, end):
    from datetime import date

    import baostock as bs

    if bs.login().error_code != "0":
        return []
    try:
        result = bs.query_history_k_data_plus(
            code[:2] + "." + code[2:],
            "date,open,high,low,close,volume,amount",
            start_date=start or "1990-01-01",
            end_date=end or date.today().isoformat(),
            frequency=period[0],
            adjustflag={"hfq": "1", "qfq": "2", "none": "3"}[adjust],
        )
        rows = []
        while result.error_code == "0" and result.next():
            rows.append(dict(zip(result.fields, result.get_row_data())))
        return rows if result.error_code == "0" else []
    finally:
        bs.logout()


if __name__ == "__main__":
    with redirect_stdout(sys.stderr):
        rows = query(*sys.argv[1:])
    print(json.dumps(rows))
