"""商务数据中心，社会融资规模增量（亿元）。"""

import requests

from fundforge.data.cleaning.series import day, number


def financing():
    response = requests.post("https://data.mofcom.gov.cn/datamofcom/front/gnmy/shrzgmQuery", timeout=(2, 6))
    response.raise_for_status()
    return {day(str(r["date"]) + "01")[:7]: number(r["tiosfs"]) for r in response.json()}
