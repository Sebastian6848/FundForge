# FundForge 开发指引

FundForge 是本地运行的多资产管理与市场研究工作台，支持市场行情、基金查询与对比、自选与持仓、投研和历史回测。Vue 工作台和 Python SDK 共用 Python 业务逻辑。默认数据库为 SQLite，行情和基金数据可由 Python 直接获取，也可经 TypeScript 数据服务获取。

**维护要求：每次大幅变更代码后，必须在同一批变更中更新本文件。** 涉及目录迁移、模块拆分、功能增删、入口或调用链变化、数据存储、配置、启动和测试方式调整时，逐项核对下方索引。删除失效路径，补上新入口、依赖和验证方式。提交前用实际代码和命令核实，交付时说明更新了哪些指引。

## 目录维护规则

- 一个目录只承担一组相关职责。增加文件前核对下方[完整文件树](#完整文件树)，发现多个独立职责时按业务拆分。禁止把不相关实现持续平铺在根目录、公共目录或单一业务目录中。
- 每个来源在 `src/fundforge/data/providers/<来源>/` 下独立维护，源外代码只从该目录的 `api.py` 导入能力。来源内部维护 URL、请求头、分页、字段映射、单位转换和特有错误处理。不要让业务代码解析上游原始响应。Python 直连和 TypeScript 数据服务是独立实现，按实际调用链定位。
- 通用清洗归 `data/cleaning/`，缓存和快照归 `data/cache/`，跨源选择归 `data/funds/` 与 `data/markets/`，批处理和写入流程归 `data/pipelines/`。来源之间禁止互相导入内部实现。详见[数据层维护约定](src/fundforge/data/AGENTS.md)。
- 移动文件时同步更新调用方、测试、文档和打包配置。增删或改名后运行 `python3 scripts/update_tree.py`，交付前运行 `python3 scripts/update_tree.py --check`。脚本只更新末尾标记内的文件树，职责和入口需人工核实。
- Vue 基金组件按 `profile/`、`performance/`、`holdings/` 组织，页面入口保留在 `funds/components/`。Flask 路由按 `instruments/`、`analysis/`、`workspace/` 组织，系统入口位于路由根目录。回测策略按 `allocation/`、`investment/`、`timing/`、`trading/` 组织，共用周期规则在 `strategies/base.py`。

## 投研能力边界

**任何一个核心投研能力，都应该能够脱离 Web、Flask 和 LLM 独立运行。** Vue 经 HTTP、Agent 和定时任务经 Python SDK、MCP 客户端经本地 stdio 复用同一套 Python 能力。测试和第三方项目可以直接导入 `from fundforge import DataGateway, FundForge`。

- 业务取数统一经 `src/fundforge/data/gateway.py` 的 `DataGateway` 或共享实例 `gateway`。数据源选择、字段映射、清洗、缓存和刷新放在数据层。路由只处理 HTTP 输入、会话和输出。新能力先验证无 Web 运行，再接入各调用端。
- 新来源按能力接入，区分独立上游与同一上游的不同封装。报价与 K 线按股计量，日期按交易所当地日期，基金使用单位净值。复权、周期和单位必须明确，源异常、空结果、无效值、切换与快照隔离需有离线样例。详见 [数据契约](docs/architecture/fundforge.md#统一金融数据层)。

## 先定位任务

从仓库根目录执行命令。开始前用 `git status -sb` 识别已有修改，保留用户的工作。按问题选择入口，通常无需通读整个仓库。

- **页面或交互**　从 `apps/web/src/app/router.ts` 找页面，再查对应组件和 `features/<业务>/api.js`。导航、基金选择和对比状态查 `app/workspace.ts`。
- **接口或字段**　从 `tests/fixtures/routes.txt` 查 HTTP 方法和路径，再到 `apps/api/routes/` 查处理函数。沿导入追到 Python 业务模块。若上游字段异常，再查数据源和映射。
- **计算结果**　从 `src/fundforge/sdk.py` 的 `FundForge` 或下表对应的业务函数进入。风险、收益和交易计算应由 SDK 与 HTTP 共用。
- **刷新卡住或数据过期**　先区分浏览器本地状态、服务缓存与数据库快照，再检查对应层的更新时间和错误。

## 功能与代码位置

表内三列路径分别相对于 `apps/web/src/features/`、`apps/api/routes/`、`src/fundforge/`。前端列中省略路径的组件位于对应业务的 `components/` 下。

| 功能 | 前端目录与入口 | Flask 路由文件 | Python 业务入口 |
| --- | --- | --- | --- |
| 全球行情、情绪、热力图、贵金属、成交额、新闻与板块 | `market/Dashboard.vue`、`MarketOverview.vue`、`components/overview/` | `instruments/overview.py` | `data/markets/market.py`、`data/markets/overview.py`、`data/markets/dashboard/`、`data/markets/news.py` |
| 个股报价、分时、K 线 | `market/components/StockPopup.vue`、`stocks/PriceChart.vue` | `instruments/market.py` | `data/markets/market.py`、`data/cleaning/series.py`、`data/markets/prices.py` |
| 搜索、基金详情、净值图、持仓明细 | `funds/components/FundSearch.vue`、`FundDetail.vue`、`FundResearch.vue`、`performance/FundChart.vue`、`holdings/FundPortfolio.vue` | `instruments/funds.py` | `data/funds/search.py`、`data/pipelines/detail.py`、`application/funds.py`、`data/pipelines/fund_storage.py` |
| 股票搜索、公司资料、财报、估值、现金分红、个股综合详情 | `../shared/components/InstrumentSearch.vue`、`stocks/StockResearch.vue`、`stocks/Financials.vue`、`stocks/api.js` | `instruments/market.py` | `data/markets/equities.py`、`data/providers/` |
| 基金对比 | `research/components/ResearchList.vue` 的对比页签承载 `comparison/components/FundComparison.vue`，请求复用 `funds/api.js` | `instruments/funds.py` | `application/comparison.py`、`analytics/comparison.py` |
| 自选、分组、排序、估值刷新 | `watchlist/components/FundWatchlist.vue`、`FundListItems.vue` | `workspace/watchlist.py` | `portfolio/watchlist.py`、`data/pipelines/valuation.py` |
| 资产账本、估值、股票穿透 | `portfolio/components/AssetLedger.vue`、`LedgerEditor.vue`、`portfolio/api.js` | `workspace/ledgers.py` | `portfolio/ledgers.py`、`portfolio/exposure.py` |
| 市场情绪、涨跌停与炸板、异动、行业轮动 | `research/components/pulse/MarketPulse.vue` | `workspace/research.py` | `data/markets/pulse.py` |
| 账本内基金估值与交易 | `portfolio/components/FundRealtime.vue`、`portfolio/positions.js`，复用 `funds/api.js` | `instruments/funds.py`、`workspace/ledgers.py` | `portfolio/ledgers.py` 保存份额和成本，`portfolio/account/journal.py` 保存交易记录与挂单 |
| 流水与收益 | `portfolio/components/account/AccountView.vue`、`migration.js` | `workspace/ledgers.py` | `portfolio/account/performance.py` 重建持仓，`analytics/account/returns.py` 计算 TWR 与 XIRR |
| 投研、跨期榜单、指数主题、ETF 成交 | `research/components/ResearchDashboard.vue`、`GroupAnalysis.vue`、`RankingOverlap.vue` | `workspace/research.py` | `application/research.py`、`market/dashboard.py`、`market/etf.py`、`market/industry.py` |
| 策略回测 | `backtesting/StrategyLab.vue`、`FundBacktest.vue` | `analysis/backtesting.py` | `backtesting/service.py` 组织输入，`backtesting/engine.py` 分派策略，`backtesting/strategies/` 实现交易规则 |

## 目录职责与调用链

### 应用入口

- [产品使命](mission.md) 定义四个工作台。`app/WorkspaceLayout.vue` 在资产管理下仅展示资产账本，基金估值与交易在账本内，市场大盘、股基研究、投研看板与回测归入市场研究。基金对比位于基金研究内。Agent 投研助手、自动化监控仅展示筹备状态。默认路由仍为市场大盘。

- `src/fundforge/sdk.py` 的 `FundForge` 提供基金详情、对比、回测、风险和投研看板。`src/fundforge/mcp_server.py` 注册本地工具，使用 `uv run --frozen --extra mcp fundforge-mcp` 启动。MCP 使用标准输入输出，日志走标准错误。

- `apps/web/src/` 中 `main.js` 和 `App.vue` 启动 Vue 3。哈希路由与 Pinia 状态在 `app/`，布局见 `app/WorkspaceLayout.vue`。全局样式见 `style.css`、`app/workspace.css`，公共组件、图表注册、Axios 客户端分别在 `shared/components/`、`shared/charts.js`、`shared/api/client.js`。构建配置见 `apps/web/vite.config.js`。
- `apps/api/server.py` 启动服务，`main.py` 的 `create_app` 注册蓝图和错误处理，`dependencies.py` 管理请求数据库会话，`routes/system.py` 提供首页。路由负责 HTTP 参数和响应，跨模块用例放在 `src/fundforge/application/`。业务包保持独立于 Flask。

- 账本基金页由 `features/portfolio/components/FundRealtime.vue` 组织。`realtime/` 中 `quotes.js` 与 `FundTrend.vue` 处理行情与小图，`useTrades.js` 和 `settlement.js` 管理交易、清仓和逐笔结算，`useLedgerBackup.js` 负责导入导出，搜索与分组见 `useFundSearch.js` 和 `useFundGroups.js`。自选列表与估值由 `features/watchlist/store.js` 管理，基金详情增删自选后刷新同一 Pinia 实例。基金交易日按上海时区处理，见 `shared/dates.js`。外链和图表提示的文本处理见 `shared/content.js`。
- `features/backtesting/strategies.js` 管理策略卡、表单初值和请求字段。定盈与年度翻倍定投免手续费，配置返回实际费率。普通翻倍定投沿用输入费率。自定义均线窗口为正整数。KPI 分析复用定额策略。
- Flask 工作台与接口同源。写请求携带 Origin 时校验来源，`apps/api/dependencies.py::json_object` 校验自选和回测的请求体。数据服务未配置 `CORS_ORIGIN` 时默认不允许跨域读取。

### Python 业务与存储

以下路径相对于 `src/fundforge/`。

- **基金详情**　`DataGateway.fund_detail` → `data/pipelines/detail.py::load_detail` → `DataGateway.fetch_detail` → `data/funds/detail_sources.py` → 数据源 → `data/cache/snapshots.py`。请求的 `source` 优先于 `FUND_DEFAULT_SOURCE`。默认 `integrated` 汇总东财、同花顺与证监会披露并用新浪补充估值，`ths` 限定同花顺，`legacy` 保留 Python 原有东财路径，`data_service` 指定数据服务，`auto` 优先数据服务并在失败或质量不足时回退。排查时查看响应中的 `_data_source` 和 `_snapshot`。
- **基金与个股明细表**　`apps/web/src/shared/tables/DetailTable.vue` 及 `rows.js` 负责展示、排序和分组横条，`detail.css` 与个股事件表共用。`TableViewport.vue` 保持表头与数据共用列宽，滚动条避开表头与固定首列。普通视图按实际宽度调用 `rows.js::fitColumns` 选择优先列。基金卡片通过 `FundDetail.vue` 的 `modalView` 保留放大前的视图，其余有隐藏列的表格由表头按钮打开完整明细。浏览器核对 390px、1440px 下主要字段、放大后完整列和关闭返回。明细表与事件表直接展示表头和数据行，省略分类筛选、来源、搜索、条数与底部说明。遵循 [详情表规范](DESIGN.md#基金与个股详情明细)。基金配置和持有人表用 `funds/components/holdings/history.js` 计算相邻披露期变化。财务明细按报告期排列，`stocks/ratios.js` 复用比率趋势并计算相同币种、相同月日且上年基数为正的首项指标同比。运行 `node --test apps/web/tests/shared/*.test.js` 及 `npm --prefix apps/web run build`。浏览器核对 014855 债券、报告期与个股弹窗，000198 万份收益，000311 分红登记日，300750 分时、K 线、财报与派息，检查窄屏、放大与深色主题。
- **持仓与仓位**　基金详情的 `holdings/FundPortfolio.vue` 沿用 README 六列持股表，标题可切换视图，旁边选择报告期，取消搜索。仓位与规模均沿用共享明细表的纯表格布局。`holdings/FundPositionTrend.vue` 与 `holdings/history.js` 按日期整理 `position_trend` 股票仓位估算，少于两条时用相邻披露的 `scale_fluctuation` 规模增减额绘图。规模明细与资产配置各用原表。运行 `node --test apps/web/tests/shared/detailTables.test.js`，用 014855 和 000198 检查普通、放大与窄屏视图。
- **单基历史与同类涨幅榜**　集成模式由东财 `fund/research.py` 的 `scale_history`、`allocation_history`、`holder_history` 解析 F10 表，`fund_research.py::_extend_charts` 只补早于近期序列的记录。申赎用亿份，规模用亿元，资产配置和规模变动各自保留原表净资产。用 `tests/test_fund_research.py` 检查缺失值和日期衔接。浏览器验证[历史图表](docs/images/fund-history.png)的缩放与倒序明细，`performance/FundSameType.vue` 通过 `funds/api.js` 读取大类前 20，检查周期切换、放大和跳转。
- **公募研究**　`data/funds/fund_research.py` 组装详情、披露持仓、集思录 QDII 和巨潮持股统计，`data/funds/fund_rankings.py` 管理分类收益排行。解析见 `data/providers/` 下的 `ths/funds.py`、`csrc/filings.py`、`eastmoney/fund/research.py` 和 `jisilu/public.py`，HTML 用 Beautiful Soup，禁止执行上游脚本。按 `_data_source.sections` 追踪字段来源。历史持仓必须匹配报告期，多页排行固定第一页的来源。货币基金收益单独保存到 `money_market`，禁止当成净值回测。单基 `FundResearch.vue` 展示档案与费率、分红与公告、法定披露公告。排行在研究列表，历史持仓也可在重仓卡片切换，披露日报通过 SDK 和 HTTP 查询。集成模式下 `_detail_holdings` 只按同报告期、同股票代码补入东财行业，再由 `data/pipelines/industry.py` 用本地字典填缺。验证 `FundPortfolio.vue` 普通和放大视图的行业、占比变动（百分点）和持仓市值（万元），检查 `FundRankingTrend.vue` 图表、提示和明细按击败同类比例统一显示，75% 对应前 25%。
- **法定披露与存档**　`DataGateway.filings`、`FundForge.filings`、MCP `fund_filings` 和 `GET /api/fund/<fund_code>/filings` 提供证监会公募披露页的文档和近期日报。主代码和份额代码分别校验，近期披露仅用于核对，禁止填入历史回测。详情与对比的共享写入见 `data/cache/fund_cache.py`。按基金、报告期和来源保存的持仓见 `data/cache/disclosures.py`、`infrastructure/database/models/funds.py::FundDisclosure` 和迁移 `infrastructure/database/migrations/versions/0003_fund_disclosure.py`。指定报告期联网失败时才使用同一期存档，检查 `cached`、`captured_at`。
- **顶部搜索**　`app/WorkspaceLayout.vue` 在市场大盘、资产账本和投研看板为 `shared/components/InstrumentSearch.vue` 开启 `includeFunds`，并发调用股票与基金搜索，个股列表与详情只搜股票，基金列表与详情使用 `FundSearch.vue`。验证 [000001 同码选择](docs/images/asset-search.png)、方向键和回车、快速输入取消旧请求、单侧失败仍可选择另一侧，检查两类详情路由。
- **研究列表**　侧栏「市场研究」的 `#/stock` 和 `#/fund` 共用 `features/research/components/ResearchList.vue`。个股通过 `stocks/api.js` 请求 `GET /api/stock/overview`，与 SDK、MCP 的 `stock_overview` 共用 `data/markets/dashboard/stocks.py`。沪深从 TradingView 热力图取成分股代码与行业，`data/providers/tencent/prices.py::mainland_rank_quotes` 批量读取人民币公司总市值、最新价与涨跌幅，禁止用热力图单一股类权重推算总市值。用 688825 核对速览排名与个股报价的总市值。北交所由 `data/providers/sina/beijing.py` 分页补充。按代码去重，先筛交易所再按市值或正涨幅排序分页。浏览器检查沪深北切换、每页 20/50/100 只、跳页序号、返回列表保留筛选、北交所无行业时隐藏相关列。运行 `uv run --frozen --extra mcp pytest tests/test_market_dashboard.py tests/test_platform.py tests/test_mcp.py tests/architecture`。基金通过 `funds/api.js` 读取分类收益排行，默认股票型近一月，同时展示日涨幅和五个周期收益。两个搜索框共用 `apps/web/src/shared/components/instrument-search.css`。窄屏检查排序列前置和横滑时名称固定。浏览器验证首次进入只请求列表、不加载详情，切换榜单和基金类型、周期，点击整行或选择顶部搜索结果进入 `#/stock/:code` 或 `#/fund/:code`，再点侧栏返回列表。截图见 [个股列表](docs/images/stock-list.png) 和 [基金列表](docs/images/fund-list.png)。
- **基准、宏观和个股研究序列**　投研看板「基准与宏观」与 A 股详情共用 `features/research/components/series/SeriesPanel.vue`，由 `research/api.js` 请求 `GET /api/research/series/<group>`，经 `routes/workspace/research.py`、`DataGateway.research_series` 和 `data/markets/indicators.py` 选源，SDK 同名。见[研究序列与口径](docs/architecture/research-series.md)。`PriceChart.vue` 以 `technical=1` 启用 `analytics/technical.py`，A 股列表在排名过滤前统计涨跌分布。运行 `uv run --frozen --extra mcp pytest tests/test_research_series.py tests/test_market_dashboard.py tests/architecture`。浏览器核对国债期限曲线、300750 的分位、技术指标和两融三项切换。增减持、解禁、龙虎榜和大宗交易共用同目录 `TradeEvents.vue` 与 `eventTables.js`，遵循 [事件表规范](DESIGN.md#个股事件多维表格)。运行 `node --test apps/web/tests/shared/panels.test.js`，检查 688981 计划日期、排序、涨跌色块及窄屏固定日期列。
- **基金历史面板**　`FundDetail.vue` 与放大视图共用持仓报告期，`funds/api.js` 请求同一期 holdings。`data/funds/fund_research.py` 用分红再投生成 `reinvested_nav`，`data/cleaning/series.py` 保留分红和复权值。SQLite 首次写入见 `data/cache/fund_cache.py`。浏览器核对 014855 报告期、000311 复权、510300 份额变动。
- **月度涨跌与分析图表**　基金详情和个股日 K 共用 `shared/performance/MonthlyPanel.vue` 与 `months.js`。单位净值不计分红再投，收盘价跟随复权选择，只对相邻自然月计算。重仓行业按 `FundPortfolio.vue` 已披露持股占净值比例汇总。财报比率见 `stocks/ratios.js` 和 `Financials.vue`。运行 `node --test apps/web/tests/shared/*.test.js`，浏览器检查 014855 的行业展开与月份切换、600519 的日 K 复权和三表比率，窄屏核对横向滚动。
- **个股页面**　`#/stock/:code` 展示指定股票。侧栏和基金持仓弹窗可进入，`app/WorkspaceLayout.vue` 在此路由切换到股票搜索及分区导航。`features/stocks/api.js` 按板块请求、取消旧请求、隔离错误。可见页面每 60 秒刷新报价与选中的分时图。`GET /api/stock/<code>/intraday`、SDK 和 MCP 的 `stock_intraday` 共用 MarketGateway，腾讯与 Yahoo 分钟行情经 `minute_series` 清洗。用 `tests/test_gateway.py` 验证单位、缓存和回退，浏览器检查分时明细、日 K 切换和窄屏。涨跌幅纵轴在分时用昨收，缺失时标明相对首笔。日周月 K 线与 StockPopup 弹窗按所选区间首个收盘价计算，悬浮查看价格。手动刷新更新当前各板块。HTTP 报价和 K 线的 A 股成交量沿用手，港股和海外用股。浏览器验证搜索「腾讯」、`Toyota`、`AAPL`，检查日周月切换、财报明细、分红自动选源、窄屏与深色主题。截图见 [个股研究](docs/images/stock-research.png)。
- **沪深北个股**　`data/cleaning/symbols.py` 识别交易所和板块，搜索和报价返回可选 `board`。东财搜索的科创板分类为 `23`，北交所需在 `NEEQ` 中核对京 A 标识。腾讯科创板成交量原值为股。北交所与科创板历史行情优先通过 AKShare 读取新浪，禁止把单条快照作为整段历史或用不复权数据填充前复权。数据服务的股票资料查询需先处理 `920` 再判断其他 9 开头的代码。验证 `000001.SZ`、`300750.SZ`、`688981.SH`、`920001.BJ` 的名称搜索、报价、成交量和日周月 K 线，见[板块速查](docs/images/stock-boards.png)。
- **股票研究**　`DataGateway` → `MarketGateway` → `data/markets/equities.py::EquityResearch`，SDK 和 MCP 共用 `search_stocks`、`company_profile`、`financial_statements`、`valuation`、`dividends`、`stock_detail`。HTTP 路径见[股票研究契约](docs/architecture/fundforge.md#股票研究接口)。`data/cleaning/equity.py` 定义财报字段，`data/markets/search.py` 聚合东财、腾讯和 Yahoo 股票搜索，各来源通过 `data/providers/<来源>/api.py` 提供能力。三表按报告期、币种和来源对齐，区分单季和年度累计，按除息日筛选每股现金分红。复核聚合结果时查看 `missing` 及各板块的 `source`、`upstream`。AKShare 内部使用 MiniRacer 的巨潮和新浪接口共用 `data/providers/akshare/runtime.py` 的锁，避免并发初始化导致进程退出。
- **全球市场大盘**　`MarketGateway` 的 `market_sessions/world_market/market_heatmap/market_trends/world_news` 分别调用 `data/markets/dashboard/` 下的 `sessions.py`、`world.py`、`heatmap.py`、`trends.py`、`headlines.py`。交易日历用 exchange-calendars，上海补充见 `data/providers/sse/api.py`。缓存见 `data/cache/dashboard.py`，RSS 传输见 `infrastructure/http/rss.py`。前端 `features/market/components/overview/` 包含时钟、分时图、宏观、热力图、市场成交和商品期货（`TrendPanel.vue`）、现货贵金属和金店最新报价（`LocalMarkets.vue`）、全球新闻。`GlobalNews.vue` 在全部和中文分类合并国内快讯，`SectorMap.vue` 通过 `SectorDetails.vue` 逐级展开三市场行业、细分板块、成分股，数据来自同一份热力图快照。`feed.js` 处理刷新和过期响应。检查[数据口径和接口](docs/architecture/fundforge.md#全球市场大盘)和[截图](docs/images/市场大盘.png)。
- **报价与 K 线**　`data/markets/market.py` 按市场选择来源，`data/cleaning/series.py` 检查代码、日期和数值。`data/markets/prices.py` 接入腾讯、东财、新浪、AKShare、BaoStock 和 yfinance。`data/providers/baostock/worker.py` 以子进程隔离连接。基金净值可选配置 `TUSHARE_TOKEN`，无令牌时跳过。海外报价和日线还使用 Nasdaq、TradingView 和 Stock Analysis，按市场和周期选择。股票行情、股票研究和基金净值可用 `DISABLE_AKSHARE_FALLBACK=1` 跳过 AKShare 路径。
- **基金统一报价**　`GET /api/fund/<fund_code>/quote` 与账本估值共用 `DataGateway.fund_quote`。东财 `fund/estimates.py` 核实历史净值和前值，`data/funds/estimates.py` 的 `ledger_quote` 补新浪，`resolve_quote` 按上海最近交易日依次选公布净值、天天基金估算、新浪估算。优先使用对应涨跌幅，缺失时由对应净值计算。旧净值仅计市值。禁止将估算涨幅配给公布净值。`portfolio/exposure.py` 将 `fund_quote`、市值、持仓盈亏与按净值差计算的 `daily_profit` 返回给明细和交易页，缺前值时当日盈亏待更新。`FundBasicInfo.vue` 可见时每 60 秒刷新报价。仅跟踪的基金也用报价接口，`nav-history` 只供历史图和交易日期查询。运行 `uv run --frozen --extra mcp pytest tests/test_workspaces.py` 与 `node --test apps/web/tests/portfolio/*.test.js`，浏览器核对 014855 三页的估算转公布、零涨跌及快速切页。
- **资产管理**　`#/assets` 经同源 `GET/POST /api/ledgers` 列出、创建或整本更新，`GET /api/ledgers/<id>?penetrate=1` 按人民币计价并合并一层股票敞口。SDK 和 MCP 共用 `list_ledgers`、`save_ledger`、`analyze_ledger`、`fund_estimate`，自选使用 `watchlist`、`update_watchlist`。本地 SQLite 表 `asset_ledger` 见 `infrastructure/database/models/portfolio.py` 与迁移 `0004_asset_ledger`。更新校验版本。四个页签共用资产汇总栏。含 A 股或基金的账本可见时，估值完成 60 秒后自动刷新，后台暂停，返回立即检查。用 `tests/test_workspaces.py` 核对资产明细的市值与日涨跌幅、股价变动后的市值、盈亏与穿透金额，检查“估”标记、零涨跌幅和时间旁不显示来源。浏览器检查纯基金账本刷新、卡片红涨绿跌和刷新保留当前穿透筛选。`LedgerEditor.vue` 复用 `InstrumentSearch.vue` 的分类联想，按持有金额和收益录入。基金录入通过 `portfolio/api.js` 的 `loadFundQuote` 取公布净值，股票用最新报价。`calculatePosition` 换算数量、单位成本，浏览器检查负收益、报价失败重试和原样保存精度。旧 `#/portfolio` 跳至 `#/assets?tab=funds`。查看基金估值与交易，修改或结算后回写当前账本，交易与挂单落库，分组和行情缓存使用 `ledger:<id>:realtime_*` 浏览器键。旧数据手动导入时按公布净值市值减历史收益还原成本，跳过已有持仓，仅补入已结算记录。用 `node --test apps/web/tests/portfolio/positions.test.js` 检查 014855 固定成本收益和同码资产隔离，浏览器检查挂单、切换账本及冲突后重新加载。验证账本切换和编辑、天天基金估算与公布净值日期、成本代替提示、穿透的来源和报告期。
- **流水与收益**　`#/assets?tab=account` 与基金交易共用 `AssetLedger.vue` 的版本校验和 `portfolio/api.js`。首次加载逐本用 `components/account/migration.js` 将同源浏览器旧流水、挂单迁至 `ledger_entry`，服务端确认后再备份并清理原键。禁止重放已计入持仓的交易。未绑定账本的旧记录仍需手动选择目标。`portfolio/account/entries.py` 校验流水并计算持仓及资金变化，`journal.py` 在一个事务中更新持仓和流水。接口 `/api/ledgers/<id>/transactions` 及 `/performance` 对应 SDK、MCP 的 `get_transactions`、`record_transaction` 和 `analyze_portfolio_performance`。迁移 `0005_ledger_history` 增加流水与 `ledger_valuation` 报告表。`analytics/account/attribution.py` 核算逐资产损益和实际波动贡献。独立收益函数 `calculate_twr`、`calculate_xirr` 及[计算约定](docs/architecture/fundforge.md#账户净值与交易流水)按实际成交日期核算。运行 `uv run --frozen --extra mcp pytest tests/test_account.py tests/test_mcp.py`、`node --test apps/web/tests/portfolio/*.test.js`。核对起始持仓时按资产名称、代码和类型显示元、份、股，最晚起算日为首笔已结算流水前一天。计算成功后收起清单，更多风险指标折叠展示。浏览器检查双账本迁移、重复刷新、撤单、多笔精确日期结算、入金、期初确认和窄屏净值明细。
- **账本显示和穿透**　`portfolio/positions.js` 只在显示时将份额四舍五入至两位、成本价和单位净值至四位。单价旁显示报价日期或时间。`portfolio/components/exposure/ExposureView.vue` 组织来源筛选、明细表和披露信息，`ExposureFlow.vue` 绘制 SVG 穿透图，`exposure.js` 按股票配色，按穿透金额平方根缩放线宽。全量穿透图与明细表共用重合股票筛选，按账本中不同基金代码计数，直接持股不参与判定。浏览器检查超过 10 只股票同图展示、来源筛选、重合空态、放大缩小、Esc 关闭、窄屏和深色主题。运行 `node --test apps/web/tests/portfolio/*.test.js` 核对取整、筛选和图表金额。
- **市场情绪**　投研看板默认进入市场情绪。`GET /api/research/pulse`、SDK 与 MCP 的 `market_pulse` 经 DataGateway 读取东财三类股池与盘口异动，交易日取上交所日历。`pulse/MarketPulse.vue` 展示五日柱线图和行业轮动矩阵，联动 `StockPools.vue` 的三色股池。`OrderFlow.vue` 按四类异动各取最近最多 100 条，按股票代码去重统计。检查股池展开、成交额与换手率排序、行业筛选、断源与个股跳转。新增工具覆盖市场大盘、跨期交集、快照和风险指标。
- **投研看板**　`#/research` 的 `ResearchDashboard.vue` 通过 `features/research/useResearchBoard.js` 管理请求。「基金排行」联动 `GroupAnalysis.vue` 与 `RankingOverlap.vue` 的分类。「指数与 ETF」并行展示主题与 `EtfTracking.vue`，检查成交额占比、搜索和排序。投研看板在当前标签页用 `sessionStorage` 缓存完整结果。市场情绪有效 1 分钟，ETF 成交有效 5 分钟，指数主题、分类表现和榜单交集有效 30 分钟。交集按类别和周期隔离。过期先展示再后台更新，页面隐藏时延至可见后更新，满 24 小时弃用。手动刷新可跳过有效期，同一查询复用在途请求。更新失败或数据不完整时保留上次结果和时间。验证页签往返和刷新网页不重复请求，换周期独立请求，过期更新失败保留时间提示。以上分区后端不读写看板数据库和响应缓存。基准与宏观独立按需加载，按来源使用 HTTP 缓存。旧数据库中原有的行业表现和 ETF 表保留不动。SDK 和 MCP 使用 `FundForge.research_dashboard`，各分区通过 `application/research.py` 和 `DataGateway` 复用数据。
- **看板口径**　[分类表现](docs/images/research-dashboard.png) 通过 `market/dashboard.py` 对六类基金近一年收益榜各前 100 个份额按周期取中位数。`market/industry.py` 对指数型年榜前 500 条按名称归类。两者用 `GroupAnalysis.vue` 展示。[榜单交集](docs/images/research-overlap.png) 由 `RankingOverlap.vue` 请求 `GET /api/research/ranking-overlap`，与 `FundForge.ranking_overlap` 共用同源跨期匹配。`DataGateway.rankings(fresh=True)` 通过东财或同花顺绕过响应缓存。`market/etf.py` 按东财或新浪返回的 ETF 样本成交额排序。用 `uv run --frozen --extra mcp pytest tests/test_platform.py tests/test_gateway.py tests/test_mcp.py` 检查断网、重试、无库访问、样本统计和调用端一致性。浏览器检查切换分组、基金类型、周期、入榜范围、详情跳转、窄屏横滑与深色主题。
- **估值**　`data/funds/estimates.py` 映射估值，`data/pipelines/valuation.py` 同步净值和估值。
- **基金分类和持仓**　`core/fund_codes.py` 统一基金代码，`analytics/fund_industry.py` 计算行业标签，`data/pipelines/industry.py` 补齐行业并落库。`data/pipelines/fund_storage.py` 读取缓存详情、保存风险指标。东财解析内部持仓代码后，`data/funds/stock_references.py` 按代码批量补名称及交易所，本地名录缓存见 `data/cache/stocks.py`。名录与板块文件通过 `infrastructure/cache/files.py` 原子替换。
- **数据采集**　`data/providers/eastmoney/` 和 `data/providers/tencent/` 对接上游。数据服务的 Python 客户端与字段转换在 `data/providers/data_bridge/client.py`、`mapper.py`。批量采集查 `data/pipelines/`。基金详情快照在 `data/cache/snapshots.py`。
- **全局自选抽屉**　`app/WorkspaceLayout.vue` 在右侧固定箭头，从右侧滑入 `FundWatchlist.vue`，开关和对比状态归 `app/workspace.ts`。市场大盘右栏只展示新闻。检查[自选抽屉](docs/images/watchlist-drawer.png)的遮罩、Esc、关闭按钮和窄屏布局。回测中选择基金保留回测路由，其余普通选择进入基金详情。抽屉底部显示估值更新时间，不提供对比操作。
- **基金对比**　`#/fund?tab=compare` 与收益排行共用基金研究入口，旧 `#/compare` 自动跳转。`FundComparison.vue` 支持[六类排行、搜索和自选添加](docs/images/基金对比.png)，`GET /api/fund/comparison` 与 `FundForge.compare_peers` 共用按代码核验的分类。添加时用 `validate=1`，选满 2 至 5 只同类基金才取共同交易日序列。收益与风险按共同净值日计算。首次切到其他视图后，`PeerDisclosures.vue` 通过 `disclosures=1` 读取同组资料，`PeerCosts.vue` 展示规模与费率，`PeerPositions.vue` 展示行业与重仓，`PeerOverlap.vue` 逐对展示同报告期前十大股票重合度。用 `tests/test_workspaces.py` 核对跨类拦截、净值日期交集、风险、缺失权重与跨期保护。浏览器检查切换区间、共同持仓筛选、切换组合、清空换类和窄屏。单基 `compare-data` 保留原接口，账本历史改读 `nav-history`。
- **风险分析**　SDK 和 MCP 的 `risk_metrics` 由 `analytics/risk/__init__.py` 提供。持久化仅写原有列，读缓存按净值重算。计算规则见[风险与收益口径](docs/architecture/fundforge.md#风险与收益口径)。`core.py` 统一净值、复投、收益、年化和带符号回撤，`reports.py` 提供 `analyze_performance`、`analyze_drawdowns`、`analyze_tail_risk`，`relative.py` 提供 `analyze_benchmark`、`analyze_diversification`（含风险贡献）、`stress_test_portfolio`，`disclosures.py` 提供 `analyze_fund_risk`。集成模式在 `data/funds/fund_research.py` 关联每份分红。浏览器核对 `FundBasicInfo.vue` 的口径、负回撤、下行波动率和索提诺比率。回测核对最大净投入、计划收益、未满 30 天年化留空及清仓后累计收益。
- **净值与回测**　`backtesting/service.py` 和自选估值共用 `DataGateway.nav_history`。查数据源见 `data/funds/nav.py`，清洗见 `core/nav.py` 和 `data/cleaning/series.py`。回测指定快照时只读快照，禁止联网补齐。回测目录 `backtesting/` 内，参数和指标见 `parameters.py`、`indicators.py`，买卖、持仓核算、绩效分别见 `execution.py`、`accounting.py`、`metrics.py`。新增策略时同步检查引擎分派、前端策略卡与参数映射、回归样本。
- **持久化**　`infrastructure/database/session.py` 初始化 SQLAlchemy 和 Alembic，表定义在同级 `models/`，迁移在 `migrations/versions/`。基金列表缓存见 `infrastructure/cache/fund_list.py`。统一从 `core/settings.py` 取路径，默认使用仓库下的 `storage/database/funds.db`、`storage/cache/`、`storage/backups/`。隔离测试可设置 `FUNDFORGE_HOME`，数据库连接可由 `FUNDFORGE_DATABASE_URL` 覆盖。

### TypeScript 数据服务

`services/data-bridge/src/index.ts` 启动 Express，`app.ts` 挂载路由。调用顺序为 `routes/` → `services/` → `providers/`。供应商选择与缓存查 `core/providerChain.ts`、`core/cache.ts`，响应和错误查 `core/response.ts`、`core/errors.ts`。各来源从 `providers/<来源>/index.ts` 公开能力，供应商接口在 `providers/types.ts`，公共数据结构在 `types/`，股票资料见 `types/stock.ts`。stock-sdk 封装的东财净值使用毫秒时间戳转上海日期，再筛选区间，检查 `tests/providers/stock-sdk.test.mjs`。日期转换和结果封装分别由 `cleaning/dates.ts`、`core/response.ts` 共享。东财基金并发分区按基金代码共用在途脚本请求。第三方响应解析留在对应的 `providers/<来源>/`。东财基金模块在 `providers/eastmoney/fund/`，百度和财联社快讯分别在 `providers/baidu/news.ts`、`providers/cls/news.ts`。共用请求与快讯清洗见 `core/http.ts` 和 `cleaning/news.ts`。

注意区分 Flask 的 `/api/fund`、`/api/stock` 与数据服务的 `/api/funds`、`/api/stocks`。工作台和 `/api` 由 Flask 同源提供。数据服务健康检查为 `GET http://127.0.0.1:3100/api/health`。

## 开发与验证

使用 Python 3.11+、uv、Node.js 18+ 和 npm。项目依赖及命令入口见 `pyproject.toml` 和两个应用各自的 `package.json`。在仓库根目录安装依赖。

```bash
uv sync --frozen
npm --prefix services/data-bridge ci
npm --prefix apps/web ci
```

根目录和 `services/data-bridge/` 分别读取自己的 `.env`。仅在缺少本地配置且存在对应 `.env.example` 时复制，保留已有配置。Linux 和 WSL 可运行 `./start.sh`，Windows 可运行 `start.bat`。配置和示例均缺失时使用默认值。两个脚本共用 `scripts/dev/api_port.py`，固定检查 5176，冲突时退出。先构建 Vue，再启动 Flask 同源提供工作台和 API。开发时可用监听构建，重新构建后刷新页面。数据服务默认仅监听本机，容器通过 `BRIDGE_HOST` 调整监听地址。验证时访问工作台的 `/api/data/stats` 和数据服务的 `/api/health`，Linux 下按 Ctrl+C 检查两个服务均退出。

| 服务 | 根目录命令 | 默认端口 |
| --- | --- | --- |
| 数据服务 | `npm --prefix services/data-bridge run dev` | 3100 |
| 工作台与 Flask API | `uv run --frozen fundforge-api` | 5176 |
| Vue 监听构建 | `npm --prefix apps/web run dev` | 无 |

Flask 直接提供业务接口，容器健康检查使用 `/api/data/stats`。容器部署见 `deploy/compose.yaml`、`deploy/docker/`。架构与迁移说明见 `docs/architecture/fundforge.md`，使用说明见 `README.md`，视觉规范见 `DESIGN.md`。

### 测试入口

- `uv run --frozen --extra mcp pytest tests/test_workspaces.py tests/test_mcp.py` 检查隔离账本、冲突、披露与估值降级、股池缺失及真实 stdio 调用。

- `tests/architecture/test_providers.py` 检查来源入口、跨目录导入、上游地址归属和熔断隔离。快速验证用 `uv run --frozen pytest tests/architecture`。

- `tests/test_market_dashboard.py` 离线验证交易日历、全球指数补齐、分时日期、CNN、新闻去重、热力图权重、成交额和缓存隔离。浏览器打开 `#/`，检查涨跌切换、区域筛选、指数弹窗、三市场热力图按行业涨跌幅绝对值分配面积，检查同幅反向等面积、持平行业明细、放大后按全部细分行业重新绘图、大类筛选和三市场切换、Esc 退出、悬停、切换和个股名称、A 股行业逐级展开与成分股搜索、排序和跳转、沪深北成交额明细、海外指数成交量与商品日线切换、区间与单日异向时的走势颜色、中文快讯详情、现货与金店同排展示、金店跨日显示最新报价、深色与窄屏。
- `tests/test_fund_research.py` 覆盖证监会份额匹配与净值核对、披露存档、部分更新、东财与同花顺分别离线、指定报告期、货币基金、分红、排行翻页、ETF、巨潮、集思录、冷却和快照回退。
- `tests/test_equities.py` 验证股票搜索、同名上市地、港股双币柜台、跨市场报价、K 线、三表周期与单位、除息日、指定来源、缓存隔离、聚合降级及 SDK 与 HTTP 一致性。
- `tests/test_gateway.py` 覆盖无 Web 导入、跨市场单位、数据源切换和 SDK/HTTP 一致性。`tests/test_mcp.py` 通过真实 stdio 客户端验证工具发现和调用。用 `uv run --frozen --extra mcp pytest` 包含可选协议测试。
- `tests/test_platform.py` 覆盖 SDK、接口、数据源、快照与在线投研。路由清单和响应样本在 `tests/fixtures/routes.txt`、`responses.json`。变更接口时同步检查前端调用及契约。
- `uv run --frozen --extra mcp pytest tests/test_risk.py tests/test_platform.py tests/test_workspaces.py tests/test_backtest_engine.py tests/test_mcp.py` 校验复投、跳变、收益期数、尾部样本、回撤恢复、共同日期、风险贡献、披露、压力测试、缓存重算和真实 MCP 注册与调用。
- `tests/test_backtest_engine.py` 与 `tests/fixtures/strategies.json` 验证策略。金融计算使用固定日期和净值，先解释指标变化，再更新预期。
- `tests/test_fund_industry_classification.py` 验证行业归类，`tests/test_storage.py` 验证存储。数据库迁移须在已有数据库的副本上验证。历史版本 `0002_task_queue` 仅保留迁移链位置，不再修改旧表。
- 前端改动需启动本地 API 和数据服务，在浏览器走通受影响的操作。完整检查命令如下。

```bash
uv run --frozen pytest
npm --prefix services/data-bridge test
npm --prefix apps/web test
npm --prefix services/data-bridge run typecheck
npm --prefix services/data-bridge run build
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
```

## 编码和交付

- Python 使用四空格缩进、`snake_case`。JavaScript 和 TypeScript 使用两空格缩进、`camelCase`。Vue 组件使用 PascalCase。沿用所在文件的标点风格，数据服务使用分号，相对导入保留 `.js` 扩展名。
- 不提交真实环境配置、密钥、个人持仓、数据库、缓存、备份、依赖目录或构建产物。提交前检查 `git diff --cached --stat` 和 `git diff --cached --check`，确认大幅变更已同步本文件。
- 提交说明用简短中文写明功能和行为变化。PR 说明改动、关联问题和检查结果。可见界面变更附脱敏截图，项目截图放在 `docs/images/`。

## 完整文件树

<!-- file-tree:start -->
```text
FundForge/
├── apps/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── analysis/
│   │   │   │   ├── __init__.py
│   │   │   │   └── backtesting.py
│   │   │   ├── instruments/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── funds.py
│   │   │   │   ├── market.py
│   │   │   │   └── overview.py
│   │   │   ├── workspace/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── ledgers.py
│   │   │   │   ├── research.py
│   │   │   │   └── watchlist.py
│   │   │   ├── __init__.py
│   │   │   └── system.py
│   │   ├── __init__.py
│   │   ├── dependencies.py
│   │   ├── main.py
│   │   └── server.py
│   ├── web/
│   │   ├── src/
│   │   │   ├── app/
│   │   │   │   ├── WorkspaceLayout.vue
│   │   │   │   ├── router.ts
│   │   │   │   ├── workspace.css
│   │   │   │   └── workspace.ts
│   │   │   ├── features/
│   │   │   │   ├── backtesting/
│   │   │   │   │   ├── components/
│   │   │   │   │   │   ├── FundBacktest.vue
│   │   │   │   │   │   └── backtest.css
│   │   │   │   │   ├── StrategyLab.vue
│   │   │   │   │   ├── api.js
│   │   │   │   │   └── strategies.js
│   │   │   │   ├── comparison/
│   │   │   │   │   └── components/
│   │   │   │   │       ├── FundComparison.vue
│   │   │   │   │       ├── PeerCosts.vue
│   │   │   │   │       ├── PeerDisclosures.vue
│   │   │   │   │       ├── PeerOverlap.vue
│   │   │   │   │       └── PeerPositions.vue
│   │   │   │   ├── funds/
│   │   │   │   │   ├── components/
│   │   │   │   │   │   ├── holdings/
│   │   │   │   │   │   │   ├── FundAssetAllocation.vue
│   │   │   │   │   │   │   ├── FundHolderStructure.vue
│   │   │   │   │   │   │   ├── FundPortfolio.vue
│   │   │   │   │   │   │   ├── FundPositionTrend.vue
│   │   │   │   │   │   │   └── history.js
│   │   │   │   │   │   ├── performance/
│   │   │   │   │   │   │   ├── FundAbilityEval.vue
│   │   │   │   │   │   │   ├── FundChart.vue
│   │   │   │   │   │   │   ├── FundRankingTrend.vue
│   │   │   │   │   │   │   └── FundSameType.vue
│   │   │   │   │   │   ├── profile/
│   │   │   │   │   │   │   ├── FundBasicInfo.vue
│   │   │   │   │   │   │   ├── FundManagerInfo.vue
│   │   │   │   │   │   │   └── FundSubscription.vue
│   │   │   │   │   │   ├── FundDetail.vue
│   │   │   │   │   │   ├── FundResearch.vue
│   │   │   │   │   │   └── FundSearch.vue
│   │   │   │   │   └── api.js
│   │   │   │   ├── market/
│   │   │   │   │   ├── components/
│   │   │   │   │   │   ├── overview/
│   │   │   │   │   │   │   ├── GlobalNews.vue
│   │   │   │   │   │   │   ├── LocalMarkets.vue
│   │   │   │   │   │   │   ├── MacroBoard.vue
│   │   │   │   │   │   │   ├── MarketClock.vue
│   │   │   │   │   │   │   ├── QuoteDialog.vue
│   │   │   │   │   │   │   ├── SectorDetails.vue
│   │   │   │   │   │   │   ├── SectorMap.vue
│   │   │   │   │   │   │   ├── Sparkline.vue
│   │   │   │   │   │   │   ├── TrendPanel.vue
│   │   │   │   │   │   │   └── feed.js
│   │   │   │   │   │   ├── MarketOverview.vue
│   │   │   │   │   │   └── StockPopup.vue
│   │   │   │   │   ├── Dashboard.vue
│   │   │   │   │   └── api.js
│   │   │   │   ├── portfolio/
│   │   │   │   │   ├── components/
│   │   │   │   │   │   ├── account/
│   │   │   │   │   │   │   ├── AccountView.vue
│   │   │   │   │   │   │   └── migration.js
│   │   │   │   │   │   ├── exposure/
│   │   │   │   │   │   │   ├── ExposureFlow.vue
│   │   │   │   │   │   │   ├── ExposureView.vue
│   │   │   │   │   │   │   └── exposure.js
│   │   │   │   │   │   ├── realtime/
│   │   │   │   │   │   │   ├── FundTrend.vue
│   │   │   │   │   │   │   ├── cards.css
│   │   │   │   │   │   │   ├── dialogs.css
│   │   │   │   │   │   │   ├── quotes.js
│   │   │   │   │   │   │   ├── settlement.js
│   │   │   │   │   │   │   ├── useFundGroups.js
│   │   │   │   │   │   │   ├── useFundSearch.js
│   │   │   │   │   │   │   ├── useLedgerBackup.js
│   │   │   │   │   │   │   └── useTrades.js
│   │   │   │   │   │   ├── AssetLedger.vue
│   │   │   │   │   │   ├── FundRealtime.vue
│   │   │   │   │   │   └── LedgerEditor.vue
│   │   │   │   │   ├── api.js
│   │   │   │   │   └── positions.js
│   │   │   │   ├── research/
│   │   │   │   │   ├── components/
│   │   │   │   │   │   ├── pulse/
│   │   │   │   │   │   │   ├── MarketPulse.vue
│   │   │   │   │   │   │   ├── OrderFlow.vue
│   │   │   │   │   │   │   └── StockPools.vue
│   │   │   │   │   │   ├── series/
│   │   │   │   │   │   │   ├── SeriesPanel.vue
│   │   │   │   │   │   │   ├── TradeEvents.vue
│   │   │   │   │   │   │   └── eventTables.js
│   │   │   │   │   │   ├── EtfTracking.vue
│   │   │   │   │   │   ├── GroupAnalysis.vue
│   │   │   │   │   │   ├── RankingOverlap.vue
│   │   │   │   │   │   ├── ResearchDashboard.vue
│   │   │   │   │   │   ├── ResearchList.vue
│   │   │   │   │   │   └── study.css
│   │   │   │   │   ├── api.js
│   │   │   │   │   └── useResearchBoard.js
│   │   │   │   ├── stocks/
│   │   │   │   │   ├── DataStatus.vue
│   │   │   │   │   ├── Financials.vue
│   │   │   │   │   ├── PriceChart.vue
│   │   │   │   │   ├── StockResearch.vue
│   │   │   │   │   ├── api.js
│   │   │   │   │   ├── ratios.js
│   │   │   │   │   └── stocks.css
│   │   │   │   └── watchlist/
│   │   │   │       ├── components/
│   │   │   │       │   ├── FundListItems.vue
│   │   │   │       │   └── FundWatchlist.vue
│   │   │   │       ├── api.js
│   │   │   │       └── store.js
│   │   │   ├── shared/
│   │   │   │   ├── api/
│   │   │   │   │   └── client.js
│   │   │   │   ├── components/
│   │   │   │   │   ├── InstrumentSearch.vue
│   │   │   │   │   ├── SegmentedControl.vue
│   │   │   │   │   ├── UiCard.vue
│   │   │   │   │   └── instrument-search.css
│   │   │   │   ├── performance/
│   │   │   │   │   ├── MonthlyPanel.vue
│   │   │   │   │   └── months.js
│   │   │   │   ├── tables/
│   │   │   │   │   ├── DetailTable.vue
│   │   │   │   │   ├── TableViewport.vue
│   │   │   │   │   ├── detail.css
│   │   │   │   │   └── rows.js
│   │   │   │   ├── chartTheme.js
│   │   │   │   ├── charts.js
│   │   │   │   ├── content.js
│   │   │   │   └── dates.js
│   │   │   ├── App.vue
│   │   │   ├── main.js
│   │   │   └── style.css
│   │   ├── tests/
│   │   │   ├── backtesting/
│   │   │   │   └── strategies.test.js
│   │   │   ├── portfolio/
│   │   │   │   ├── exposure.test.js
│   │   │   │   ├── migration.test.js
│   │   │   │   ├── positions.test.js
│   │   │   │   └── settlement.test.js
│   │   │   └── shared/
│   │   │       ├── detailTables.test.js
│   │   │       ├── display.test.js
│   │   │       └── panels.test.js
│   │   ├── index.html
│   │   ├── package-lock.json
│   │   ├── package.json
│   │   ├── tsconfig.json
│   │   └── vite.config.js
│   └── __init__.py
├── deploy/
│   ├── docker/
│   │   ├── api.Dockerfile
│   │   └── data-bridge.Dockerfile
│   └── compose.yaml
├── docs/
│   ├── architecture/
│   │   ├── fundforge.md
│   │   └── research-series.md
│   └── images/
│       ├── workspace/
│       │   ├── overview.png
│       │   └── research.png
│       ├── asset-exposure.png
│       ├── asset-ledger.png
│       ├── asset-search.png
│       ├── exposure-table.png
│       ├── fund-filings.png
│       ├── fund-history.png
│       ├── fund-list.png
│       ├── fund-research.png
│       ├── ledger-card-colors.png
│       ├── ledger-entry.png
│       ├── ledger-funds.png
│       ├── ledger-quotes.png
│       ├── ledger-stock.png
│       ├── market-pulse.png
│       ├── peer-costs.png
│       ├── peer-overlap.png
│       ├── peer-positions.png
│       ├── research-dashboard.png
│       ├── research-etf.png
│       ├── research-overlap.png
│       ├── sector-map.png
│       ├── stock-boards.png
│       ├── stock-intraday.png
│       ├── stock-list.png
│       ├── stock-percent.png
│       ├── stock-research.png
│       ├── watchlist-drawer.png
│       ├── 回测结果.png
│       ├── 基金对比.png
│       ├── 基金详情.png
│       ├── 定投回测.png
│       ├── 市场大盘.png
│       └── 行业明细.png
├── scripts/
│   ├── dev/
│   │   └── api_port.py
│   └── update_tree.py
├── services/
│   └── data-bridge/
│       ├── src/
│       │   ├── cleaning/
│       │   │   ├── dates.ts
│       │   │   └── news.ts
│       │   ├── core/
│       │   │   ├── cache.ts
│       │   │   ├── errors.ts
│       │   │   ├── http.ts
│       │   │   ├── logger.ts
│       │   │   ├── providerChain.ts
│       │   │   └── response.ts
│       │   ├── providers/
│       │   │   ├── baidu/
│       │   │   │   ├── index.ts
│       │   │   │   └── news.ts
│       │   │   ├── cls/
│       │   │   │   ├── index.ts
│       │   │   │   └── news.ts
│       │   │   ├── eastmoney/
│       │   │   │   ├── fund/
│       │   │   │   │   ├── eastmoneyFundProvider.ts
│       │   │   │   │   ├── fundParsing.ts
│       │   │   │   │   └── fundSearch.ts
│       │   │   │   ├── eastmoneyMarketProvider.ts
│       │   │   │   ├── eastmoneyNewsProvider.ts
│       │   │   │   ├── eastmoneyRequest.ts
│       │   │   │   ├── eastmoneyStockProvider.ts
│       │   │   │   └── index.ts
│       │   │   ├── stock-sdk/
│       │   │   │   ├── index.ts
│       │   │   │   ├── stockSdkClient.ts
│       │   │   │   ├── stockSdkFundProvider.ts
│       │   │   │   └── stockSdkMarketProvider.ts
│       │   │   ├── tencent/
│       │   │   │   ├── index.ts
│       │   │   │   └── tencentStockProvider.ts
│       │   │   └── types.ts
│       │   ├── routes/
│       │   │   ├── fund.routes.ts
│       │   │   ├── health.routes.ts
│       │   │   ├── market.routes.ts
│       │   │   ├── news.routes.ts
│       │   │   └── stock.routes.ts
│       │   ├── services/
│       │   │   ├── fundService.ts
│       │   │   ├── marketService.ts
│       │   │   ├── newsService.ts
│       │   │   └── stockService.ts
│       │   ├── types/
│       │   │   ├── common.ts
│       │   │   ├── fund.ts
│       │   │   └── stock.ts
│       │   ├── app.ts
│       │   └── index.ts
│       ├── tests/
│       │   └── providers/
│       │       ├── eastmoney.test.mjs
│       │       └── stock-sdk.test.mjs
│       ├── .env.example
│       ├── README.md
│       ├── package-lock.json
│       ├── package.json
│       └── tsconfig.json
├── spec/
│   └── problem.md
├── src/
│   └── fundforge/
│       ├── analytics/
│       │   ├── account/
│       │   │   ├── __init__.py
│       │   │   ├── attribution.py
│       │   │   └── returns.py
│       │   ├── risk/
│       │   │   ├── __init__.py
│       │   │   ├── core.py
│       │   │   ├── disclosures.py
│       │   │   ├── relative.py
│       │   │   └── reports.py
│       │   ├── __init__.py
│       │   ├── comparison.py
│       │   ├── fund_industry.py
│       │   └── technical.py
│       ├── application/
│       │   ├── __init__.py
│       │   ├── comparison.py
│       │   ├── funds.py
│       │   └── research.py
│       ├── backtesting/
│       │   ├── strategies/
│       │   │   ├── allocation/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── buy_hold.py
│       │   │   │   ├── dynamic_balance.py
│       │   │   │   └── rotation.py
│       │   │   ├── investment/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── double_down.py
│       │   │   │   ├── fixed_amount.py
│       │   │   │   └── rocket_plan.py
│       │   │   ├── timing/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── ma_timing.py
│       │   │   │   ├── trend_drawdown.py
│       │   │   │   └── trend_timing.py
│       │   │   ├── trading/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── grid.py
│       │   │   │   └── target_profit.py
│       │   │   ├── __init__.py
│       │   │   └── base.py
│       │   ├── __init__.py
│       │   ├── accounting.py
│       │   ├── engine.py
│       │   ├── execution.py
│       │   ├── indicators.py
│       │   ├── metrics.py
│       │   ├── parameters.py
│       │   └── service.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── errors.py
│       │   ├── fund_codes.py
│       │   ├── json.py
│       │   ├── nav.py
│       │   └── settings.py
│       ├── data/
│       │   ├── cache/
│       │   │   ├── __init__.py
│       │   │   ├── dashboard.py
│       │   │   ├── disclosures.py
│       │   │   ├── fund_cache.py
│       │   │   ├── http.py
│       │   │   ├── market.py
│       │   │   ├── queries.py
│       │   │   ├── sectors.py
│       │   │   ├── snapshots.py
│       │   │   └── stocks.py
│       │   ├── cleaning/
│       │   │   ├── __init__.py
│       │   │   ├── equity.py
│       │   │   ├── funds.py
│       │   │   ├── listings.py
│       │   │   ├── nav.py
│       │   │   ├── rankings.py
│       │   │   ├── sectors.py
│       │   │   ├── series.py
│       │   │   └── symbols.py
│       │   ├── funds/
│       │   │   ├── __init__.py
│       │   │   ├── detail_sources.py
│       │   │   ├── estimates.py
│       │   │   ├── etf.py
│       │   │   ├── fund_rankings.py
│       │   │   ├── fund_research.py
│       │   │   ├── nav.py
│       │   │   ├── public_funds.py
│       │   │   ├── search.py
│       │   │   └── stock_references.py
│       │   ├── markets/
│       │   │   ├── dashboard/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── headlines.py
│       │   │   │   ├── heatmap.py
│       │   │   │   ├── sessions.py
│       │   │   │   ├── stocks.py
│       │   │   │   ├── trends.py
│       │   │   │   └── world.py
│       │   │   ├── __init__.py
│       │   │   ├── equities.py
│       │   │   ├── indicators.py
│       │   │   ├── market.py
│       │   │   ├── news.py
│       │   │   ├── overview.py
│       │   │   ├── prices.py
│       │   │   ├── pulse.py
│       │   │   ├── search.py
│       │   │   └── sectors.py
│       │   ├── pipelines/
│       │   │   ├── __init__.py
│       │   │   ├── comparison.py
│       │   │   ├── detail.py
│       │   │   ├── fund_storage.py
│       │   │   ├── industry.py
│       │   │   └── valuation.py
│       │   ├── providers/
│       │   │   ├── akshare/
│       │   │   │   ├── __init__.py
│       │   │   │   └── runtime.py
│       │   │   ├── baidu/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   ├── client.py
│       │   │   │   ├── news.py
│       │   │   │   └── volume.py
│       │   │   ├── baostock/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   ├── prices.py
│       │   │   │   └── worker.py
│       │   │   ├── bbc/
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── biying/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   └── stocks.py
│       │   │   ├── cls/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   └── news.py
│       │   │   ├── cnbc/
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── cninfo/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   ├── holdings.py
│       │   │   │   └── statements.py
│       │   │   ├── cnn/
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── csindex/
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── csrc/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   └── filings.py
│       │   │   ├── data_bridge/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   ├── client.py
│       │   │   │   ├── estimates.py
│       │   │   │   ├── funds.py
│       │   │   │   ├── mapper.py
│       │   │   │   ├── market.py
│       │   │   │   ├── nav.py
│       │   │   │   └── references.py
│       │   │   ├── dowjones/
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── eastmoney/
│       │   │   │   ├── equity/
│       │   │   │   │   ├── __init__.py
│       │   │   │   │   ├── prices.py
│       │   │   │   │   ├── search.py
│       │   │   │   │   ├── statements.py
│       │   │   │   │   └── symbols.py
│       │   │   │   ├── fund/
│       │   │   │   │   ├── __init__.py
│       │   │   │   │   ├── catalog.py
│       │   │   │   │   ├── cleaner.py
│       │   │   │   │   ├── estimates.py
│       │   │   │   │   ├── funds.py
│       │   │   │   │   ├── nav.py
│       │   │   │   │   ├── public.py
│       │   │   │   │   ├── rankings.py
│       │   │   │   │   └── research.py
│       │   │   │   ├── market_data/
│       │   │   │   │   ├── __init__.py
│       │   │   │   │   ├── etf.py
│       │   │   │   │   ├── indicators.py
│       │   │   │   │   ├── market.py
│       │   │   │   │   ├── news.py
│       │   │   │   │   ├── pulse.py
│       │   │   │   │   ├── request.py
│       │   │   │   │   └── sectors.py
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── ecb/
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── federalreserve/
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── ft/
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── jijinhao/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   └── metals.py
│       │   │   ├── jisilu/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   └── public.py
│       │   │   ├── mairui/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   └── stocks.py
│       │   │   ├── mofcom/
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── nasdaq/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   └── equity.py
│       │   │   ├── sina/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   ├── beijing.py
│       │   │   │   ├── etf.py
│       │   │   │   ├── indices.py
│       │   │   │   ├── prices.py
│       │   │   │   ├── public.py
│       │   │   │   └── statements.py
│       │   │   ├── sse/
│       │   │   │   ├── __init__.py
│       │   │   │   └── api.py
│       │   │   ├── stockanalysis/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   └── equity.py
│       │   │   ├── tencent/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   ├── client.py
│       │   │   │   ├── prices.py
│       │   │   │   └── search.py
│       │   │   ├── ths/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   ├── funds.py
│       │   │   │   ├── nav.py
│       │   │   │   ├── rankings.py
│       │   │   │   ├── sectors.py
│       │   │   │   └── statements.py
│       │   │   ├── tradingview/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   ├── board.py
│       │   │   │   └── equity.py
│       │   │   ├── tushare/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   └── nav.py
│       │   │   ├── yahoo/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── api.py
│       │   │   │   ├── board.py
│       │   │   │   ├── equity.py
│       │   │   │   ├── prices.py
│       │   │   │   └── search.py
│       │   │   └── __init__.py
│       │   ├── AGENTS.md
│       │   ├── __init__.py
│       │   └── gateway.py
│       ├── infrastructure/
│       │   ├── cache/
│       │   │   ├── __init__.py
│       │   │   ├── files.py
│       │   │   └── fund_list.py
│       │   ├── database/
│       │   │   ├── migrations/
│       │   │   │   ├── versions/
│       │   │   │   │   ├── 0001_existing_dashboard.py
│       │   │   │   │   ├── 0002_task_queue.py
│       │   │   │   │   ├── 0003_fund_disclosure.py
│       │   │   │   │   ├── 0004_asset_ledger.py
│       │   │   │   │   ├── 0005_ledger_history.py
│       │   │   │   │   └── __init__.py
│       │   │   │   ├── __init__.py
│       │   │   │   └── env.py
│       │   │   ├── models/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── analytics.py
│       │   │   │   ├── base.py
│       │   │   │   ├── funds.py
│       │   │   │   ├── market.py
│       │   │   │   └── portfolio.py
│       │   │   ├── __init__.py
│       │   │   └── session.py
│       │   ├── http/
│       │   │   ├── __init__.py
│       │   │   ├── errors.py
│       │   │   ├── request.py
│       │   │   └── rss.py
│       │   └── __init__.py
│       ├── market/
│       │   ├── __init__.py
│       │   ├── dashboard.py
│       │   ├── etf.py
│       │   ├── industry.py
│       │   └── sectors.py
│       ├── portfolio/
│       │   ├── account/
│       │   │   ├── __init__.py
│       │   │   ├── entries.py
│       │   │   ├── journal.py
│       │   │   └── performance.py
│       │   ├── __init__.py
│       │   ├── exposure.py
│       │   ├── ledgers.py
│       │   └── watchlist.py
│       ├── __init__.py
│       ├── mcp_server.py
│       └── sdk.py
├── tests/
│   ├── architecture/
│   │   └── test_providers.py
│   ├── fixtures/
│   │   ├── responses.json
│   │   ├── routes.txt
│   │   └── strategies.json
│   ├── test_account.py
│   ├── test_backtest_engine.py
│   ├── test_equities.py
│   ├── test_fund_industry_classification.py
│   ├── test_fund_research.py
│   ├── test_gateway.py
│   ├── test_market_dashboard.py
│   ├── test_mcp.py
│   ├── test_platform.py
│   ├── test_research_series.py
│   ├── test_risk.py
│   ├── test_storage.py
│   └── test_workspaces.py
├── .dockerignore
├── .gitignore
├── AGENTS.md
├── DESIGN.md
├── GIT.md
├── README.md
├── alembic.ini
├── mission.md
├── pyproject.toml
├── start.bat
├── start.sh
└── uv.lock
```
<!-- file-tree:end -->
