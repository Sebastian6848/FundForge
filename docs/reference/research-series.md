# 研究面板的数据覆盖与口径

页面按需请求所选指标。日期对应交易日、统计期或财报期末，不能把统计期当作数据可得日。历史面板不自动进入回测。图表底部滑块只改变可见范围，分位统计覆盖全部返回样本。

## 行情与基金

| 功能 | 来源与入口 | 覆盖范围 |
| --- | --- | --- |
| 历史价格 | 个股研究的日、周、月 K，复用现有行情选源 | 复权取决于市场和上游。交易日历使用上海市场最近约三年已过去的交易日 |
| 基金分红再投 | 基金详情的复权净值，净值来自东财或同花顺，分红来自东财 F10 | 首期单位净值为起点。按每份分红除以除息日净值增加份额。缺少分红、披露次数与事件不匹配、除息日无法对齐、有拆分时隐藏。仅供分析，账本仍使用正式单位净值优先的报价 |
| 合同基准 | 档案与费率的业绩比较基准 | 保留原始公式。014855 的半导体产业指数部分可查 [931865](https://oss-ch.csindex.com.cn/static/html/csindex/public/uploads/indices/detail/files/zh_CN/931865factsheet.pdf)，仍需另计存款利率部分 |
| 历史持仓 | 重仓持股明细，按报告期取同花顺或东财，必要时取同报告期的本地存档 | 不跨期填补。历史行业可能缺失。持有人结构中的机构占比与机构逐笔交易是不同概念 |
| 份额与申赎 | 基金与 ETF 详情的申赎与份额变化 | 变动取相邻两次披露的期末总份额之差，单位亿份，受披露精度和折算影响。不能代替每日 ETF 申赎 |

## 基准与宏观

在投研看板选择「基准与宏观」。SDK 使用 `FundForge.research_series(group)`，HTTP 使用 `GET /api/research/series/<group>`。时间序列在 `items[].points` 中按日期升序返回。每项独立显示最后观测期，空结果不补零。

| group | 来源 | 单位与说明 |
| --- | --- | --- |
| `300`、`total`、`bond` | [中证指数](https://www.csindex.com.cn/) | 沪深300价格、沪深300全收益、中证全债，点位。仅保留沪市交易日 |
| `chip`、`tech`、`health`、`consumer`、`finance` | 中证指数 | 半导体产业、信息技术、医药卫生、主要消费、金融地产 |
| `calendar` | `exchange-calendars` 与上交所补充日历 | 沪市已收录的交易日 |
| `fx` | [欧洲央行参考汇率](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) | 最多 500 个观测日。每欧元、每美元对应的人民币金额，美元使用同日两条欧元报价交叉计算 |
| `yield`、`lpr` | [东方财富国债收益率](https://data.eastmoney.com/cjsj/zmgzsyl.html)与贷款市场报价利率 | 中国国债 2、5、10、30 年期收益率与两档 LPR，单位 %。国债收益率可作同期限无风险利率参考 |
| `cpi`、`ppi`、`pmi` | [东方财富经济数据](https://data.eastmoney.com/cjsj/cpi.html) | CPI、PPI 同比用 %，制造业 PMI 与非制造业商务活动指数用点 |
| `credit` | [商务部商务数据中心](https://data.mofcom.gov.cn/gnmy/shrzgm.shtml) | 人民银行社会融资规模增量，亿元。更新可能滞后 |

## A 股研究

个股组另传 `code`，例如 `FundForge.research_series("value", "600519")`。东财数据中心提供以下报表，按单个证券代码核验，覆盖长度取决于来源。报表最多取最近一页，不能假定包含上市以来全部记录。

| group | 口径 |
| --- | --- |
| `value` | PE、PS、经营现金流市现率用 TTM，PB 用 MRQ。最多 750 条，分位按小于等于最新值的正数样本占比计算（含最新一期）。最新值非正或正数不足两期时不显示分位 |
| `quality`、`dupont`、`cash` | 人民币年报的 ROIC、加权 ROE、销售净利率、总资产周转率、权益乘数、经营现金流和归母利润。仅展示杜邦分项，不将不同口径相乘冒充披露 ROE |
| `holders`、`pledge` | 股东户数、质押比例 |
| `margin` | [东方财富融资融券](https://data.eastmoney.com/rzrq/stock/300750.html)，最多 500 个披露日。融资余额、融券余额和融资净买入以亿元计。字段齐全时校验两融余额合计和融资买入减偿还的差额 |
| `bill`、`block`、`changes`、`unlock` | 龙虎榜净买额、大宗成交额、增减持公告、解禁批次。返回最近最多 50 个事件，保留同日多条记录，解禁日期可能在未来 |

- **增减持**：以公告日为 `date`，变动区间为 `start`、`end`。`detail` 为股东，`extra` 为披露方向，`method` 为方式。`value` 与 `holding` 分别为变动量和变动后持股量（万股），`average_price` 单位为元。`change_pct` 为变动占总股本比例，`holding_pct` 为变动后持股比（百分数）。
- **解禁**：按 `date` 区分未来计划和今日及以前的批次。`value` 为万股，`market_cap` 从万元换算为元（未来市值仅供参考）。`holders` 为该批股东户数，`total_pct`、`float_pct` 分别为占总股本和流通股比例（从小数转为百分数）。`before20`、`after20` 为前后 20 日涨跌幅（%），缺失留空。
- **龙虎榜和大宗交易**：共用交易后 1、5、10 日涨跌幅（`after1`、`after5`、`after10`，单位 %），缺失留空。龙虎榜 `buy`、`sell` 为买卖金额（元）；大宗交易 `price` 为元、`volume` 为股、`premium` 为折溢价率（%）。主力资金 `flow` 已下线。
- **财务与涨跌分布**：财务报表保留来源的自由现金流，缺失时按经营现金流减资本支出绝对值补算。A 股速览的涨跌分布取交易所筛选后的有效报价，先统计再按涨幅榜筛选和分页。
- **技术指标**：K 线加 `technical=1` 或 SDK 传 `technical=True` 返回每根 K 线的 `indicators`。MA 为 5、10、20 期，布林带为 20 期均值加减两倍总体标准差。MACD 使用 12、26、9，首笔收盘价初始化，柱为两倍 `DIF − DEA`。RSI 与 ATR 使用 14 期 Wilder 平滑。仅使用返回区间内当期及以前的 K 线，预热期不补零。

## 已知局限

同行估值、DCF/股息贴现及逐日 ETF 份额、逐机构持仓变化、盘口、逐笔成交、分钟级因子等未完成能力见 [TECH_DEBT.md](../TECH_DEBT.md)。
