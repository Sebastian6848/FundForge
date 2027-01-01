# 数据层契约、存储与接口参考

本文档保留 FundForge 的细粒度数据契约、跨源选择规则、字段单位、MCP 工具清单、运行时存储与旧目录升级步骤。高层架构与不变量见 [ARCHITECTURE.md](../../ARCHITECTURE.md)，风险/收益/账本公式见 [analytics-and-ledger.md](analytics-and-ledger.md)，研究序列与事件口径见 [research-series.md](research-series.md)。

---

## 统一金融数据层

只取行情时可直接创建 `DataGateway`，无需启动 Web 服务。需要数据库的投研流程使用 `FundForge`。两者共用同一套数据源适配器，SDK 通过 `ff.data` 暴露共享网关。

```python
from fundforge import DataGateway, FundForge

data = DataGateway()
quote = data.quote("00700")
bars = data.kline("7203.T", start_date="2024-01-01", end_date="2024-02-01")
nav = data.nav_history("110022", "20240101", "20240201")
if nav["success"]:
    print(nav["source"], nav["failed_sources"], nav["data"][-1])
dashboard = FundForge.research_dashboard()
```

| 能力 | 自动尝试的来源 |
| --- | --- |
| 公募单位净值 | 数据服务、同花顺、Tushare Pro（配置 `TUSHARE_TOKEN` 且账户有权限）、东财历史净值（短区间直连，长区间或不限日期用 AKShare） |
| 沪深北和港股报价 | 腾讯、新浪、东财、Yahoo、TradingView（沪深港） |
| 沪深北和港股 K 线 | 北交所与科创板优先 AKShare 新浪。其他候选包括腾讯、东财、BaoStock（沪深）、Yahoo、Stock Analysis（沪深港日线） |
| 美股 | 简单股票代码报价依次尝试腾讯、新浪、Nasdaq、Yahoo。历史行情优先 Yahoo，腾讯及 Stock Analysis 日线可回退 |
| 其他市场 | 用 Yahoo 代码，例如 `7203.T`、`SAP.DE`。有明确交易所映射的股票还可尝试 TradingView 报价和 Stock Analysis 日线。指数如 `^GSPC` 走 Yahoo |
| ETF 跟踪 | `/api/research/etf-tracking` 每次联网请求东财或 AKShare 新浪，按返回样本的成交额排序 |

`quote`、`kline` 和 `nav_history` 返回 `success`、`data`、`source`、`failed_sources`、`fallback` 和 `total_count`。失败、空数据或清洗后记录不足会换源。单次查询采用一个来源，不拼接不同复权序列。上游覆盖范围可能不同，使用历史数据前应核对首末日期。AKShare 的东财封装与东财直连可能同时失效。基金完整详情的来源策略见下文「基金详情来源策略与快照」。

- 沪深北支持 `sh600519`、`600519.SH` 或六位代码，港股支持 `hk00700`、`00700`、`0700.HK`。SDK 报价和 K 线成交量为股，金额和市值以交易币种为单位，涨跌幅为百分点。原股票 HTTP 接口为兼容 Vue，内地成交量继续返回手，K 线日期返回 `YYYYMMDD`。
- 日期范围含两端，返回交易所本地日期 `YYYY-MM-DD`。净值字段为 `net_worth`，按日期升序，缺失日收益保留空值。HTTP 查询示例为 `GET /api/fund/110022/nav-history?startDate=20240101&endDate=20240201`，可传 `snapshot_id`。
- 行情缓存 60 秒，可传 `refresh=True` 跳过读取。采集时间 `update_time` 与报价时间 `data.as_of` 含义不同。`data.kind` 的 `daily_bar` 表示日线快照，`delayed` 表示延迟行情。免费来源不保证实时性。
- `GET /api/stock/<code>/intraday` 对应 SDK 和 MCP 的 `stock_intraday`。按交易所当地日期 `date` 和时间 `time` 返回最近交易日的分钟价 `price` 和该分钟成交量 `volume`。不复权，SDK 用股，HTTP 内地用手，其余用股。沪深北、港股优先腾讯，缺失回退至 yfinance，其他市场使用 yfinance。成功结果缓存 30 秒，行情可能延迟。
- K 线支持 `daily`、`weekly`、`monthly`。复权参数为 `none`、`qfq`（默认）、`hfq`。yfinance 不提供后复权，前复权使用其自动调整口径，标记 `adjustment_basis=yahoo_auto_adjust`。不同供应商的调整因子和周月日期可能不同。

---

## 全球市场大盘

`DataGateway` 直接提供下表方法，HTTP 仅负责参数转发。默认无需额外令牌。

| Python | GET | 口径 |
| --- | --- | --- |
| `market_sessions()` | `/api/market/sessions` | 交易所常规交易日、午休、提前收市及当地时区。盘前盘后表示常规时段前后，不代表可下单。纽约以当地 04 时至 20 时为观察窗口，其他城市从 06 时至收盘后两小时。日历未覆盖时提示更新。 |
| `world_market(region)` | `/api/market/world?region=asia` | `asia/us/europe/macro`。返回 `price/change/pct`、时间、来源、分时及缺失代码。`points` 每项为 Unix 秒和点位。CNN 评分为 0 到 100，变化按分数计。美债收益率以百分数表示，变化为百分点。 |
| `market_heatmap(market)` | `/api/market/heatmap?market=cn` | `cn/sp500/adr`。A 股 `industries[].stocks[]` 包含代码、名称、涨跌幅（%）、最新价 `price`（元）和市值 `cap`（元），与行业快照同步。中概股按上游国家为中国且在 NASDAQ、NYSE 或 AMEX 上市的股票及存托凭证筛选，不含场外交易。 |
| `market_trends(group)` | `/api/market/trends?group=cn` | `cn` 为百度股市通沪深北成交额（亿元），按日期对齐，最多 60 日。Yahoo Finance 提供近一年 `indices` 指数成交量（股）及 `metals/energy/crops` 期货日线价格，单位见 `unit`。每个 `points` 元素为当地日期与数值，按日期升序，独立缓存 300 秒。缺少的品种列在 `missing`。 |
| `world_news()` | `/api/market/world-news` | 8 个 RSS 频道，按标题去重、UTC 发布时间倒序，保留来源、分类、原文链接和不可用频道。BBC 两个频道共享发布方，MarketWatch 和华尔街日报共享道琼斯传输。 |

TradingView 批量报价，时间为所标周期的起点。Yahoo Finance 提供同一当地交易日的 5 分钟分时和备用报价，部分 A 股再查新浪。Yahoo 缺少分时时使用 TradingView 同日多周期实际开盘点和最新价，只有一个点时不绘线。旧版 `/api/market/index` 和 `/api/market/overview` 对国内数据服务返回的部分指数补充全球报价。报价、分时、新闻、情绪和热力图的缓存分别为 60、120、180、300 和 300 秒，读取失败时最多沿用一天内的成功结果并标记 `stale`。

现货贵金属来自集金号，`/api/market/gold/realtime` 在同一请求中获取现货和金店报价，以昨收计算日变化。中国黄金、周大福标记为 `retail`，页面展示最近一次金店报价及涨跌幅，不请求金价历史。缺少报价时间或价格的条目跳过，缺昨收时涨跌幅为空。期货日变化采用 Yahoo Finance 相邻两条日线收盘价，两个市场的交易日期和品种可能不同。

热力图的 `movers` 按涨跌幅绝对值降序选取有名称的前五只股票，同幅度按市值降序，`leaders` 保留原市值排序。A 股、标普 500 和中概股明细按 TradingView 同一批样本的行业和细分板块分组，`industries` 中的 `stocks` 包含名称、代码、最新价、市值及日涨跌幅。缺少细分板块的股票归入对应行业的「未分类」。两级市值占比均以全体样本为分母，明细不调用独立的板块排行接口。热力图按行业涨跌幅绝对值分配面积，普通视图使用行业大类，放大后按大类和细分行业联合标识绘制全部细分板块，可按大类筛选。持平板块在放大图下方单列。悬浮提示与明细中的市值占比仍按市值计算。红绿各七档，涨跌幅绝对值以 0.25%、0.5%、1%、1.5%、2%、3% 为分界。热力图按证券类别的发行在外股数乘最新价估算市值，避免多股类重复计入整家公司市值；缺少行业、股数、价格或涨跌幅的证券不计入。以股数不变为假设，用各证券当前市值除以 `1 + 日收益率` 估算昨收市值，行业涨跌幅为行业当前总市值与估算昨收总市值之比减一（样本统计，与官方行业指数可能不同）。

实现参考 [World Monitor](https://github.com/koala73/worldmonitor)、[TradingView Screener](https://github.com/shner-elmo/TradingView-Screener) 与 [CNN Fear & Greed](https://github.com/tjdwls101010/CNN-Fear-Greed/blob/main/docs/wiki/architecture.md)。交易日历复用 `exchange-calendars`，上海按[上交所 2027 年休市安排](https://www.sse.com.cn/disclosure/dealinstruc/closed/c/c_20261224_10842072.shtml)补充。

---

## 研究列表与详情

`apps/web/src/app/router.ts` 将无代码列表和带代码详情分别注册。列表共用 `features/research/components/ResearchList.vue`，切换列表或筛选条件时取消旧请求。仅在打开详情时挂载详情组件。

| 列表 | 请求与取数规则 | 详情 |
| --- | --- | --- |
| `#/stock` | `GET /api/stock/overview?exchange=all&mode=cap&page=1&page_size=50`。可选 `all/sh/sz/bj`，`cap` 按总市值降序，`gain` 按正涨幅降序。同值按代码升序，每页 20、50 或 100 只 | `#/stock/:code` |
| `#/fund` | `GET /api/fund/rankings?category=gp&period=1m&page=1&page_size=20`。变更类型或周期重新取第一页，沿用服务返回顺序，同时展示 `daily_return` 和多个周期的收益率 | `#/fund/:code` |

沪深个股列表从 TradingView 热力图取代码与行业，腾讯批量报价提供同一条记录的总市值、最新价与涨跌幅，按个股报价口径将亿元换为元。行情缺失的沪深股票计入 `excluded`，不以热力图权重代替总市值。新浪提供北交所行情。沪深与北交所分别缓存五分钟，按代码去重。行业涨跌沿用热力图口径，新浪未提供行业。返回各交易所数量 `counts`、缺失市场 `missing`、当前筛选总数 `total` 及实际页码 `page`。市值从元换算成亿元，涨跌幅和基金收益率已按百分数返回。缺失值保留为空，页面显示破折号。

---

## 股票研究接口

`DataGateway().search_stocks("Toyota", limit=20)`、`FundForge.search_stocks` 和 MCP 工具 `search_stocks` 共享搜索实现。HTTP 调用 `GET /api/stock/search?q=Toyota`，返回含 `symbol`、`name`、`market`、`exchange` 和 `source` 的数组。内地股票搜索和报价可附带 `board`，标明沪市主板、深市主板、创业板、科创板或北交所。完整内地代码支持前缀和后缀，按交易所和六位代码精确匹配。名称搜索保留同名的不同上市地。东财建议为空或失败时回退腾讯，英文代码或名称并行查询 Yahoo，本地语言无匹配也尝试 Yahoo。按标准交易代码去重，保留不同上市地，成功结果缓存 10 分钟。无匹配或全部不可用时返回空数组，页面仍可按代码直达。

Vue 详情路由 `#/stock/:code` 并发调用各单项接口，切换股票会取消旧请求，单个来源失败可单独重试。页面可见时每分钟刷新报价和当前选中的分时图。财务明细按所选报表独立查询，允许只披露部分报表的期次显示。

Python、MCP 使用同名能力。HTTP 使用 `GET /api/stock/<code>/<路径>`。报价和 K 线沿用 `quote` 和 `kline`。单项方法支持 `source="auto"` 或指定下表渠道标识（指定后只查该渠道）。HTTP 用 `?source=nasdaq&refresh=1`。缓存按代码、参数和来源隔离，Python 用 `refresh=True` 刷新。

| Python 示例 | 路径 | 输出及缓存 |
| --- | --- | --- |
| `stock_intraday("300750.SZ")` | `intraday` | 最近一个交易时段的交易所本地时间、不复权 1 分钟行情。沪深北港先查腾讯，再试 Yahoo，其他市场查 Yahoo。缓存 30 秒，SDK 成交量为股，HTTP 内地成交量为手 |
| `company_profile("600519.SH")` | `profile` | 公司名称、行业、主营业务、交易所、网站、成立与上市日期等，24 小时 |
| `financial_statements("AAPL", period="quarterly", statement="all", limit=4)` | `financials` | 利润表、资产负债表、现金流量表，1 小时 |
| `valuation("0700.HK")` | `valuation` | 市值、滚动与预测市盈率、市净率、市销率、企业价值、EV/EBITDA、股息率，5 分钟 |
| `dividends("7203.T", start_date="20240101")` | `dividends` | 每股现金分红和币种，按除息日降序，HTTP 范围用 `startDate`、`endDate`，1 小时 |
| `stock_detail("SAP.DE", period="annual", limit=5)` | `detail` | 并行获取 `quote`、`profile`、`financials`、`valuation`、`dividends`，每个板块独立选源和缓存。支持年报或单季，长序列另查 `kline` |

| 渠道标识 | 适用范围 |
| --- | --- |
| `cninfo`、`sina`、`eastmoney`、`ths` | 巨潮提供 A 股档案和分红，新浪提供 A 股年报、累计报表和分红。东财提供 A 股三表和港股档案、年度及累计报表、分红和沪深北港估值。同花顺提供港股分红 |
| `tencent`、`akshare_sina`、`baostock` | 腾讯报价、K 线和估值。新浪 K 线通过 AKShare 获取。BaoStock 提供沪深 K 线 |
| `nasdaq` | 美股报价、档案、年度及单季财报、估值和分红 |
| `yfinance` | Yahoo Finance 跨市场报价、历史行情、公司资料、年度及单季财报、估值和分红 |
| `tradingview`、`stockanalysis` | 前者提供映射交易所的报价、行业和估值，后者提供最近五年窗口内日线、年度及单季财报和分红。映射分别见 `data/providers/tradingview/equity.py` 和 `data/providers/stockanalysis/equity.py` |

- `sections` 各项保留独立的 `source`、`upstream`、`failed_sources` 和采集时间。至少一项可用时聚合返回成功，部分缺失时 `partial=true`，详见 `missing`。AKShare 是调用库，`akshare_sina` 上游仍是新浪。
- `period` 可选全年 `annual`、单季 `quarterly`，单独查沪深北港财报还可选会计年度累计 `ytd`。`statement` 选 `income`、`balance_sheet`、`cash_flow` 或 `all`。按 `period_end` 倒序，`limit` 为 1 至 20 的上限。三表同时查询时只保留同一来源、报告期和币种均匹配的期次。缺失字段为 `null`，`reported_at` 缺失时不能用报告期末推定当时已披露。
- 报表金额使用报告币种基本单位，每股收益按股，资本支出和已付股利为负值。港股区分港元和人民币柜台（如 `1211.HK` 和 `81211.HK`）。交易币种、报表币种和股利币种分别记录，不自动换汇。估值直接取供应商口径，`pe_reported` 不保证是滚动市盈率，`dividend_yield_pct` 为百分点。
- 分红按除息日闭区间查询，可能包含未来已公告事件。A 股每十股派息除以十，港仙和美分换算为元。Yahoo 和 Stock Analysis 标为 `provider_split_adjusted`，其他渠道按来源披露值返回。没有有效事件时会继续换源，全部为空时无法区分未分红与源不可用。Stock Analysis 以前复权收盘价与原收盘价的比值调整日线，标记 `adjusted_close_ratio`，不提供后复权。

---

## 公募研究接口与快照

### 基金报价与估值

`GET /api/fund/<fund_code>/quote` 对应 `DataGateway().fund_quote(code)`。SDK 和 MCP 的 `fund_estimate` 提供选价前的净值与估算字段。展示价格和日盈亏时使用网关返回的一组匹配字段，避免在调用端重新拼接。

| 上海最近交易日的可用数据 | 选价和日涨跌幅 |
| --- | --- |
| 已公布当日净值 | 使用公布值，取对应净值涨幅或以有效前值计算。缺失时涨幅为空，即使仍有盘中估算 |
| 未公布，有当日估算 | 天天基金估算优先，新浪可补缺。标记 `estimated=true`。有旧净值和有效估算涨幅时可以推算估算价格 |
| 仅有旧净值 | 只用于估值，`change_pct`、`previous_nav` 为空，不沿用旧日涨幅 |
| 无可用价格 | 报价返回 JSON `null`。账本的成本替代另见[账本核算](analytics-and-ledger.md#本地资产账本) |

`stamp` 是所选价格对应的日期或时间，`change_pct` 的单位是百分点。新公布的新浪净值也可替代较早的净值。用 [报价回归测试](../../tests/test_workspaces.py) 核对估算切换到公布值时的日盈亏。

### 披露和排行

`DataGateway` 与 `FundForge` 共享下列方法（详情分别用 `fund_detail` 与 `get_detail`）：

| Python 示例 | HTTP GET | 返回范围 |
| --- | --- | --- |
| `filings("110022")` | `/api/fund/110022/filings` | 证监会公募披露页的基金概况、近期日报和 PDF 原文链接 |
| `holdings("110022", "2025-12-31")` | `/api/fund/110022/holdings?report_date=2025-12-31` | 一个报告期的股票、债券、底层基金。同花顺还提供行业与历期配置。东财移动接口提供最近披露，历史表仅补股票和债券 |
| `rankings("gp", "1y", page_size=20)` | `/api/fund/rankings?category=gp&period=1y&page_size=20` | 分页排行、来源和该来源样本总数 |
| `qdii("A")` | `/api/fund/qdii?region=A` | 集思录公开 A 或 E 分组的价格、净值、估值和溢价率，匿名接口只覆盖部分产品 |
| `institutional_holdings("20240930", "stock")` | `/api/fund/institutional-holdings?report_date=20240930&scope=stock` | AKShare 调用巨潮，按季度汇总全市场基金持有的股票或行业，按基金覆盖数降序。可选 `stock` 或 `industry`，上限 500 行 |

- [证监会公募基金披露平台](https://eid.csrc.gov.cn/fund/disclose/index.html)的文件按主基金归集，`primary_code` 为主代码，`basic_info.fund_code` 为查询份额。日报优先读精确匹配的份额表，禁止将其他份额净值填入当前序列。详情中的 `regulatory.recent` 对同日数据计算 `difference`（历史序列单位净值减披露单位净值）。只提供披露页所列文件，不批量下载 PDF。近期披露不写入历史净值序列。净值历史可选 `cumulative_nav` 按日期对应累计净值，回测继续使用 `net_worth`。
- `data/cache/fund_cache.py` 管理共享写入，缺失的档案字段和空序列不会清掉已有数据。披露持仓由 `data/cache/disclosures.py` 归档至 SQLite 的 `fund_disclosure`（主键为基金代码、报告期、来源；迁移 `0003_fund_disclosure`）。已获取持仓独立于 24 小时详情快照，查询指定日期时若所有候选源失败可读取同一期存档，响应含 `cached=true` 和 UTC 采集时间；指定来源时只读该来源；未指定报告期的持仓接口只返回在线结果。
- 持仓和排行来源参数为 `auto`、`ths` 或 `eastmoney`。指定报告期无明细时返回失败，禁止用最新一期代替。报告日是持仓截止日而非公告日。持仓 `ratio`、收益、费率和溢价按百分数返回，`market_value_10k_cny` 为万元，`quantity_10k` 为万股或万份。
- 排行类别支持 `all/gp/hh/zq/zs/qdii/lof/fof`（FOF 使用东财），周期支持 `1m/3m/6m/1y/2y/3y/ytd/since`，每页 1 至 500 行。多页翻页时须固定传入第一页响应的 `source`，禁止合并不同来源名次。
- 详情 `_data_source.sections` 标明各模块上游，`missing` 列出缺失的主要模块。`peer_performance` 分阶段、年度、季度给出涨幅、同类均值、名次及样本数。`fees_pct` 区分管理、托管、销售服务及最高申赎费。`dividends.cash_per_10` 为每十份现金分红。
- `money_market` 保存最多 90 个披露日的万份收益（元）及七日年化（%）。基金估值与正式净值分开，新浪估值时间晚于净值日时才补入实时估值。缺少普通单位净值时不构造虚拟序列。
- 同花顺、东方财富、新浪、巨潮、集思录按实际站点区分；天天基金、基金移动接口和 AKShare 东财封装共用东财上游，数据桥是传输层。`public_funds.get` 使用有界进程缓存，连续三次连接失败、403、429 或服务端错误后对该主机冷却 60 秒。

### 基金详情来源策略与快照

根目录的 `FUND_DEFAULT_SOURCE` 指定默认策略，单次请求可传 `source`：

| 值 | 行为 |
| --- | --- |
| `integrated` | 默认，按字段汇总同花顺、东财和证监会，新浪补充估值。上游均不可用时优先读取 24 小时内的研究快照并保留采集时间 |
| `ths` | 在线只取同花顺。无结果时仅允许复用同代码、同模式的有效快照，否则返回 404 |
| `legacy` | Python 直接请求天天基金及东方财富，取不到详情时查询本地记录 |
| `data_service` | 调用 TypeScript 服务并映射到统一详情结构，失败返回明确错误 |
| `auto` | 先检查数据服务返回的基本信息、估值、净值、持仓、风险、收益和配置，未通过时切换到 Python 来源 |

在线无结果时，`integrated` 优先复用同模式快照。复用时保留原 ID 和采集时间，标记 `used=cache`、`fallback=true`。未命中且模式允许时，可从本地分区记录组装并生成新快照，采集时间不能代替净值日。指定 `data_service` 的调用错误直接返回。

返回值的 `_data_source` 说明实际来源和降级情况，`_snapshot` 提供 ID、采集时间、净值日期及来源。详情以压缩 JSON 写入 SQLite `fund_detail_snapshot`（保留 24 小时，写入新记录时清理过期记录）。SDK 和回测可传入 `snapshot_id` 复用，过期或基金代码不匹配返回 `409`。

```python
from fundforge import FundForge

ff = FundForge()
detail = ff.get_detail("000001", source="auto")
pinned = ff.snapshot("000001", detail["_snapshot"]["id"])
metrics = ff.risk_metrics(pinned["net_worth_trend"])
```

---

## 在线投研看板

投研看板在当前标签页用 `sessionStorage` 缓存完整结果：市场情绪 1 分钟，ETF 成交 5 分钟，指数主题、分类表现和榜单交集 30 分钟（交集按类别和周期隔离）。过期先展示再后台更新，页面隐藏时延至可见后更新，满 24 小时弃用；手动刷新跳过有效期，同一查询复用在途请求；更新失败或数据不完整时保留上次结果和时间。

下表路径以 `/api/research` 开头。后端无需数据库会话，排行用 `fresh=True` 跳过 HTTP 响应缓存，保留上游失败冷却；断源禁止用历史记录补齐。

| GET 路径 | 返回范围 |
| --- | --- |
| `/fund-dashboard`、`/market-stats` | 每类近一年收益前 100 个份额的各期有效收益中位数、近一月正收益占比及来源。前者含分组明细，`limit` 只影响明细 |
| `/ranking-overlap` | `category=gp/hh/zs/zq/qdii/fof`，`period=1m/3m/6m` 与近一年榜各取前 100，按份额代码匹配，保留各榜名次和净值日。同源两期无法取齐时返回 503 |
| `/pulse` | `market_pulse` 取上海时间 09:25 起当日及此前共五个交易日。封板率为 `涨停 / (涨停 + 炸板)`，分母为零或任一池缺失时为空。行业轮动统计各日涨停家数。股池额外提供连板数、开板次数、触板或封板时刻、成交额与封单额（元）、换手率（%）。大笔买入、卖出、火箭发射与高台跳水各取最新最多 100 条，按时刻倒序合并（时间不含日期）；缺失类型见 `missing_events` |
| `/industry-performance` | 指数型年榜前 500 条中可由基金名称识别的主题分组，不能推断实际持仓行业 |
| `/etf-tracking` | 最多 800 条场内报价，按成交额降序展示，缺失的换手率和折溢价率不补零 |
| `/sector-summary` | 板块涨跌和资金摘要，`limit` 默认 50，限制在 10 至 200 |
| `/series/<group>` | [基准、宏观与 A 股研究序列](research-series.md)。个股组传 `code`，事件组读取 `events`，其他组读取 `items[].points` |
| `/dashboard` | SDK、MCP 同用的在线汇总，含分类、主题、ETF。跨期比较单独调用 `FundForge.ranking_overlap` |

旧的 `POST /api/research/rebuild-industry-performance` 和对应后台任务已移除。看板不再创建或维护 `fund_industry_performance` 和 `fund_etf_tracking`（旧库中的表与历史数据保留不删）。

---

## MCP 和自动化

MCP 客户端以仓库为工作目录启动 `uv run --frozen --extra mcp fundforge-mcp`；从其他目录启动时使用以下配置（替换为实际仓库路径）：

```json
{
  "mcpServers": {
    "fundforge": {
      "command": "uv",
      "args": ["--directory", "/path/to/FundForge", "run", "--frozen", "--extra", "mcp", "fundforge-mcp"]
    }
  }
}
```

工具以 [MCP 注册表](../../src/fundforge/mcp_server.py) 和客户端 `tools/list` 为准。以下差异会影响跨端调用。

| Python SDK | MCP 工具 | 注意事项 |
| --- | --- | --- |
| `search`、`get_detail` | `search_funds`、`fund_detail` | 详情可写入快照，后续按 ID 调用 `snapshot` |
| `filings`、`holdings`、`rankings` | `fund_filings`、`fund_holdings`、`fund_rankings` | 持仓查询可能写入披露存档 |
| `compare` | `compare` | MCP 仅接收 `fund_codes`，可能更新缓存。工作台同类对比使用 `compare_peers`，该方法未注册为 MCP 工具 |
| `research_series` | 未注册 | 使用 SDK 或 HTTP 的 `/api/research/series/<group>` |
| `update_watchlist`、`save_ledger`、`record_transaction` | 同名工具 | 可修改本地数据库。流水批处理 `write_transactions` 未直接注册 |

仅连接可信客户端。测试时隔离运行目录和库，见[验证清单](verification.md#隔离数据)。

---

## 运行时存储

`src/fundforge/core/settings.py` 统一定义路径。API、SDK 和 Alembic 初始化数据库时都会创建以下目录。源码中的 `src/fundforge/data/` 只存放数据处理代码。

| 位置 | 用途 |
| --- | --- |
| `storage/database/funds.db` | SQLite 主数据库（可由环境变量 `FUNDFORGE_DATABASE_URL` 覆盖） |
| `storage/cache/` | 可重建的 `fund_list.json`、`stock_list.json` 和 `sector_rank.json` |
| `storage/backups/` | 单独存放备份，应用不会自动执行定时备份 |

---

## 从旧目录升级

1. 停止原有 API、定时任务与数据服务，完整备份数据库和配置。若存在 SQLite WAL 文件，请在进程退出后使用 SQLite 备份接口制作一致性副本。
2. Python 配置放在根目录 `.env`，数据服务配置放在 `services/data-bridge/.env`。主库移至 `storage/database/funds.db`，历史备份放在 `storage/backups/`。已有 Docker 部署在启动前将原卷主库复制到新卷 `database/funds.db` 并确保容器用户（UID `5678`）可读写。
3. 按根目录 [README.md](../../README.md) 安装并启动。首次启动执行 Alembic 增量升级，可用 `uv run --frozen alembic current` 查看版本。
4. 验证自选分组、详情和历史净值。回滚时停止新服务，保留升级后副本，用升级前一致性备份与对应旧版代码/配置恢复。普通停机用 `docker compose -f deploy/compose.yaml down`（勿加 `-v` 以保留卷）。

## 已移除入口

- 旧目录、启动文件和导入路径已删除；应用使用 `fundforge-api` 启动，脚本用 `from fundforge import FundForge`。
- Flask `/api/data-service/*` 透传接口已删除；内部直接调用数据服务 `/api/*`（开发 `http://127.0.0.1:3100/api/health`，容器 `http://data-bridge:3100/api`）。
- 通用东方财富转发 `/api/eastmoney/*` 已删除；工作台统一走 `/api/market/` 和 `/api/stock/`，完整清单见 [routes.txt](../../tests/fixtures/routes.txt)。
- 原单指数分时 `/api/market/sse` 已合并到 `/api/market/indices/intraday`（上证位于 `data.sh`）。
