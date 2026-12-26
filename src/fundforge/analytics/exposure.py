import re


def _normalize_stock_code(code):
    text = str(code or '').strip()
    text = re.sub(r'^(sh|sz|hk)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\.(SH|SZ|HK)$', '', text, flags=re.IGNORECASE)
    if re.match(r'^[A-Za-z]{1,6}([.-][A-Za-z]{1,3})?$', text):
        return text.upper()
    return text if re.match(r'^\d{5,6}$', text) else text


def _is_us_stock_code(code):
    text = str(code or '').strip().upper()
    if not text or re.match(r'^\d{5,6}$', text):
        return False
    return bool(re.match(r'^[A-Z]{1,6}([.-][A-Z]{1,3})?$', text))


_EXCHANGE_SUFFIX_MAP = {
    '.NS': ('印度', 'IN'),  # 印度国家交易所
    '.BO': ('印度', 'IN'),  # 印度孟买交易所
    '.T': ('日本', 'JP'),  # 东京交易所
    '.DE': ('德国', 'DE'),  # 德国 Xetra
    '.PA': ('法国', 'FR'),  # 法国 Euronext
    '.L': ('英国', 'GB'),  # 伦敦交易所
    '.HK': ('香港', 'HK'),  # 港交所（冗余保护）
    '.MC': ('西班牙', 'ES'),  # 马德里
    '.MI': ('意大利', 'IT'),  # 米兰
    '.SW': ('瑞士', 'CH'),  # 瑞士
    '.AS': ('荷兰', 'NL'),  # 阿姆斯特丹
    '.BR': ('巴西', 'BR'),  # 巴西
    '.TO': ('加拿大', 'CA'),  # 多伦多
    '.V': ('加拿大', 'CA'),  # 多伦多创业板
    '.AX': ('澳大利亚', 'AU'),  # 澳大利亚
    '.KS': ('韩国', 'KR'),  # 韩国
    '.TW': ('台湾', 'TW'),  # 台湾
    '.SS': ('中国', 'CN'),  # 上海（A股）
    '.SZ': ('中国', 'CN'),  # 深圳（A股）
}


def _detect_market_from_code(code):
    """从股票代码后缀推断市场，返回 (市场中文名, 地区码) 或 None"""
    text = str(code or '').strip().upper()
    # 检查已知后缀
    for suffix, (name, region) in _EXCHANGE_SUFFIX_MAP.items():
        if text.endswith(suffix):
            return (name, region)
    # 纯字母、无后缀、不确定市场 → 不猜测，留给上层判断
    return None


def _market_hint_from_holdings(holdings, code):
    """从原始持仓数据中提取股票的市场信息作为兜底"""
    items = _portfolio_holding_items(holdings)
    for item in items:
        item_code = _normalize_stock_code(item.get('code', ''))
        if item_code != code:
            continue
        # 优先用持仓数据自带的 market/region 字段
        market = str(item.get('market') or item.get('region') or '').strip()
        name = str(item.get('name') or '').strip()
        # 常见中文市场名映射
        MARKET_NAME_MAP = {
            '印度': ('印度', 'IN'),
            '日本': ('日本', 'JP'),
            '德国': ('德国', 'DE'),
            '法国': ('法国', 'FR'),
            '英国': ('英国', 'GB'),
            '美国': ('美股', 'US'),
            '美股': ('美股', 'US'),
            '港股': ('港股', 'HK'),
            '香港': ('香港', 'HK'),
            '韩国': ('韩国', 'KR'),
            '台湾': ('台湾', 'TW'),
            '越南': ('越南', 'VN'),
            '新加坡': ('新加坡', 'SG'),
            '澳大利亚': ('澳洲', 'AU'),
        }
        for key, (industry, region) in MARKET_NAME_MAP.items():
            if key in market or key in name:
                return {
                    'industry': industry,
                    'region': region,
                    'name': name or code,
                    'source': 'holding_market_field',
                }
        # 从股票名称末尾的交易所后缀推断
        suffix_hint = _detect_market_from_code(name or item.get('original_code', code))
        if suffix_hint:
            return {
                'industry': suffix_hint[0],
                'region': suffix_hint[1],
                'name': name or code,
                'source': 'holding_name_suffix',
            }
    # 从代码自身推断
    hint = _detect_market_from_code(code)
    if hint:
        return {'industry': hint[0], 'region': hint[1], 'name': code, 'source': 'code_suffix_detect'}
    return {'industry': '海外', 'region': 'WW', 'name': code, 'source': 'unknown_ticker'}


def _is_a_share_stock_code(code):
    return bool(re.match(r'^\d{6}$', str(code or '').strip()))


def _safe_ratio(value):
    if value is None:
        return 0.0
    text = str(value).strip().replace('%', '')
    try:
        return float(text)
    except Exception:
        return 0.0


def _portfolio_holding_items(raw_holdings):
    if not isinstance(raw_holdings, list):
        return []

    if raw_holdings and isinstance(raw_holdings[0], dict):
        items = []
        for item in raw_holdings:
            code = _normalize_stock_code(item.get('code') or item.get('stock_code') or item.get('gpdm'))
            if not code:
                continue
            ratio_value = item.get('ratio') or item.get('position') or item.get('hold_ratio')
            items.append(
                {
                    **item,
                    'code': code,
                    'name': item.get('name') or item.get('stock_name') or item.get('gpmc') or '',
                    'ratio': _safe_ratio(ratio_value),
                    'ratio_available': ratio_value not in (None, '', '-', '--'),
                }
            )
        return items

    items = []
    for index in range(0, len(raw_holdings), 3):
        if index + 2 >= len(raw_holdings):
            break
        code = _normalize_stock_code(raw_holdings[index])
        if not code:
            continue
        ratio_value = raw_holdings[index + 2]
        items.append(
            {
                'code': code,
                'name': raw_holdings[index + 1],
                'ratio': _safe_ratio(ratio_value),
                'ratio_available': ratio_value not in (None, '', '-', '--'),
            }
        )
    return items


def _fund_name_or_type_text(portfolio: dict):
    if not isinstance(portfolio, dict):
        return ''
    parts = [
        portfolio.get('fund_name'),
        portfolio.get('name'),
        portfolio.get('fund_type'),
        portfolio.get('type'),
        portfolio.get('index_name'),
        portfolio.get('tracking_index'),
    ]
    return ' '.join(str(part) for part in parts if part)


FUND_TYPE_RULES = [
    ('货币型', ['货币', '现金', '货币市场']),
    ('债券型', ['债券', '纯债', '短债', '中短债', '可转债', '债券指数']),
]


BROAD_INDEX_KEYWORDS = [
    '沪深300',
    '中证500',
    '中证800',
    '中证1000',
    '中证2000',
    '上证50',
    '上证180',
    '深证100',
    '创业板指',
    '创业板50',
    '科创50',
    '科创100',
    'A500',
    'MSCI中国A50',
    '央企50',
    '宽基',
    '综合指数',
    '综指',
    'CSI 300',
    'CSI300',
    'CSI 500',
    'CSI500',
    'SSE 50',
]


ETF_FEEDER_KEYWORDS = [
    'ETF联接',
    'ETF连接',
    'ETF链接',
    '联接基金',
    '联接A',
    '联接C',
    'ETF FEEDER',
]


MARKET_TOPIC_RULES = [
    ('美股科技', ['纳斯达克', 'NASDAQ', '纳指']),
    ('美股', ['标普', 'S&P', 'SP500', 'S&P500', '道琼斯', 'DOW JONES', '美国', '美股']),
    ('港股科技', ['恒生科技', '港股科技']),
    ('港股', ['恒生', '港股', '香港', 'HANG SENG', '国企指数']),
    ('全球市场', ['全球', '海外', '中国海外', '全球精选', '全球配置', '环球']),
    ('印度市场', ['印度', 'INDIA']),
    ('越南市场', ['越南', 'VIETNAM']),
    ('日本市场', ['日本', '日经', 'NIKKEI']),
    ('德国市场', ['德国', 'DAX']),
    ('法国市场', ['法国', 'CAC', 'CAC40']),
    ('英国市场', ['英国', '富时', 'FTSE']),
    ('韩国市场', ['韩国', 'KOSPI']),
    ('东南亚市场', ['东南亚', '东盟', 'ASEAN']),
    ('新兴市场', ['新兴市场', '新兴经济体']),
]


TOPIC_RULES = [
    (
        '半导体',
        ['半导体', '芯片', '集成电路', 'CHIP', 'SEMICONDUCTOR', '光模块', '光芯片', 'CPO', '先进封装'],
    ),
    ('证券', ['证券', '券商', '证券公司', '证券保险']),
    ('银行', ['银行', 'BANK']),
    ('保险', ['保险']),
    ('医药', ['医药', '医疗', '生物医药', '创新药', '医疗器械', 'HEALTH', 'PHARMA', '中药', '制药']),
    ('消费', ['消费', '食品饮料', '主要消费', '可选消费', '酒', '白酒', '家电', '零售', '电商']),
    (
        '新能源',
        ['新能源', '新能源汽车', '新能源车', '光伏', '太阳能', '储能', '电池', '锂电', '风电', '碳中和'],
    ),
    ('军工', ['军工', '国防', '航天', '航空', '军舰', '武器装备']),
    ('人工智能', ['人工智能', 'AI', '机器人', '智能', '算力', '大模型', '自动驾驶']),
    ('计算机', ['计算机', '软件', '云计算', '大数据', '互联网', 'SAAS', '信创', '数字经济']),
    ('通信', ['通信', '5G', '通讯', '6G', '卫星通信', '光通信']),
    ('电子', ['电子', '消费电子', '元件', 'PCB']),
    ('传媒', ['传媒', '游戏', '动漫', '影视', '短视频']),
    ('房地产', ['房地产', '地产']),
    ('黄金', ['黄金', '贵金属', 'GOLD']),
    ('有色金属', ['有色', '有色金属', '稀土', '矿业', '矿产']),
    ('煤炭', ['煤炭']),
    ('钢铁', ['钢铁']),
    ('化工', ['化工', '化学', '新材料', '高分子', '聚氨酯']),
    ('农业', ['农业', '农牧', '畜牧', '养殖', '种业', '渔业']),
    ('汽车', ['汽车', '整车', '零部件', '汽车电子']),
    ('电力', ['电力', '发电', '电网', '水电', '核电', '特高压']),
    ('交通运输', ['交通运输', '物流', '航运', '港口', '铁路']),
    ('环保', ['环保', '节能', '环境', '水处理']),
    ('建筑', ['建筑', '基建', '工程', '建材']),
    ('红利', ['红利', '股息', '高息', '高分红']),
    ('量化', ['量化', '多因子', '对冲', '绝对收益']),
    ('灵活配置', ['灵活配置', '灵活策略', '弹性配置']),
    ('行业轮动', ['行业轮动', '主题轮动', '景气轮动']),
]


def _match_keyword_rule(text, rules):
    text = str(text or '').upper()
    for topic, keywords in rules:
        for keyword in keywords:
            if keyword.upper() in text:
                return topic, keyword
    return None, None


def _is_broad_index_fund_text(text):
    text = str(text or '').upper()
    return any(keyword.upper() in text for keyword in BROAD_INDEX_KEYWORDS)


def _is_etf_feeder_text(text):
    text = str(text or '').upper()
    return any(keyword.upper() in text for keyword in ETF_FEEDER_KEYWORDS)


def _is_hk_holding_item(item):
    if not isinstance(item, dict):
        return False
    market = str(item.get('market') or item.get('region') or '').upper()
    code = str(item.get('code') or item.get('stock_code') or item.get('original_code') or '').strip()
    return market in ('HK', 'HKG', '香港', '港股') or bool(re.match(r'^\d{5}$', code))


def _fund_text_industry_fallback(text):
    text = str(text or '')
    fund_type, type_keyword = _match_keyword_rule(text, FUND_TYPE_RULES)
    if fund_type:
        return {
            'name': fund_type,
            'ratio': 0.0,
            'count': 0,
            'basis': 'fund_type',
            'source': 'fund_name_rule',
            'matched_keyword': type_keyword,
        }

    market_topic, market_keyword = _match_keyword_rule(text, MARKET_TOPIC_RULES)
    if market_topic:
        return {
            'name': market_topic,
            'ratio': 0.0,
            'count': 0,
            'basis': 'market_region',
            'source': 'fund_name_rule',
            'matched_keyword': market_keyword,
        }

    if _is_broad_index_fund_text(text):
        return {
            'name': '宽基指数',
            'ratio': 0.0,
            'count': 0,
            'basis': 'broad_index_name',
            'source': 'fund_name_rule',
        }

    topic, topic_keyword = _match_keyword_rule(text, TOPIC_RULES)
    if topic:
        return {
            'name': topic,
            'ratio': 0.0,
            'count': 0,
            'basis': 'index_topic' if ('指数' in text or 'ETF' in text.upper()) else 'fund_name_topic',
            'source': 'fund_name_rule',
            'matched_keyword': topic_keyword,
        }

    if _is_etf_feeder_text(text):
        return {
            'name': '指数联接',
            'ratio': 0.0,
            'count': 0,
            'basis': 'index_topic',
            'source': 'fund_name_rule',
        }
    return None


def _build_portfolio_industry_tag(portfolio: dict):
    if not isinstance(portfolio, dict):
        return None

    fund_text = _fund_name_or_type_text(portfolio)
    fallback_tag = _fund_text_industry_fallback(fund_text)
    holdings = _portfolio_holding_items(portfolio.get('stock_codes_new')) or _portfolio_holding_items(
        portfolio.get('stock_codes')
    )

    if not holdings:
        return fallback_tag or {
            'name': '混合型',
            'ratio': 0.0,
            'count': 0,
            'basis': 'mixed',
            'source': 'top_stock_holdings',
            'reason': 'missing_holdings',
        }

    buckets = {}
    total_ratio = 0.0
    total_ratio_count = 0
    for item in holdings:
        industry = (
            item.get('industry')
            or item.get('industry_name')
            or item.get('industryName')
            or item.get('sector')
            or item.get('sector_name')
        )
        if not industry and _is_us_stock_code(item.get('code')):
            # 不再直接假定为美股，优先用持仓自带的 industry，其次从代码后缀推断
            item_industry = item.get('industry') or item.get('industry_name')
            if item_industry and item_industry not in ('美股',):
                industry = item_industry
            else:
                hint = _detect_market_from_code(item.get('code') or '')
                industry = hint[0] if hint else '海外'
        if not industry and _is_hk_holding_item(item):
            industry = '港股'
        if not industry:
            continue

        ratio = _safe_ratio(item.get('ratio'))
        ratio_available = bool(item.get('ratio_available')) and ratio > 0
        if ratio_available:
            total_ratio += ratio
            total_ratio_count += 1
        bucket = buckets.setdefault(
            industry,
            {
                'name': industry,
                'ratio': 0.0,
                'ratio_count': 0,
                'count': 0,
                'stocks': [],
            },
        )
        if ratio_available:
            bucket['ratio'] += ratio
            bucket['ratio_count'] += 1
        bucket['count'] += 1
        bucket['stocks'].append(
            {
                'code': item.get('code'),
                'name': item.get('name'),
                'ratio': ratio if ratio_available else None,
            }
        )

    if not buckets:
        return fallback_tag or {
            'name': '混合型',
            'ratio': 0.0,
            'count': 0,
            'basis': 'mixed',
            'source': 'top_stock_holdings',
            'reason': 'unresolved_holdings',
        }

    top = sorted(
        buckets.values(),
        key=lambda item: (item['count'], item['ratio']),
        reverse=True,
    )[0]
    top_by_ratio = sorted(
        buckets.values(),
        key=lambda item: (item['ratio'], item['count']),
        reverse=True,
    )[0]

    valid_count = sum(item['count'] for item in buckets.values())
    top_share = (top_by_ratio['ratio'] / total_ratio * 100) if total_ratio > 0 else 0.0
    count_share = top['count'] / valid_count * 100 if valid_count else 0.0
    market_dominant = (
        top['name'] in ('美股', '港股', '海外', '印度', '日本', '德国', '法国', '英国', '越南', '韩国')
        and top['count'] >= 3
    )

    # 如果投票结果是「海外」，尝试从基金名称中提取更精确的市场
    result_name = top['name']
    if result_name == '海外' and fallback_tag and fallback_tag.get('basis') == 'market_region':
        result_name = fallback_tag['name']

    if top['count'] >= 4 or market_dominant:
        return {
            'name': result_name,
            'ratio': round(top['ratio'], 2),
            'count': top['count'],
            'basis': 'market_region'
            if top['name'] in ('美股', '港股', '海外', '印度', '日本', '德国', '法国', '英国', '越南', '韩国')
            else 'holding_count',
            'source': 'top_stock_holdings',
            'top_share': round(top_share, 2),
            'count_share': round(count_share, 2),
            'valid_count': valid_count,
            'has_weight': total_ratio_count > 0,
        }

    if total_ratio > 0 and (top_by_ratio['ratio'] / total_ratio * 100) >= 35:
        return {
            'name': top_by_ratio['name'],
            'ratio': round(top_by_ratio['ratio'], 2),
            'count': top_by_ratio['count'],
            'basis': 'holding_weight',
            'source': 'top_stock_holdings',
            'top_share': round(top_share, 2),
            'count_share': round(top_by_ratio['count'] / valid_count * 100, 2) if valid_count else 0.0,
            'valid_count': valid_count,
            'has_weight': True,
        }

    if total_ratio > 0 and top['count'] >= 3 and top_share >= 45:
        return {
            'name': top['name'],
            'ratio': round(top['ratio'], 2),
            'count': top['count'],
            'basis': 'holding_weight',
            'source': 'top_stock_holdings',
            'top_share': round(top_share, 2),
            'count_share': round(count_share, 2),
            'valid_count': valid_count,
            'has_weight': True,
        }

    if fallback_tag:
        fallback = dict(fallback_tag)
        fallback.update(
            {
                'ratio': round(top_by_ratio['ratio'], 2),
                'count': top_by_ratio['count'],
                'top_share': round(top_share, 2),
                'count_share': round(top_by_ratio['count'] / valid_count * 100, 2) if valid_count else 0.0,
                'valid_count': valid_count,
                'has_weight': total_ratio_count > 0,
                'holding_top_industry': top_by_ratio['name'],
            }
        )
        return fallback

    return {
        'name': '混合型',
        'ratio': round(top_by_ratio['ratio'], 2),
        'count': top_by_ratio['count'],
        'basis': 'mixed',
        'source': 'top_stock_holdings',
        'top_share': round(top_share, 2),
        'count_share': round(top_by_ratio['count'] / valid_count * 100, 2) if valid_count else 0.0,
        'valid_count': valid_count,
        'has_weight': total_ratio_count > 0,
    }


def _build_industry_tag_from_cached_holdings(raw_holdings, industry_lookup, fund_name=None, fund_type=None):
    holdings = _portfolio_holding_items(raw_holdings)
    enhanced = []
    for item in holdings:
        info = industry_lookup.get(item.get('code'), {})
        enhanced.append(
            {
                **item,
                'industry': info.get('industry'),
            }
        )
    return _build_portfolio_industry_tag(
        {
            'stock_codes_new': enhanced,
            'fund_name': fund_name,
            'fund_type': fund_type,
        }
    )
