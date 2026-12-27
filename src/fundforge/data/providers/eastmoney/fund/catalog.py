import json
import re

import requests


def fetch():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://fund.eastmoney.com/",
    }
    # 天天基金全部基金列表API
    url = "https://fund.eastmoney.com/js/fundcode_search.js"
    response = requests.get(url, headers=headers, timeout=30)

    if response.status_code != 200:
        return {"success": False, "error": f"API请求失败: {response.status_code}"}

    content = response.text

    # 解析 JS 格式: var r = [["000001","HXCZHH","华夏成长混合","混合型-偏股","HUAXIACHENGZHANGHUNHE"],...]
    match = re.search(r"var\s+r\s*=\s*(\[[\s\S]*?\]);", content)
    if not match:
        return {"success": False, "error": "无法解析API返回数据"}

    raw_list = json.loads(match.group(1))

    # 转换为标准格式
    funds = []
    for item in raw_list:
        if len(item) >= 5:
            fund = {
                "CODE": item[0],  # 基金代码
                "SHORTNAME": item[1],  # 基金简称拼音
                "NAME": item[2],  # 基金名称
                "TYPE": item[3],  # 基金类型
                "PINYIN": item[4],  # 全拼
            }
            funds.append(fund)

    return {"success": True, "funds": funds}
