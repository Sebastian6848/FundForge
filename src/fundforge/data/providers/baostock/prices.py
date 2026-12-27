import json
import subprocess
import sys


def bao_bars(code, period, adjust, start, end):
    proc = subprocess.run(
        [sys.executable, "-m", "fundforge.data.providers.baostock.worker", code, period, adjust, start, end],
        capture_output=True,
        text=True,
        check=True,
        timeout=12,
    )
    return json.loads(proc.stdout)
