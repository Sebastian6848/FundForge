# FundForge 架构与迁移

## 从哪个目录开始

一次请求从 `apps/api/main.py` 注册的蓝图进入。路由读取参数、取得请求会话并返回 HTTP 响应。跨业务流程由 `src/fundforge/application/` 组织，单一业务可以直接调用相应模块。数据库会话在请求结束时关闭。Python SDK 每次调用独立创建会话，业务包不依赖 Flask。

| 要改的功能 | 主要位置 | 对应测试 |
| --- | --- | --- |
| 基金详情和快照 | `data/pipelines/detail.py`、`data/gateway.py`、`data/cache/snapshots.py`、`application/funds.py` | `tests/test_platform.py` |
| 行业标签、持仓归属 | `data/pipelines/industry.py`、`analytics/fund_industry.py` | `tests/test_fund_industry_classification.py` |
| 风险指标 | `analytics/risk/` | `tests/test_risk.py`、`tests/test_platform.py` |
| 回测和策略 | `backtesting/engine.py`、`backtesting/strategies/` | `tests/test_backtest_engine.py` |
| 自选、分组和估值 | `portfolio/`、`data/pipelines/valuation.py` | `tests/test_platform.py` |
| 市场行情、快讯与投研 | `market/`、`data/markets/market.py`、`application/research.py` | `tests/test_platform.py` |

表中业务路径相对于 `src/fundforge/`。Web 端从 `apps/web/src/app/router.ts` 查页面，从 `features/<业务>/api.js` 查请求。工作台导航和对比状态由 Pinia 管理。页面使用哈希路由。`start.sh` 和 `start.bat` 通过 `scripts/dev/api_port.py` 检查 5176，构建 Vue 后由 Flask 同时提供静态文件和同源 API。监听构建 `npm --prefix apps/web run dev` 只更新 dist 文件。数据服务默认仅在本机 3100 提供接口。

## 统一金融数据层

只取行情时可以直接创建 `DataGateway`，无需启动 Web 服务。需要数据库的投研流程使用 `FundForge`。两者共用同一套数据源适配器，SDK 通过 `ff.data` 暴露共享网关。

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

`quote`、`kline` 和 `nav_history` 返回 `success`、`data`、`source`、`failed_sources`、`fallback` 和 `total_count`。失败、空数据或清洗后记录不足会换源。单次查询采用一个来源，不拼接不同复权序列。上游覆盖范围可能不同，使用历史数据前应核对首末日期。AKShare 的东财封装与东财直连可能同时失效。基金完整详情的来源策略见下节，单独的净值来源无法提供完整持仓。

- 沪深北支持 `sh600519`、`600519.SH` 或六位代码，港股支持 `hk00700`、`00700`、`0700.HK`。SDK 报价和 K 线成交量为股，金额和市值以交易币种为单位，涨跌幅为百分点。原股票 HTTP 接口为兼容 Vue，内地成交量继续返回手，K 线日期返回 `YYYYMMDD`。
- 日期范围含两端，返回交易所本地日期 `YYYY-MM-DD`。净值字段为 `net_worth`，按日期升序，缺失日收益保留空值。HTTP 查询示例为 `GET /api/fund/110022/nav-history?startDate=20240101&endDate=20240201`，可传 `snapshot_id`。
- 行情缓存 60 秒，可传 `refresh=True` 跳过读取。采集时间 `update_time` 与报价时间 `data.as_of` 含义不同。`data.kind` 的 `daily_bar` 表示日线快照，`delayed` 表示延迟行情。免费来源不保证实时性。
- `GET /api/stock/<code>/intraday` 对应 SDK 和 MCP 的 `stock_intraday`。按交易所当地日期 `date` 和时间 `time` 返回最近交易日的分钟价 `price` 和该分钟成交量 `volume`。不复权，SDK 用股，HTTP 内地用手，其余用股。沪深北、港股优先腾讯，缺失回退至 yfinance，其他市场使用 yfinance。成功结果缓存 30 秒，行情可能延迟。
- K 线支持 `daily`、`weekly`、`monthly`。复权参数为 `none`、`qfq`（默认）、`hfq`。yfinance 不提供后复权，前复权使用其自动调整口径，标记 `adjustment_basis=yahoo_auto_adjust`。不同供应商的调整因子和周月日期可能不同。

### 全球市场大盘

`DataGateway` 直接提供下表方法，HTTP 仅负责参数转发。默认无需额外令牌。

| Python | GET | 口径 |
| --- | --- | --- |
| `market_sessions()` | `/api/market/sessions` | 交易所常规交易日、午休、提前收市及当地时区。盘前盘后表示常规时段前后，不代表可下单。纽约以当地 04 时至 20 时为观察窗口，其他城市从 06 时至收盘后两小时。日历未覆盖时提示更新。 |
| `world_market(region)` | `/api/market/world?region=asia` | `asia/us/europe/macro`。返回 `price/change/pct`、时间、来源、分时及缺失代码。`points` 每项为 Unix 秒和点位。CNN 评分为 0 到 100，变化按分数计。美债收益率以百分数表示，变化为百分点。 |
| `market_heatmap(market)` | `/api/market/heatmap?market=cn` | `cn/sp500/adr`。A 股 `industries[].stocks[]` 包含代码、名称、涨跌幅（%）、最新价 `price`（元）和市值 `cap`（元），与行业快照同步。中概股按上游国家为中国且在 NASDAQ、NYSE 或 AMEX 上市的股票及存托凭证筛选，不含场外交易。 |
| `market_trends(group)` | `/api/market/trends?group=cn` | `cn` 为百度股市通沪深北成交额（亿元），按日期对齐，最多 60 日。Yahoo Finance 提供近一年 `indices` 指数成交量（股）及 `metals/energy/crops` 期货日线价格，单位见 `unit`。每个 `points` 元素为当地日期与数值，按日期升序，独立缓存 300 秒。缺少的品种列在 `missing`。 |
| `world_news()` | `/api/market/world-news` | 8 个 RSS 频道，按标题去重、UTC 发布时间倒序，保留来源、分类、原文链接和不可用频道。BBC 两个频道共享发布方，MarketWatch 和华尔街日报共享道琼斯传输。 |

TradingView 批量报价，时间为所标周期的起点。Yahoo Finance 提供同一当地交易日的 5 分钟分时和备用报价，部分 A 股再查新浪。Yahoo 缺少分时时使用 TradingView 同日多周期实际开盘点和最新价，只有一个点时不绘线。旧版 `/api/market/index` 和 `/api/market/overview` 对国内数据服务返回的部分指数补充全球报价。报价、分时、新闻、情绪和热力图的缓存分别为 60、120、180、300 和 300 秒，读取失败时最多沿用一天内的成功结果并标记 `stale`。已有客户端可在请求失败时保留上次视图并提示失败。

现货贵金属来自集金号，`/api/market/gold/realtime` 在同一请求中获取现货和金店报价，以昨收计算日变化。中国黄金、周大福标记为 `retail`，页面展示最近一次金店报价及涨跌幅，不请求金价历史。缺少报价时间或价格的条目跳过，缺昨收时涨跌幅为空。期货日变化采用 Yahoo Finance 相邻两条日线收盘价，两个市场的交易日期和品种可能不同。

热力图的 `movers` 按涨跌幅绝对值降序选取有名称的前五只股票，同幅度按市值降序，`leaders` 保留原市值排序。A 股、标普 500 和中概股明细按 TradingView 同一批样本的行业和细分板块分组，`industries` 中的 `stocks` 包含名称、代码、最新价、市值及日涨跌幅。缺少细分板块的股票归入对应行业的「未分类」。两级市值占比均以全体样本为分母，明细不调用独立的板块排行接口。热力图按行业涨跌幅绝对值分配面积，普通视图使用行业大类，放大后按大类和细分行业联合标识绘制全部细分板块，可按大类筛选。持平板块在放大图下方单列。悬浮提示与明细中的市值占比仍按市值计算。热力图预取三个市场，切换时复用各自的结果。红绿各七档，涨跌幅绝对值以 0.25%、0.5%、1%、1.5%、2%、3% 为分界。热力图使用 TradingView 行业分类。按证券类别的发行在外股数乘最新价，避免多股类重复计入整家公司市值。缺少行业、股数、价格或涨跌幅的证券不计入。以股数不变为假设，用各证券当前市值除以 1 加日收益率估算昨收市值，行业涨跌幅为行业当前总市值与估算昨收总市值之比减一。结果属于样本统计，与官方行业指数可能不同。

实现参考 [World Monitor](https://github.com/koala73/worldmonitor) 的多频道聚合、[TradingView Screener](https://github.com/shner-elmo/TradingView-Screener) 的字段选择和 [CNN Fear & Greed](https://github.com/tjdwls101010/CNN-Fear-Greed/blob/main/docs/wiki/architecture.md) 的情绪数据接口。交易日历复用 [exchange_calendars](https://github.com/gerrymanoim/exchange_calendars)，上海按[上交所 2027 年休市安排](https://www.sse.com.cn/disclosure/dealinstruc/closed/c/c_20261224_10842072.shtml)补充。

### 研究列表与详情

`apps/web/src/app/router.ts` 将无代码列表和带代码详情分别注册。列表共用 `features/research/components/ResearchList.vue`，切换列表或筛选条件时取消旧请求。仅在打开详情时挂载详情组件。

| 列表 | 请求与取数规则 | 详情 |
| --- | --- | --- |
| `#/stock` | `GET /api/stock/overview?exchange=all&mode=cap&page=1&page_size=50`。可选 all/sh/sz/bj，cap 按总市值降序，gain 按正涨幅降序。同值按代码升序，每页 20、50 或 100 只 | `#/stock/:code` |
| `#/fund` | `GET /api/fund/rankings?category=gp&period=1m&page=1&page_size=20`。变更类型或周期重新取第一页，沿用服务返回顺序，同时展示 `daily_return` 和多个周期的收益率 | `#/fund/:code` |

沪深个股列表从 TradingView 热力图取代码与行业，腾讯批量报价提供同一条记录的总市值、最新价与涨跌幅，按个股报价口径将亿元换为元。行情缺失的沪深股票计入 `excluded`，不以热力图权重代替总市值。新浪提供北交所行情。沪深与北交所分别缓存五分钟，按代码去重。行业涨跌沿用热力图口径，新浪未提供行业。返回各交易所数量 `counts`、缺失市场 `missing`、当前筛选总数 `total` 及实际页码 `page`。市值从元换算成亿元，涨跌幅和基金收益率已按百分数返回。缺失值保留为空，页面显示破折号。

### 股票研究接口

`DataGateway.search_stocks("Toyota", limit=20)`、`FundForge.search_stocks` 和 MCP 工具 `search_stocks` 共享搜索实现。HTTP 调用 `GET /api/stock/search?q=Toyota`，返回含 `symbol`、`name`、`market`、`exchange` 和 `source` 的数组。内地股票搜索和报价可附带 `board`，标明沪市主板、深市主板、创业板、科创板或北交所。完整内地代码支持前缀和后缀，按交易所和六位代码精确匹配。名称搜索保留同名的不同上市地。东财建议为空或失败时回退腾讯，英文代码或名称并行查询 Yahoo，本地语言无匹配也尝试 Yahoo。按标准交易代码去重，保留不同上市地，成功结果缓存 10 分钟。无匹配或全部不可用时返回空数组，页面仍可按代码直达。

Vue 详情路由 `#/stock/:code` 并发调用各单项接口，切换股票会取消旧请求，单个来源失败可单独重试。报价只在页面可见时每分钟刷新。财务明细按所选报表独立查询，允许只披露部分报表的期次显示。详情聚合接口继续供希望一次获取全部板块的客户端使用。

Python、MCP 使用同名能力。HTTP 使用 `GET /api/stock/<code>/<路径>`。报价和 K 线沿用 `quote` 和 `kline`。单项方法支持 `source="auto"` 或指定下表中的来源标识，指定后只查该渠道。HTTP 用 `?source=nasdaq&refresh=1`。缓存按代码、参数和来源隔离，Python 用 `refresh=True` 刷新。

| Python 示例 | 路径 | 输出及缓存 |
| --- | --- | --- |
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
| `tradingview`、`stockanalysis` | 前者提供映射交易所的报价、行业和估值，后者提供最近五年窗口内日线、年度及单季财报和分红。映射分别见 `data/providers/tradingview/equity.py` 和 `data/providers/stockanalysis/equity.py`，覆盖日、德、英、法、加、澳、印等市场，具体证券可用性取决于上游 |

- `sections` 各项保留独立的 `source`、`upstream`、`failed_sources` 和采集时间。至少一项可用时聚合返回成功，部分缺失时 `partial=true`，详见 `missing`。AKShare 是调用库，`akshare_sina` 的上游仍是新浪。不同网站也可能共享底层交易所或财报供应商。免费接口有延迟、限流、地域和历史深度差异，使用或再分发前请核对各来源的授权范围。
- `period` 可选全年 `annual`、单季 `quarterly`，单独查沪深北港财报还可选会计年度累计 `ytd`。`statement` 选 `income`、`balance_sheet`、`cash_flow` 或 `all`。按 `period_end` 倒序，`limit` 为 1 至 20 的上限。三表同时查询时只保留同一来源、报告期和币种均匹配的期次。缺失字段为 null，`reported_at` 缺失时不能用报告期末推定当时已披露。
- 报表金额使用报告币种基本单位，每股收益按股，资本支出和已付股利为负值。港股区分港元和人民币柜台，例如 `1211.HK` 和 `81211.HK`。交易币种、报表币种和股利币种分别记录，不自动换汇。估值直接取供应商口径，`pe_reported` 不保证是滚动市盈率，`dividend_yield_pct` 为百分点。上游会计分类和复权口径可能不同。
- 分红按除息日闭区间查询，可能包含未来已公告事件。A 股每十股派息除以十，港仙和美分换算为元。Yahoo 和 Stock Analysis 标为 `provider_split_adjusted`，其他渠道按来源披露值返回。没有有效事件时会继续换源，全部为空时无法区分未分红与源不可用。Stock Analysis 以前复权收盘价与原收盘价的比值调整日线，标记 `adjusted_close_ratio`，不提供后复权。

### 公募研究接口

`DataGateway` 与 `FundForge` 共享下列方法。详情分别用 `fund_detail` 与 `get_detail`。Vue 通过 Flask 调用，定时任务可在没有 HTTP 服务时直接导入 Python 包。集思录和巨潮接口供单独查询。

| Python 示例 | HTTP GET | 返回范围 |
| --- | --- | --- |
| `filings("110022")` | `/api/fund/110022/filings` | 证监会公募披露页的基金概况、近期日报和 PDF 原文链接 |
| `holdings("110022", "2025-12-31")` | `/api/fund/110022/holdings?report_date=2025-12-31` | 一个报告期的股票、债券、底层基金。同花顺还提供行业与历期配置。东财移动接口提供最近披露，历史表仅补股票和债券 |
| `rankings("gp", "1y", page_size=20)` | `/api/fund/rankings?category=gp&period=1y&page_size=20` | 分页排行、来源和该来源样本总数 |
| `qdii("A")` | `/api/fund/qdii?region=A` | 集思录公开 A 或 E 分组的价格、净值、估值和溢价率，匿名接口只覆盖部分产品 |
| `institutional_holdings("20240930", "stock")` | `/api/fund/institutional-holdings?report_date=20240930&scope=stock` | AKShare 调用巨潮，按季度汇总全市场基金持有的股票或行业，按基金覆盖数降序。可选 `stock` 或 `industry`，上限 500 行 |

- [证监会公募基金披露平台](https://eid.csrc.gov.cn/fund/disclose/index.html)的文件按主基金归集，`primary_code` 为主代码，`basic_info.fund_code` 为查询份额。日报优先读精确匹配的份额表，禁止将其他份额净值填入当前序列。详情中的 `regulatory.recent` 对同日数据计算 `difference`（历史序列单位净值减披露单位净值），缺一方时不计算。只提供披露页所列文件，不批量下载 PDF。近期披露可以补充最新净值显示，不会写入历史净值序列。净值历史中可选 `cumulative_nav` 按日期对应累计净值，回测继续使用 `net_worth`。
- `data/cache/fund_cache.py` 管理共享写入，缺失的档案字段和空序列不会清掉已有数据。披露持仓由 `data/cache/disclosures.py` 归档至 SQLite 的 `fund_disclosure`，主键为基金代码、报告期、来源。迁移 `0003_fund_disclosure` 随 `init_db` 执行。已获取持仓独立于 24 小时的详情快照，查询指定日期时若所有候选源都失败可读取同一期存档，响应含 `cached=true` 和 UTC 采集时间。指定来源时只读该来源。未指定报告期的持仓接口只返回在线结果。
- 持仓和排行的来源参数为 `auto`、`ths` 或 `eastmoney`。指定报告期无明细时返回失败，禁止用最新一期代替。报告日是持仓截止日，不能视作公告日。披露可能只有重仓部分。持仓 `ratio`、收益、费率和溢价按百分数返回，1.2 表示 1.2%。`market_value_10k_cny` 为万元，`quantity_10k` 为万股或万份，缺失值保留空值。
- 排行类别支持 `all/gp/hh/zq/zs/qdii/lof/fof`，FOF 使用东财。周期支持 `1m/3m/6m/1y/2y/3y/ytd/since`。每页 1 至 500 行。首次可自动选源，下一页传入首次响应中的 `source`。各站对指数、场内产品及份额类别的划分不同，禁止合并不同来源的名次。Vue 和 ETF 业绩采集均固定同一批次的来源。
- 详情用 `_data_source.sections` 标明各模块上游，`missing` 列出缺失的主要模块。`peer_performance` 分阶段、年度、季度给出涨幅、同类均值、名次及样本数。`fees_pct` 区分管理、托管、销售服务及最高申赎费。申购门槛和状态可能因渠道变化。`dividends.cash_per_10` 为每十份现金分红。
- `money_market` 保存最多 90 个披露日的万份收益（元）及七日年化（%）。基金估值与正式净值分开，新浪估值时间晚于净值日时才补入实时估值。缺少普通单位净值时不构造虚拟序列。
- 同花顺、东方财富、新浪、巨潮、集思录按实际站点区分。天天基金、基金移动接口和 AKShare 东财封装共用东财上游，数据桥是传输层。多条请求路径无法消除同一上游的故障。`public_funds.get` 使用有界进程缓存，连续三次连接失败、403、429 或服务端错误后对该主机冷却 60 秒。
- 对照了[天天基金详情](https://fund.eastmoney.com/110022.html)、[laicai 的持仓解析](https://github.com/SnowWarri0r/laicai/blob/d63e786/services/fund_holdings.py)、[real-time-fund 的移动端持仓和新浪估值](https://github.com/hzm0321/real-time-fund/blob/1a02c83/app/api/fund.js)与 [daily_stock_analysis 的失败冷却](https://github.com/ZhuLinsen/daily_stock_analysis/blob/80f0582/data_provider/efinance_fetcher.py)。

### 风险与收益口径

SDK 和 MCP 共用以下离线接口。净值点含 `date`、`nav` 或 `net_worth`，传入 `as_of` 时包含当天。年利率、权重和冲击以小数输入，收益、回撤、波动率和概率按百分数输出，比率无量纲。分母为零时比率为空。默认一年 252 期，无风险年利率 0.02，目标年利率 0。周度和月度数据需显式设置 `periods_per_year`。默认按相邻有效观测计算，不插值。单期绝对变动超过 50% 的日期列在 `methodology.extreme_dates`。

- `analyze_performance` 用 N 个净值的 N−1 个简单收益。复合年化为末初比的 P/(N−1) 次方减一，P 是每年期数。年化波动率为总体标准差乘 √P。[夏普比率](https://web.stanford.edu/~wfsharpe/art/sr/sr.htm)采用每期超额收益均值除以总体标准差再乘 √P，无风险利率按年利率除以 P。兼容字段 `legacy_sharpe_ratio` 仅保留复合年化减无风险利率的分子定义。下行偏差对低于目标的部分平方，按全部收益期求平均后年化开方。Sortino 和 Omega 使用同一目标。滚动收益按 window 期计算。
- `analyze_drawdowns` 以非正数返回相对历史高点的回撤。前十段按深度排序，平均回撤取各段最深值的均值，水下时间占比按观测点统计，恢复耗时从谷底计至首次回到前高，未恢复时为空。兼容摘要 `risk_metrics` 的 max_drawdown_* 仍为正幅度，默认以最新净值日向前取自然月，日频一年和三年年化至少需要 200 和 600 个收益期。基金详情、缓存和对比按当前计算模块重算，数据库仅保留原有摘要列。
- `analyze_tail_risk` 将 n 个收益从低到高排列，取最差 k = ceil(n × (1−置信度)) 期。VaR 是第 k 个收益的相反数，CVaR 是这 k 期平均收益的相反数，全为盈利时可为负。区间为一个观测期，周月按收益结束日归组，含不完整周月。历史尾部估计不能作为未来损失上限。
- `analyze_benchmark` 和 `analyze_diversification` 要求同币种同口径输入，先对齐共同净值日。基准由调用方提供，Alpha 为超额收益回归截距乘 P，捕获率为基准上涨或下跌期双方收益之和的比。组合采用固定非负权重，年化总体协方差使用小数平方。边际贡献为协方差矩阵乘权重后除以组合波动，乘单项权重得到分项贡献，单位为波动率百分点。组合无波动时贡献为空。
- `stress_test_portfolio` 用期初金额乘各资产总冲击，或在指定首末日按买入持有回放，缺失日期报错。`analyze_fund_risk` 读取已提供的基金详情，规模分位为不高于最新规模的有效样本占比。报告年龄从报告期末起算，前十披露占比不代表全部持仓。账本 `valuation_quality` 标明成本代替的数量和金额，有代替时集中度与股票覆盖率为空。

`basis="unit"` 使用单位净值，`adjusted` 要求调用者已将复权值放入输入净值列，`reinvest` 按除息日每份现金 `cash_dividend` 以当日净值再投。集成基金详情按除息日匹配每十份派息，匹配到时自动采用再投口径，不改写原净值。缺失分红、拆分、汇率不会自动补齐。累计净值不作为复权净值。

回测按单位净值成交。卖出按持仓比例释放成本，指定批次时按该批成本释放。累计盈亏除以截至当时的最大净投入（初始资金减历史最低交易后现金）得到投入收益率，除以初始总资金得到计划收益率。跨策略比较优先看计划收益。按完整回测自然日数和 365.25 天复合年化，少于 30 天不提供年化。回撤从初始资金起算，含现金与首日费用。定盈计划触发条件仍按本轮收益判断。

### 同类基金对比

`GET /api/fund/comparison?codes=005628,002289&period=1y` 与 `FundForge.compare_peers(["005628", "002289"], "1y")` 共用 `application/comparison.py`。添加候选时用 `validate=1` 只按份额代码核验分类。股票型、混合型、债券型、FOF 按大类，指数型和 QDII 还需类型标签一致。拒绝货币基金、未知分类与混合类型。原 `FundForge.compare` 仍返回逐基详情，多只基金同样检查类型。

`analytics/comparison.py` 取 2 至 5 只基金的共同净值日，按最后共同日期向前取 1m、3m、6m、1y 或 3y。返回实际 `dates` 和各代码的 `series`。单位净值相对共同首日计算涨跌，回撤相对区间内截至该日的最高值，最大回撤为回撤序列最低值。百分数未计分红再投资，缺少共同日期时不填零。

共同日期间的收益率序列有至少 10 项时，按每年 252 期计算年化波动率（总体标准差）、下行波动率（负收益平方和除以全部期数后开方，再年化）及夏普比率（算术平均收益年化减 2% 后除以年化波动率）。零波动时夏普为空。长假或缺报形成的多日间隔按一次观测计算。

`disclosures=1` 或 SDK 的 `disclosures=True` 独立返回 `profiles` 和 `pairs`，不随净值区间变化。通过 `DataGateway.fetch_detail` 并发读取各基金资料，缺失值保留为空。净资产使用最近八期资产配置里的亿元金额。持有费率仅在管理、托管、销售服务费齐全时求和，申购和赎回费展示上限。行业取披露的行业占净值比例。重合度按报告期相同的前十大股票代码匹配，逐只取两边较小权重再求和，单位为净值百分比，不对前十权重归一化。无股票、报告期不一致、缺少权重或日期时给出原因，不推断全仓重合度。

### 本地资产账本

同源 `GET /api/ledgers` 对应 `FundForge.list_ledgers()`。用 `POST /api/ledgers` 提交 `name` 和完整的 `positions` 数组。每行含 `kind`、`name`、`units`，基金和 A 股分别用 `fund`、`stock`，另填六位字符串 `code` 与单位成本 `cost`。现金用 `cash`，数量为人民币余额。修改时携带 `id` 和 `revision`，版本冲突返回 409。SDK 和 MCP 的 `save_ledger` 使用 `ledger_id` 指定已有账本。持仓以整本快照存入 SQLite，不会执行交易。

`GET /api/ledgers/<id>?penetrate=1` 对应 `analyze_ledger(ledger_id, penetrate=True)`。市值按数量乘单价计算，股票使用行情价，返回相对昨收的日涨跌幅 `change_pct`（百分点，缺失时不显示数值），基金当日净值涨跌幅优先，尚未公布时使用估算并返回 `estimated=true`。按上海日期取上交所当天或最近交易日。东财缺当日估算时补新浪估算，估算日期须匹配交易日且晚于公布净值日才用估算价计算市值。仅有旧净值时按该净值计算市值，日涨跌幅留空。缺少报价标记成本代替。敞口按股票代码合并，金额为直接持股市值加各基金市值乘以披露比例，分母为包含现金的总资产。报告期和披露来源逐只保留，无法识别的部分不分配。

### 账户净值与交易流水

- `GET /api/ledgers/<id>/transactions` 或 `get_transactions(ledger_id)` 返回 `book` 和按交易日期倒序的 `transactions`。写入 `POST` 同路径，传 `revision`、`action`、`entries`。普通操作每次一条，SDK 和 MCP 用 `record_transaction(ledger_id, revision, entry, action="record")`。版本冲突返回 409，重新加载后核对再提交。所有记录仅用于本地记账。
- 每笔含账本内唯一的字符串 `id`、上海日期 `tradeDate`、`kind`、`type` 和名称 `fundName`。为兼容旧记录，股票也用 `fundCode` 表示代码。基金和股票用 `buy` 或 `sell`，单价 `nav`，买入传不含费用的 `amount`，卖出传 `share`，另列非负费用 `fee`。买入按含费用的加权平均成本入账，卖出保持单位成本。补录若影响后续买卖成本或造成余额不足会被拒绝。现金按名称区分，`deposit`、`withdraw` 和 `dividend` 的 `amount` 均填正数。买卖指定 `cashAccount` 时走内部余额，否则买入金额加费用为净流入，卖出净额为流出。分红计入账户收益。开始记账或保存估值后，直接编辑份额产生当日 `transfer`，按收盘市值计外部流量。
- 基金挂单用 `status=pending`，`settle` 提交原编号、相同交易日与公布净值，`cancel` 只提交编号。挂单和撤单均不参与核算。浏览器用 `migrate` 导入已有账本的独立基金记录，按编号及内容去重，不改变当前持仓，撤单保留编号防止再次导入。旧版补入和文件替换分别用 `merge`、`restore` 加完整 `positions`，不能修改非基金资产。单独替换基金不能破坏与现金、实物调整的关联。
- `GET /api/ledgers/<id>/performance` 或 `analyze_portfolio_performance(ledger_id, opening_date="", refresh=True)` 从当前余额反向扣除已结算的数量变化，保留已清仓资产。推算有期初余额时先返回 `opening_required` 和 `opening`，传入早于首笔交易的期初估值日确认。推算余额未变且日期仍有效时沿用已确认日期。历史股票用不复权收盘价，基金用单位净值，现金按面值，需自行记入分红。缺少期初或流水日所需报价时停止核算，其他日期仅保留当时持有资产都有报价的观测，返回 `as_of` 和警告。SQLite 按账本保留最近一次成功报告，`refresh=0` 可读取同版本报告。计算期间版本变化会拒绝写入。
- `calculate_twr(points)` 输入日期递增的 `date/value/flow`，取每日收盘市值和外部净流入。首日无流量时将市值作为初始投入。前期有余额时各期因子为 `(期末市值 − 当期净流入) / 前期市值`，从空仓投入时为 `市值 / 净投入`。逐期连乘得到单位净值。累计损益为期末市值减累计净投入。风险按首日收盘后的净值变化计算，采用每年 252 期、无风险年利率 2%，估值稀疏时省略日频年化指标。首日成交费用进入累计 TWR。
- `contributions` 按逐期持仓市值变化扣除每项资产的资金进出，还原含费用损益。分红计入收款现金账户。将各资产损益除以上期账户市值（空仓重新投入时用净流入），与同期账户收益率的协方差除以账户收益率方差，得到风险占比。占比乘以年化波动率得到波动贡献，方差为零时占比留空。期末市值为零的历史资产仍计入。
- `calculate_xirr(flows)` 接收投资者视角的 `date/amount`，投入负、回款正，期末市值作为回款，合并同日金额，以实际天数除以 365 折现。以对数利率区间 [-36, 36] 搜索并二分求根。缺少异日正负流量、未找到根或检出多根时返回空值及原因，非传统现金流的有限扫描可能漏掉相邻根。TWR、XIRR 和风险收益率均输出百分比。

### MCP 和自动化

Agent、其他 Python 项目和定时任务直接调用上述接口。MCP 客户端以仓库为工作目录启动 `uv run --frozen --extra mcp fundforge-mcp`。其他工作目录可用以下客户端配置，替换为实际仓库路径。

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

工具包括 `fund_filings`、`fund_holdings`、`fund_rankings`、`qdii`、`institutional_holdings`、`search_funds`、`fund_detail`、`nav_history`、`search_stocks`、`quote`、`kline`、`company_profile`、`financial_statements`、`valuation`、`dividends`、`stock_detail`、`compare`、`backtest` 和 `research_dashboard`。详情会记录快照，对比可能写入缓存。测试时通过 `FUNDFORGE_HOME` 隔离运行目录，如已配置 `FUNDFORGE_DATABASE_URL` 也要切换到测试库。使用 `uv run --frozen --extra mcp pytest` 验证。

## 数据流

基金详情经 `load_detail` 和 `fetch_detail` 选择来源。根目录的 `FUND_DEFAULT_SOURCE` 指定默认策略，单次请求可传 `source`。

| 值 | 行为 |
| --- | --- |
| `integrated` | 默认，按字段汇总同花顺、东财和证监会，新浪补充估值。上游均不可用时优先读取 24 小时内的研究快照并保留采集时间 |
| `ths` | 仅在线请求同花顺。没有东财的分红拆分、经理雷达等补充字段 |
| `legacy` | Python 直接请求天天基金及东方财富，取不到详情时查询本地记录 |
| `data_service` | 调用 TypeScript 服务并映射到统一详情结构，失败返回明确错误 |
| `auto` | 先检查数据服务返回的基本信息、估值、净值、持仓、风险、收益和配置，未通过时切换到 Python 来源 |

返回值的 `_data_source` 说明实际来源和降级情况。`_snapshot` 提供 ID、采集时间、净值日期及来源。详情以压缩 JSON 写入 SQLite，保留 24 小时，写入新记录时清理过期记录。SDK 和回测可传入 `snapshot_id` 复用该数据，过期或基金代码不匹配时返回 409。

净值清洗在 `core/nav.py` 完成。风险与回测使用相同的有效交易日和正净值，同日多条记录取最后一条有效值。调用历史风险计算时可显式传入 `as_of`。策略回归样本覆盖 420 天、12 种策略。

```python
from fundforge import FundForge

ff = FundForge()
detail = ff.get_detail("000001", source="auto")
pinned = ff.snapshot("000001", detail["_snapshot"]["id"])
metrics = ff.risk_metrics(pinned["net_worth_trend"])
```

## 运行时存储

`src/fundforge/core/settings.py` 统一定义路径。API、SDK 和 Alembic 初始化数据库时都会创建以下目录。源码中的 `src/fundforge/data/` 只存放数据处理代码。

| 位置 | 用途 |
| --- | --- |
| `storage/database/funds.db` | SQLite 主数据库 |
| `storage/cache/` | 可重建的 `fund_list.json`、`stock_list.json` 和 `sector_rank.json` |
| `storage/backups/` | 单独存放备份，应用不会自动执行定时备份 |

## 从旧目录升级

1. 停止原有 API、定时任务与数据服务。完整备份数据库和配置。若存在 SQLite WAL 文件，请在进程退出后使用 SQLite 备份接口制作一致性副本。
2. 将 Python 配置放到根目录 `.env`，将数据服务配置放到 `services/data-bridge/.env`。把主库移至 `storage/database/funds.db`，历史备份单独放在 `storage/backups/`。缓存可按上表改名后移入，也可重新生成。已有 Docker 部署需要在启动前将原卷中的主库复制到新卷的 `database/funds.db`，并确保容器用户（UID 5678）有读写权限。应用不会探测或自动导入旧路径。已迁移的工作区请勿重复覆盖。密钥只存在本地配置中。
3. 按根目录 README 安装并启动。首次启动创建缺失表并执行 Alembic 增量升级。历史迁移版本号继续兼容旧数据库，不清空已有记录。可执行 `uv run --frozen alembic current` 查看版本。使用 `FUNDFORGE_HOME` 可指定单独的配置、数据和静态文件根目录，应在进程启动前设置。测试可用 `FUNDFORGE_DATABASE_URL` 指向独立 SQLite 文件。
4. 验证自选分组、详情和历史净值。需要回滚时停止新服务，保留升级后的数据副本，将升级前的一致性备份与对应旧版本代码、配置一起恢复。新写入内容不会自动合并回旧库。容器的命名卷需要单独备份，普通停机使用 `docker compose -f deploy/compose.yaml down`，避免删除卷。

## 已移除入口

- 旧目录、启动文件和导入路径已删除。应用使用 `fundforge-api` 启动，脚本用 `from fundforge import FundForge`。
- Flask 的 `/api/data-service/*` 透传接口已删除。内部调用直接使用数据服务的 `/api/*`，例如开发环境的 `http://127.0.0.1:3100/api/health`。容器内使用 `http://data-bridge:3100/api`，默认只在 Compose 网络内可见。
- 通用东方财富转发入口 `/api/eastmoney/*` 已删除。工作台通过 `/api/market/` 和 `/api/stock/` 下的业务接口访问行情。完整清单见 [routes.txt](../../tests/fixtures/routes.txt)。
- 原单指数分时接口 `/api/market/sse` 已合并到 `/api/market/indices/intraday`，上证数据位于 `data.sh`。

## 在线投研看板

投研看板在当前标签页用 `sessionStorage` 缓存完整结果。市场情绪有效 1 分钟，ETF 成交有效 5 分钟，指数主题、分类表现和榜单交集有效 30 分钟。交集按类别和周期隔离。过期先展示再后台更新，页面隐藏时延至可见后更新，满 24 小时弃用。手动刷新可跳过有效期，同一查询复用在途请求。更新失败或数据不完整时保留上次结果和时间。

下表路径以 `/api/research` 开头。接口无需数据库会话，排行用 `fresh=True` 跳过 HTTP 响应缓存，保留上游失败冷却。上游失败时显示缺失的分类或空结果，禁止用历史记录补齐。

| GET 路径 | 返回范围 |
| --- | --- |
| `/fund-dashboard`、`/market-stats` | 每类近一年收益前 100 个份额的各期有效收益中位数、近一月正收益占比及来源。前者含分组明细，`limit` 只影响明细 |
| `/ranking-overlap` | `category=gp/hh/zs/zq/qdii/fof`，`period=1m/3m/6m` 与近一年榜各取前 100，按份额代码匹配，保留各榜名次和净值日。同源两期无法取齐时返回 503 |
| `/pulse` | `market_pulse` 取上海时间 09:25 起当日及此前共五个交易日。封板率为涨停家数除以涨停与炸板家数之和，分母为零或任一池缺失时为空。行业轮动统计各日涨停家数。股池额外提供连板数、开板次数、触板或封板时刻、成交额与封单额（元）、换手率（%）。大笔买入、卖出、火箭发射与高台跳水各取最新最多 100 条，按时刻倒序合并，时间不含日期。缺失类型见 `missing_events`。 |
| `/industry-performance` | 指数型年榜前 500 条中可由基金名称识别的主题分组，不能推断实际持仓行业 |
| `/etf-tracking` | 最多 800 条场内报价，按成交额降序展示，缺失的换手率和折溢价率不补零 |
| `/dashboard` | SDK、MCP 同用的在线汇总，含分类、主题、ETF。跨期比较单独调用 `FundForge.ranking_overlap` |

旧的 `POST /api/research/rebuild-industry-performance` 和对应后台任务已移除。看板不再创建或维护 `fund_industry_performance` 和 `fund_etf_tracking`，已有数据库中的表和历史数据不做删除。
