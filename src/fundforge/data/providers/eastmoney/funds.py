import json
import re
from typing import Any, Dict, Union

import requests

from fundforge.core.settings import FUND_LIST_CACHE

from .cleaner import FundDataCleaner


class FundAPI:
    def __init__(self):
        self.headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
        self.cleaner = FundDataCleaner()
        self._fund_type_cache = None  # 基金类型缓存

    def _load_fund_type_cache(self):
        """加载基金类型缓存"""
        if self._fund_type_cache is not None:
            return self._fund_type_cache

        try:
            if FUND_LIST_CACHE.exists():
                with FUND_LIST_CACHE.open(encoding='utf-8') as f:
                    data = json.load(f)
                    funds = data.get('funds', [])
                    # 构建 fund_code -> fund_type 的映射
                    self._fund_type_cache = {f.get('CODE'): f.get('TYPE') for f in funds if f.get('CODE')}
            else:
                self._fund_type_cache = {}
        except Exception as e:
            print(f"Error loading fund type cache: {e}")
            self._fund_type_cache = {}

        return self._fund_type_cache

    def get_fund_data(self, fund_code: str) -> Union[Dict[str, Any], None]:
        """
        获取单只基金的完整清洗后数据。
        包括基本信息、业绩、持仓、净值走势等。
        """
        raw_data = self._fetch_raw_data(fund_code)
        if not raw_data:
            return None

        # 从本地缓存获取基金类型
        fund_type_cache = self._load_fund_type_cache()
        fund_type = fund_type_cache.get(fund_code, '')
        if fund_type:
            raw_data['fund_type_from_cache'] = fund_type

        # 使用 cleaner 清洗数据
        try:
            return self.cleaner.clean_all_data(raw_data)
        except Exception as e:
            print(f"Error cleaning data for {fund_code}: {e}")
            return None

    def _parse_js_value(self, js_content: str, start_pos: int) -> tuple:
        """
        从指定位置解析 JS 值（数组、对象、字符串、数字等）
        返回 (解析后的值, 结束位置)
        """
        pos = start_pos
        while pos < len(js_content) and js_content[pos] in ' \t\n\r':
            pos += 1

        if pos >= len(js_content):
            return None, pos

        char = js_content[pos]

        # 数组
        if char == '[':
            depth = 1
            end_pos = pos + 1
            while end_pos < len(js_content) and depth > 0:
                c = js_content[end_pos]
                if c == '[':
                    depth += 1
                elif c == ']':
                    depth -= 1
                elif c == '"' or c == "'":
                    # 跳过字符串内容
                    quote = c
                    end_pos += 1
                    while end_pos < len(js_content):
                        if js_content[end_pos] == quote and js_content[end_pos - 1] != '\\':
                            break
                        end_pos += 1
                end_pos += 1
            return js_content[pos:end_pos], end_pos

        # 对象
        elif char == '{':
            depth = 1
            end_pos = pos + 1
            while end_pos < len(js_content) and depth > 0:
                c = js_content[end_pos]
                if c == '{':
                    depth += 1
                elif c == '}':
                    depth -= 1
                elif c == '"' or c == "'":
                    quote = c
                    end_pos += 1
                    while end_pos < len(js_content):
                        if js_content[end_pos] == quote and js_content[end_pos - 1] != '\\':
                            break
                        end_pos += 1
                end_pos += 1
            return js_content[pos:end_pos], end_pos

        # 字符串
        elif char == '"' or char == "'":
            quote = char
            end_pos = pos + 1
            while end_pos < len(js_content):
                if js_content[end_pos] == quote and js_content[end_pos - 1] != '\\':
                    end_pos += 1
                    break
                end_pos += 1
            return js_content[pos:end_pos], end_pos

        # 其他（数字、布尔值等）- 读取到分号
        else:
            end_pos = pos
            while end_pos < len(js_content) and js_content[end_pos] != ';':
                end_pos += 1
            return js_content[pos:end_pos].strip(), end_pos

    def _fetch_raw_data(self, fund_code: str) -> Union[Dict[str, Any], None]:
        """
        获取原始基金数据（字典形式），包含所有JS变量。
        """
        data = {}

        # 1. 抓取 pingzhongdata 详细数据
        url = f"https://fund.eastmoney.com/pingzhongdata/{fund_code}.js"
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code == 200:
                js_content = response.text

                # 查找所有 var xxx = 声明
                var_pattern = re.compile(r'var\s+(\w+)\s*=\s*')
                for match in var_pattern.finditer(js_content):
                    var_name = match.group(1)
                    value_start = match.end()

                    # 解析值
                    raw_value, _ = self._parse_js_value(js_content, value_start)

                    if raw_value:
                        try:
                            # 尝试 JSON 解析
                            if raw_value.startswith('[') or raw_value.startswith('{'):
                                # JS 中可能使用单引号，需要转换为双引号才能解析 JSON
                                json_value = raw_value.replace("'", '"')
                                data[var_name] = json.loads(json_value)
                            elif raw_value.startswith('"') and raw_value.endswith('"'):
                                data[var_name] = raw_value[1:-1]
                            elif raw_value.startswith("'") and raw_value.endswith("'"):
                                data[var_name] = raw_value[1:-1]
                            else:
                                data[var_name] = raw_value
                        except json.JSONDecodeError:
                            # 如果 JSON 解析失败，保留原始字符串
                            data[var_name] = raw_value

        except Exception as e:
            print(f"Error fetching detail for {fund_code}: {e}")
            return None

        # 2. 抓取实时估值数据 (可选，用于补充实时信息)
        try:
            real_time_url = f"http://fundgz.1234567.com.cn/js/{fund_code}.js"
            response = requests.get(real_time_url, headers=self.headers, timeout=3)
            if response.status_code == 200:
                match = re.search(r"jsonpgz\((.*?)\);", response.text)
                if match:
                    rt_data = json.loads(match.group(1))
                    if rt_data:
                        # 这里的 key 可能和 pingzhongdata 不一样，如果需要合并，要注意 key 冲突
                        # 暂时作为一个子字段，或者直接合并
                        data.update(rt_data)
        except Exception:
            pass  # 实时数据获取失败不影响整体

        if not data:
            return None

        # 确保 fS_code 存在
        if 'fS_code' not in data:
            data['fS_code'] = fund_code

        return data


fund_api = FundAPI()
