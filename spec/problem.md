Analyzed client.js:L1-6
Analyzed request.py:L1-45
Analyzed eastmoneyMarketProvider.ts:L170-195
Analyzed valuation.py:L75-105
Analyzed mcp_server.py:L1-140
Analyzed target_profit.py:L1-80

以下为针对当前工作区 `FundForge` 的**只读**全面代码审查（未修改任何文件）。注意当前工作区存在大量未提交修改与未跟踪文件（含资产账本、市场情绪、`GIT.md`、`mission.md` 等），部分问题位于这批改动中。

---

## 一、总体评价与仓库体量

仓库约 **449 个源码/资源文件**（不含 `node_modules`、`.venv`、`.git`、`storage` 等），总计约 **4.06 万行代码**（`.py` 18,227 行 / 272 文件，`.vue` 16,099 行 / 51 文件，`.ts` 3,893 行 / 44 文件，`.css` 1,349 行 / 5 文件，`.js` 889 行 / 16 文件）。

整体呈现出明显的**“新旧两代分层”**：
- **做得好的部分**：`src/fundforge/data/providers/` 总体边界意识强，已配套 [test_providers.py](../tests/architecture/test_providers.py) 做自动化约束；新模块如 [overview/](../apps/web/src/features/market/components/overview)（10 个小组件 + `feed.js`）、`stocks/`、`useResearchBoard.js`、[ledgers.py](../src/fundforge/portfolio/ledgers.py) 结构清晰克制；无 `eval()` / `new Function()` / `v-html` / `innerHTML` / `shell=True` / SQL 拼接等高危写法。
- **核心痛点**：**大文件集中在新旧交叉的前端页面**（最大近 3,000 行）；后端存在**跨层重名与双向依赖**；为了兼容旧逻辑保留了大量历史模式、死桩与双端重复实现；且审查过程中发现数个**真实的数据失真、回测计算错误、事务回滚与安全隐患**。

> 另注：由于跨 Windows 访问 WSL UNC 路径触发 Git `dubious ownership`，`scripts/update_tree.py --check` 未能直接跑通（未改写全局 git config）；已通过 `git -c safe.directory='*'` 只读检查了文件索引，确认无 `.env`、数据库、备份或 `egg-info` 被 Git 误跟踪。

---

## 二、逻辑清晰度、巨型文件与模块化问题

### 1. 前端巨型单文件组件（最突出）

没有数千行的 Python 文件（后端最大为 528 行），但 **Vue 端有严重的巨型组件堆积**：

| 文件 | 总行数 | 拆分（tpl / script / style） | 主要问题 |
| --- | ---: | --- | --- |
| [FundRealtime.vue](../apps/web/src/features/portfolio/components/FundRealtime.vue) | **2,928** | 508 / 1,594 / 826 | 将 **8+ 种职责**塞进一个组件：账本 `localStorage` 持久化与旧数据导入、轮询估值、持仓增删改、买卖与挂单队列、内联搜索弹窗（重复造轮子）、分组拖拽、手写 SVG 走势图、826 行含大量死规则与硬编码浅色色值的 CSS。 |
| [FundBacktest.vue](../apps/web/src/features/backtesting/components/FundBacktest.vue) | **1,424** | 471 / 645 / 306 | 40 字段扁平表单 + 12 分支 `buildParams()` 与后端蛇形参数强耦合；内联 `render()` 子组件 `MoneyField`/`PercentField` 把空串静默转 `0`；末尾存在与 `trend_timing` 重复的不可达兜底分支。 |
| [FundWatchlist.vue](../apps/web/src/features/watchlist/components/FundWatchlist.vue) | **984** | 193 / 446 / 343 | 混杂对比提示条、分组弹窗、批量删除、组内/跨组拖拽、估值轮询与 343 行样式；通过 `window.dispatchEvent('watchlist-updated')` 做跨组件通信，而非 Pinia store。 |
| [FundComparison.vue](../apps/web/src/features/comparison/components/FundComparison.vue) | **807** | 256 / 453 / 96 | 模板硬编码约 22 行几乎相同的 `<tr>` 对比块（约 175 行），未使用数据驱动配置。 |
| [FundDetail.vue](../apps/web/src/features/funds/components/FundDetail.vue) / [StockPopup.vue](../apps/web/src/features/market/components/StockPopup.vue) / [FundBasicInfo.vue](../apps/web/src/features/funds/components/profile/FundBasicInfo.vue) | 660 / 641 / 638 | — | 遗留 Options API / `setup()` 混用，手动 `echarts.init` + `window.resize`（未统一复用 `useEChart` 或 `VChart`）。 |

对比：最新的 `features/market/components/overview/`（10 个文件，单文件 29–313 行）模块粒度与主题适配都非常健康，是全项目前端的标杆。

### 2. 目录平铺与“同名不同义”造成的认知噪音

仓库**没有**单个目录塞进上百个无关文件的问题（除 `docs/images/` 25 张截图外，最多直属文件为 10 个），但存在**过度碎片化、职责放错目录和严重重名**：

- **6 个 RSS 来源目录过度拆分**：`data/providers/{bbc,cnbc,dowjones,ecb,federalreserve,ft}/` 合计 12 个文件仅 38 行代码，每个只是一行封装 `infrastructure.http.rss.headlines(url, name)`。合并为一个 `providers/rss/api.py` 注册表即可消除 5 个冗余目录（保留各自 `source` 标识）。
- **`providers/sse/` 不是外部 HTTP 来源**：[sse/api.py](../src/fundforge/data/providers/sse/api.py)（25 行）只是本地静态休市日补丁，更适合放 `core/calendars.py` 或 `data/markets/calendars.py`。
- **同名不同层/不同义严重干扰定位**：
  - [analytics/exposure.py](../src/fundforge/analytics/exposure.py)（528 行，关键词/持仓行业分类规则） vs [portfolio/exposure.py](../src/fundforge/portfolio/exposure.py)（104 行，账本市值核算与一层穿透），完全是两回事。
  - [core/nav.py](../src/fundforge/core/nav.py) vs [data/cleaning/nav.py](../src/fundforge/data/cleaning/nav.py)（后者仅 28 行 `with_cumulative()`）。
  - [market/dashboard.py](../src/fundforge/market/dashboard.py)（基金分类排行中位数） vs `data/markets/dashboard/`（全球市场大盘）。
  - [data/funds/etf.py](../src/fundforge/data/funds/etf.py) vs [market/etf.py](../src/fundforge/market/etf.py)；[data/markets/sectors.py](../src/fundforge/data/markets/sectors.py) vs [market/sectors.py](../src/fundforge/market/sectors.py)。
  - [services/data-bridge/src/models/stock.ts](../services/data-bridge/src/models/stock.ts)（仅 9 行）与 `src/types/` 目录命名不一致。
- **`src/fundforge/funds/` 与 `data/` 之间双向耦合（分层倒置）**：`funds/industry.py` 反向导入 `analytics/exposure.py` 的私有 `_` 辅助函数 + `data/gateway.py` + ORM 模型；`funds/storage.py` 依赖 `data/cache/disclosures.py` 和 `data/pipelines/valuation.py`；而 `data/pipelines/` 又回过头导入 `funds/`。另外 [funds/codes.py](../src/fundforge/funds/codes.py) 只有 6 行且仅导出带下划线前缀的 `_normalize_fund_code()`，却被全仓库跨模块调用。
- **`data/cache/`（10 文件）职责混杂**：[data/cache/market.py](../src/fundforge/data/cache/market.py) 实际是 HTTP 基类 `MarketClient` + 无界类字典 `_cache`（且 `baidu/client.py` 复用同名类覆盖）；仓库同时维护了 **4 套**互不相通的内存缓存实现（`QueryCache`、`cache/http.py`、`MarketClient._cache`、`SectorCache._cache`），策略（FIFO/LRU、有界/无界、`monotonic()`/`time.time()`、`deepcopy`）各不相同。
- **`data/gateway.py` 职责过胖**：继承 `MarketGateway`，同时混杂 ORM 查询、5 种详情来源决策、`data_service` 质量校验、延迟导入与 `print()` 日志。

### 3. 架构边界漏洞（绕过 `test_providers.py` 检查）

- **隐式跨来源传递耦合（高）**：[cleaner.py](../src/fundforge/data/providers/eastmoney/fund/cleaner.py#L5) 导入了 [data/cache/stocks.py](../src/fundforge/data/cache/stocks.py) 的 `StockService`，而后者又导入了 `biying`、`mairui` 并在 `references()` 中调用 `data_bridge`，同时把东财内部代码规则（`6990116 -> 06990`）写死在 `data/cache/` 里。结果是 **eastmoney 传递依赖了另外三个来源**，`test_providers.py` 完全没有拦截到。
- **`providers/akshare/` 违规放了业务清洗代码**：`data/AGENTS.md` 规定 `akshare/` 只放共享 SDK 运行时锁，但 `akshare/sectors.py`（42 行）是行业表归一化器（且 `_safe_float` 默认补 `0.0`），被 `ths` 与 `eastmoney` 直接跨源导入（而 `test_providers.py:32` 特意为 `akshare` 开了白名单）。

---

## 三、技术债、历史兼容包袱与无用/冗余代码

1. **旧品牌 `gofund` / `fund-analysis-frontend` 残留**
   - [services/data-bridge/package.json](../services/data-bridge/package.json)：`"name": "gofund-data-service"`、`"description": "GoFundBot stock-sdk HTTP data source wrapper"`。
   - [services/data-bridge/src/index.ts](../services/data-bridge/src/index.ts#L10) 与 [health.routes.ts](../services/data-bridge/src/routes/health.routes.ts#L12) 仍输出 `'gofund data service started'` / `'gofund-data-service'`。
   - [apps/web/package.json](../apps/web/package.json)：`"name": "fund-analysis-frontend"`。
   - 前端 `localStorage` 键 `'gofundbot-theme'`（`index.html:11`、`WorkspaceLayout.vue:303`）、`'gofundbot_user'`（`FundRealtime.vue:1947`）及导出文件名 `gofundbot-realtime-*.json`（`FundRealtime.vue:1798`）。

2. **确认为死代码 / 占位桩 / 无用资产的文件与表**
   - [akshareMarketProvider.ts](../services/data-bridge/src/providers/akshare/akshareMarketProvider.ts)（77 行）：**100% 死 TODO 桩**，所有方法均 reject HTTP 501，内部无任何引用，可直接删除。
   - `FundNavHistory` ORM 模型（`infrastructure/database/models/funds.py:106`）：生产代码零引用，仅在测试 `test_platform.py:148-158` 中出现。
   - `data/funds/etf.py::etf_performance`：API/SDK/MCP 均未调用，仅测试 `test_fund_research.py:245` 调用。
   - `infrastructure/http/errors.py::RateLimitError`（42 行）：全仓未使用；同文件 `class ConnectionError` 还遮蔽了 Python 内建异常。
   - `backtesting/engine.py:46,98`：未文档化的旧别名 `"kpi_analysis"`（等同于 `"fixed_amount"`）。
   - `FundRealtime.vue` 内大量死代码块：`v-if="false"`（`:144-158`）、未使用的 `toggleCollapse` / `toggleSelectFund` / `getFundSparklinePoints` / `addFundToRealtime` / `batchAddFunds` / `clearHolding` / `refreshMs` / `isTradingTime` / `username` / `handleClickOutside` 以及十余个失效 CSS 选择器；`FundDetail.vue` 的 `processedAcWorthTrend` 与 `FundChart.vue` 的 `acWorthTrend` prop 已废弃；`FundComparison.vue` 重复了 `getSharpClass` 与 `getSharpeClass`；`StockPopup.vue` 的 `setKlineRange` 与 `.chart-period-tabs` 为死代码；`FundWatchlist.vue` 留有 `.rotating` 死样式与 `lg-interactive` 旧玻璃态类名。
   - [style.css](../apps/web/src/style.css)（`:72-120`）保留了约 48 个 `--glass-*` / `--accent-navy` 等旧玻璃拟态过渡别名。
   - **本地备份文件**（已被 `.gitignore` 忽略，未入库）：`storage/backups/funds-before-refactor.db`（2.5 MB），属重构前遗留本地副本，如需释放空间可由你自行决定清理。
   - **迁移链历史包袱**：[0002_task_queue.py](../src/fundforge/infrastructure/database/migrations/versions/0002_task_queue.py) 为空占位迁移（保留仅为维持链不断裂）；同时 `session.py` 和 `migrations/env.py` 在执行 Alembic 升级前都会调用 `Base.metadata.create_all()`，导致迁移脚本普遍用 `has_table()` 防御且掩盖了表结构漂移（例如 `0001` 没有建表语句、`downgrade()` 全是空操作）。

3. **兼容分支复杂度与双端重复实现**
   - **5 套基金详情来源模式**（`integrated` / `ths` / `legacy` / `data_service` / `auto`）加上散落 5 处的 `DISABLE_AKSHARE_FALLBACK` 环境变量判断；`data_service` 分支跳过 `_store_detail()` 写库，而其他模式会双写 `FundDisclosure` 与旧 `FundPortfolio`（`pipelines/detail.py`）。
   - **旧 `data/markets/overview.py` 与新 `data/markets/dashboard/` 重叠**：`overview.py` 里仍用旧 `_safe_float` 把缺失值转为 `0.0` / `"+0.00%"`，且 `sector_rows(limit)` 忽略了传入的 `limit`。
   - **Python 与 TypeScript 双端大量独立重写**：东财（`pingzhongdata`、`fundgz`、`fundcode_search`、`push2`、`kuaixun`）、腾讯行情、百度快讯、财联社快讯在两边各写一套解析与错误处理；TS 侧 `fundService.ts` / `marketService.ts` / `stockService.ts` 之间重复了 `toServiceResult()` 与 `normalizeDate()`。
   - **前端多格式旧数据兼容**：`FundRealtime.vue` 保留 `importLegacy` 及多套 `realtime_*` 旧键兼容；日期正则、收益率格式化在前端 4–8 个文件内重复拷贝，且有 10 处使用 UTC `.toISOString().slice(0, 10)`（在东八区 `00:00–08:00` 会取错日期）。

---

## 四、审查中发现的高优先级缺陷与风险

除结构问题外，以下实质性 Bug 与安全/可靠性隐患建议优先处理：

### 1. 金融计算与数据口径失真（高）
- **回测静默丢弃手续费**：[target_profit.py](../src/fundforge/backtesting/strategies/trading/target_profit.py#L59) 的 `buy/sell_lot/sell_all` 全部硬编码 `fee = 0.0`；[double_down.py](../src/fundforge/backtesting/strategies/investment/double_down.py#L45) 开头将 `fee_rate` 置 `0`，但 `engine.py` 仍在 `strategy_config` 里原样回显用户传入的 `fee_rate`。
- **`ma_timing` 静默零交易**：`engine.py` 只预计算了 `[10, 20, 60]` 三条均线，用户传入其他 `ma_days` 时 [ma_timing.py](../src/fundforge/backtesting/strategies/timing/ma_timing.py) 每根 K 线都读到 `None` 而静默不交易。
- **跨策略指标口径不统一**：`metrics.py` 中定盈计划使用**线性年化**，其他策略使用**复利年化**；`analytics/risk.py` 的 `max_drawdown` 为**正数**、`volatility > 500` 判异常，而 `metrics.py` 最大回撤为**负数**、`comparison.py` 用 `volatility_1y > 1000` 判异常；`execution.py::_sell` 不扣减 `invested`，而 `double_down`/`target_profit` 扣减。
- **缺失值被静默转 `0` / 单位猜测放大 100 倍**：
  - [data_bridge/mapper.py](../src/fundforge/data/providers/data_bridge/mapper.py#L204) 的启发式判断 `round(ratio * 100, 4) if 0 < ratio <= 1 else ratio` 会把 `0.5%` 静默放大成 `50%`。
  - [eastmoneyMarketProvider.ts](../services/data-bridge/src/providers/eastmoney/eastmoneyMarketProvider.ts#L184) **写反了字段**：`dataNode.f57 ?? dataNode.f58`（`f57` 是代码，`f58` 是名称）。
  - `eastmoney/fund/cleaner.py:275,280`、`eastmoneyFundProvider.ts:265`（仅对 idx 0 伪造 `0`）、`fundParsing.ts:165`、`data_bridge/market.py:58,74`、`tencent/client.py:171,239`、`sina/indices.py:197` 均存在把缺失值转为 `0` 的问题。
  - [FundRealtime.vue](../apps/web/src/features/portfolio/components/FundRealtime.vue#L1656-L1660) 用精确浮点 `=== 0` / `< 0` 判断全部卖出，可能残留 `1e-16` 份额或误拒清仓；第 `:491` 行 `parseFloat(...).toFixed(4) || '—'` 会显示 `¥NaN`。

### 2. 安全与稳定性隐患（高）
- **全局关闭 TLS 校验**：[infrastructure/http/request.py](../src/fundforge/infrastructure/http/request.py#L29) 模块导入即执行 `urllib3.disable_warnings()` 且默认 `verify=False`；`data/cache/market.py`、`baidu/*`、`eastmoney/market_data/news.py`、`sina/indices.py`、`jijinhao/metals.py` 也大量硬编码 `verify=False`。
- **CORS 保护遗漏非账本写接口**：[apps/api/main.py](../apps/api/main.py#L18) 的 `CORS(app, resources={r"^(?!/api/ledgers).*": {"origins": "*"}})` 排除了 `/api/ledgers`，但将 `/api/watchlist*`（POST/PUT/DELETE）、`/api/fund/search/update`（POST）、`/api/backtest/*`（POST）完全暴露给任意跨域站点；同时 `data-bridge/src/app.ts` 未设 `CORS_ORIGIN` 时也默认反射任意 Origin。
- **事务被内层 `db.rollback()` 误回滚**：[valuation.py](../src/fundforge/data/pipelines/valuation.py#L93) 在 `_upsert_fund_estimate()` 内捕获 `Exception` 后调用 `db.rollback()`，会把外层 `_store_detail()` 先前写入的 `save_sections()` 等一并悄悄回滚（应使用 `db.begin_nested()` SAVEPOINT）。
- **TS 数据服务 13 倍重复请求 + 定时器泄漏**：`eastmoneyFundProvider.ts` 在单次未缓存的 `getFundDetail()` 中独立下载 `pingzhongdata/{code}.js` **最多 13 次**；`fundService.ts:235` 的 `withTimeout()` 从未 `clearTimeout` 也未传 `AbortSignal`，超时后请求仍在后台跑并继续写缓存。
- **TS 缓存上限 `NaN` 退化**：`services/data-bridge/src/core/cache.ts:121,76` 当 `CACHE_MAX_ENTRIES` 非数字时会得到 `NaN`，导致每次 `set()` 执行 $O(n \log n)$ 排序却不淘汰任何条目。
- **前端竞态、死循环与轻量 XSS**：
  - `FundComparison.vue:464-468` `setTimeout(initChart, 100)` 无上限重试且卸载不清理。
  - `FundRealtime.vue:1734-1766` 挂单结算 `await` 后整表覆写 `pendingTxns`，可能覆盖期间新增/取消的挂单；`FundBacktest.vue`、`FundComparison.vue`、`FundDetail.vue`、`StockPopup.vue` 均缺少 `AbortController` / 请求序号保护。
  - `FundChart.vue:356`、`FundComparison.vue:509`、`FundHolderStructure.vue:130`、`FundAssetAllocation.vue:188` 的 HTML tooltip 未转义上游 `seriesName`；`FundResearch.vue:156,179` 与 `GlobalNews.vue:33` 的 `:href` 未校验 `https?://` 协议（`StockResearch.vue:243` 已做校验）。
  - [client.js](../apps/web/src/shared/api/client.js#L5) 默认 Axios 超时高达 **600,000 ms（10 分钟）**，上游卡死时前端回退链路会被拖满 10 分钟。
- **连接池泄漏、线程安全与重试风暴**：
  - `infrastructure/http/request.py` 每次重试都新建且不关闭 `Session`，最多可达 6×3 = **18 次请求**；`data/cache/market.py` 与 `data_bridge/client.py` 同样每请求新建 `Session` 未关闭。
  - `data/cache/stocks.py` 构造时启守护线程，无锁更新 `self.stock_details`，非原子写 JSON（`fund_list.py`、`cache/sectors.py` 同样非原子写）。
  - `data/cache/dashboard.py` 用 `@lru_cache(maxsize=80)` 缓存按 key 的锁，超过 80 个 key 会淘汰正在使用的锁，破坏并发合并；且同一 `QueryCache` 同时存 `key` 和 `("last", key)` 使实际容量减半。
- **API 异常吞没与响应不一致**：`routes/workspace/watchlist.py` 与 `backtesting.py` 缺少 JSON body 类型校验（非 dict 触发 500）；`apps/api/main.py` 未注册通用 HTTP 异常 JSON 处理器；`ledgers.py` 绕过 `get_db()` 自建 `FundForge(SessionLocal)`；多处 `except Exception` 直接将原始 `str(e)` 暴露在 500 响应里；核心业务存在 **30+ 处 `print()`**（迫使 `mcp_server.py` 用 `redirect_stdout(sys.stderr)` 兜底）。

---

## 五、其他值得整改之处

- **依赖声明失配**：
  - `services/data-bridge/package.json` 使用 `"express": "^4.21.2"` 却配了 `"@types/express": "^5.0.0"`，且 `"stock-sdk": "2.0.0-beta.1"` 锁死在 beta 版。
  - `apps/web/tsconfig.json` 只包含 `src/**/*.ts` 与 `src/**/*.vue` 且未开 `checkJs`，导致 **全部 14 个 `.js` 文件（含所有 `api.js`、`positions.js`、`client.js`、`feed.js`、`useResearchBoard.js`）及 49 个未加 `lang="ts"` 的 `.vue` 文件**处于 `vue-tsc` 类型检查盲区。
- **测试分布严重失衡**：
  - `services/data-bridge/`：**0 个测试文件**。
  - `apps/web/`：仅 1 个测试文件（`positions.test.js`，46 行），且 `package.json` 没有 `test` 或 `lint` 脚本。
  - `tests/architecture/test_providers.py` 遗漏了传递跨源依赖、禁用 `verify=False`、禁用 `sqlite.insert`、TS 死桩与缺失值转 `0` 校验。
- **数据库与部署**：
  - [session.py](../src/fundforge/infrastructure/database/session.py) 未开启 SQLite `WAL`、`foreign_keys=ON`、`synchronous=NORMAL`；`data/cache/disclosures.py:5` 直接导入 `sqlalchemy.dialects.sqlite.insert` 且 `session.py` 写死 SQLite `connect_args` 与 `BEGIN IMMEDIATE`，与 `FUNDFORGE_DATABASE_URL` 可配置宣称不符。
  - `FundWatchlist.group_id` 缺外键；`StockIndustry.stock_code` 声明 `String(6)` 却写入美股/带后缀代码；三套时间口径并存（本地 naive / UTC naive / UTC aware）。
  - Docker 容器用 Flask 开发服务器直接跑生产，健康检查每 10 秒打 `/api/data/stats`（4 次 COUNT + 1 次 GROUP BY）而非轻量 `/api/health`。
  - `一键启动.bat` 每次启动无条件执行 `npm ci`，且 `scripts/dev/api_port.py` 写死 `5176` 忽略 `FLASK_PORT`。
- **文档膨胀与漂移**：
  - [AGENTS.md](../AGENTS.md) 达 **712 行 / 53 KB**（内嵌完整 442 文件树），已超过单次上下文加载上限被截断，建议将自动生成的文件树拆到独立 `docs/FILE_TREE.md`。
  - [docs/architecture/fundforge.md](../docs/architecture/fundforge.md) 的 MCP 工具清单仅列了 19 个，而 [mcp_server.py](../src/fundforge/mcp_server.py) 实际注册了 **44 个工具**（其中约 16 个无 `description`，`update_watchlist` / `save_ledger` 参数为无类型 `dict`）。
  - `services/data-bridge/README.md` 漏列 `tencent`/`akshare` 与 `CACHE_MAX_ENTRIES`，且宣称批量上限 50 但代码未强制执行。
  - `tests/fixtures/routes.txt` 末尾 8 条路由未按字母序排列。
- **其他具体小 Bug**：
  - [funds/industry.py](../src/fundforge/funds/industry.py)：`_fetch_stock_industry_batch()` 正则 `^\d{5,6}$` 丢弃了所有美股代码；存在 N+1 查询；回写 `fund_industry_tag` 覆盖丢弃 5 个字段。
  - [analytics/exposure.py](../src/fundforge/analytics/exposure.py)：存在不可达死分支；`'AI'` 等短关键词子串匹配会误命中 `CHINA`/`MAIN` 等词。
  - [data/cache/fund_cache.py](../src/fundforge/data/cache/fund_cache.py)：JSON 未变化时不刷新 `updated_time`，可能导致 `is_data_fresh()` 永久过期。
  - [data/markets/sectors.py](../src/fundforge/data/markets/sectors.py)：原地修改缓存字典；用简单工作日判断替代 `sse.calendar()`；无论实际来源是同花顺还是东财均标注 `source="akshare"`。
  - [portfolio/watchlist.py](../src/fundforge/portfolio/watchlist.py)：`get_watchlist()` 存在 N+1 查询，`refresh_watchlist_estimates()` 串行拉取。

---

## 六、分阶段整改建议

1. **P0（先止血：算对账、保安全）**
   - 修复 `target_profit.py`/`double_down.py` 手续费丢失与 `ma_timing.py` 动态均线；统一 `annual_return` / `max_drawdown` / `invested` 口径。
   - 修复 `valuation.py` 的 `db.rollback()` → `with db.begin_nested():`。
   - 修复 `eastmoneyMarketProvider.ts` 的 `f57`/`f58` 颠倒、`mapper.py:204` 比例猜测、各处缺失值转 `0`；TS `withTimeout` 增加 `AbortSignal` 与 `clearTimeout`，并合并单次详情内 13 次 `pingzhongdata` 下载。
   - 开启 TLS `verify=True` 并移除全局 `urllib3.disable_warnings()`；收紧 `apps/api/main.py` 与 `data-bridge/src/app.ts` 的 CORS；修复 `FundRealtime.vue` 浮点清仓判断、挂单竞态与 `¥NaN`、`FundComparison.vue` 无限重试与 XSS、以及 `client.js` 的 10 分钟超时。
2. **P1（清包袱：去冗余、补防线）**
   - 删除死代码：`akshareMarketProvider.ts`、`FundNavHistory`、`RateLimitError`、`kpi_analysis` 与 `FundRealtime.vue` 内死逻辑/死样式；统一改掉 `gofund` 遗留命名（`localStorage` 键迁移需兼顾旧用户）。
   - 将 `data/cache/stocks.py` 迁移并切断 `eastmoney -> stocks -> biying/mairui/data_bridge` 传递依赖；把 `akshare/sectors.py` 移至 `cleaning/`，6 个 RSS 包装目录合并为注册表，收敛 4 套缓存与 `print()` 日志。
   - 给 `apps/api` 增加统一 JSON 请求体校验、错误处理器、`/api/health` 与生产 WSGI 启动；启用 SQLite `WAL` / `foreign_keys=ON`；修复 `express@4` 与 `@types/express@5` 错配。
   - 为 `data-bridge` 与前端核心计算（`FundRealtime` 结算、`FundBacktest` 参数映射、日期格式化）补单元测试，扩展 `test_providers.py` 检查传递依赖与 `verify=False`。
3. **P2（重塑结构：拆巨石、稳边界）**
   - 拆分 `FundRealtime.vue`（抽出 `useFundPositions`/`useTradeQueue`/`useLedgerStorage` 与弹窗/卡片子组件）、`FundBacktest.vue`（策略注册表驱动）、`FundWatchlist.vue`（迁入 Pinia store）、`FundComparison.vue`（数据驱动表格）。
   - 解散 `src/fundforge/funds/`，重命名 `analytics/exposure.py`、`data/cleaning/nav.py`，将 `src/fundforge/market/` 并入 `research/` 或 `application/`，合并 `overview.py` 到 `dashboard/`，统一日期/时间口径为 UTC ISO。
   - 逐步收敛基金详情来源模式，推动前端全量 `<script setup>` 与开启 `checkJs` / 渐进 TS 化；拆分 `AGENTS.md` 文件树并同步 `docs/architecture/fundforge.md` 的 44 个 MCP 工具清单。
