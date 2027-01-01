# Architecture

本文档描述 FundForge 的高层架构、顶层模块边界、核心数据流与不可打破的设计不变量。日常开发规范与命令见 [AGENTS.md](AGENTS.md)，快速启动见 [README.md](README.md)，细粒度数据契约与计算公式见 [docs/reference/](docs/reference/data-contracts.md)。

---

## 1. 鸟瞰图（Bird's-Eye View）

FundForge 是本地运行的**多资产管理与市场研究工作台**，把个人资产账本（公募基金、A 股、活期现金、一层股票穿透、真实交易流水与 TWR/XIRR）与市场研究（全球市场大盘、个股研究、公募深度研究与披露、同类对比、投研看板、策略回测）集成在同一个本地工作台中。

系统采用**无头核心 + 分层模块化单体（Headless Modular Monolith）+ 可选独立数据桥接服务（Sidecar）**架构：
- **核心业务无头化**：所有取数、清洗、分析、回测、账本记账与风险计算都收敛在 Python 包 `src/fundforge/` 中，不依赖 Web 框架、Flask 或 LLM，供浏览器（经 Flask HTTP）、脚本/定时任务（经 Python SDK）和 AI 工具（经本地 stdio MCP）复用同一套逻辑。
- **核心非功能目标**：本地优先（账本默认保存在本机，行情请求会携带标的代码，授权的 MCP 客户端可以读取账本）、数据源可替换与故障隔离、金融口径诚实可追溯（标注来源、单位、时间与缺失值）、支持离线测试与可复现快照。

---

## 2. 技术架构

| 层级 | 技术栈与关键版本（源自仓库配置） | 作用 |
| --- | --- | --- |
| **前端工作台**（`apps/web`） | Vue `^3.3.4`、Pinia `^3.0.4`、Vue Router `^4.6.5`（Hash 路由）、ECharts `^5.4.3` / vue-echarts `^6.6.1`、Axios `^1.5.0`、Vite `^6.4.6`、TypeScript `^5.9.3` / vue-tsc | 浏览器 SPA；构建产物由 Flask 同源托管 |
| **HTTP API 宿主**（`apps/api`） | Flask `>=3.1,<4` | 同源提供静态页面与 `/api/*` REST 接口，负责参数、Origin 校验与请求级 DB 会话 |
| **核心业务与数据层**（`src/fundforge`） | Python `>=3.11`、SQLAlchemy `>=2.0.25,<3`、Alembic `>=1.14,<2`、requests、curl-cffi、BeautifulSoup4、exchange-calendars、AKShare、BaoStock `0.8.9`、yfinance；可选 `mcp>=1.12,<2` | 领域逻辑、多源数据网关、风险/收益/归因、回测引擎、SDK 与 stdio MCP server |
| **本地存储** | SQLite（默认 `storage/database/funds.db`）+ 本地 JSON 文件缓存（`storage/cache/`）+ 浏览器 `localStorage`/`sessionStorage` | 账本/流水/自选/基金快照/披露存档持久化与局部缓存 |
| **数据桥接服务**（`services/data-bridge`） | Node.js `>=18`、Express `^4.21.2`、TypeScript `^5.7.2`、tsx `^4.19.2`、stock-sdk `2.0.0-beta.1` | 独立的 TypeScript HTTP 服务（默认本机 `127.0.0.1:3100`），提供 `ProviderChain` 封装与降级 |
| **打包与部署** | `uv`（`uv.lock`）、npm、Docker Compose（`deploy/compose.yaml`） | 本地一键启动（`start.sh` / `start.bat`）或双容器部署 |

**架构演进要点**：已移除旧版独立筛选页、`/api/data-service/*` 与 `/api/eastmoney/*` 透传接口以及后台任务队列 worker；投研看板改为无数据库在线计算 + 浏览器 `sessionStorage` 分区缓存；工作台与 Flask API 统一收口到同源端口 `5176`。

---

## 3. 核心数据流

### 链路 A：基金详情查询（多源聚合 + 不可变快照）
1. **调用入口**：浏览器经 `apps/web/src/features/funds/api.js` 请求 `GET /api/fund/<fund_code>`（或 SDK 调用 `FundForge().get_detail`、MCP 调用 `fund_detail`）。
2. **传输层**：`apps/api/routes/instruments/funds.py` 解析参数与 `source`，从 `dependencies.py` 获取请求级 SQLAlchemy 会话，调用 `DataGateway.fund_detail`。
3. **管线层**：`data/pipelines/detail.py::load_detail` 先尝试在线查询，调用 `DataGateway.fetch_detail` → `data/funds/detail_sources.py`。
4. **来源层**：按策略（默认 `integrated`）从 `data/providers/<来源>/api.py` 取数（东财、同花顺、证监会、新浪估值，或经 `data_bridge` 调 `services/data-bridge`），经 `data/cleaning/` 统一单位、日期与缺失值。
5. **落库与返回**：`data/cache/snapshots.py` 通常将压缩详情写入 `fund_detail_snapshot`（保留 24 小时），响应附带 `_data_source` 与 `_snapshot` 供追溯和回测锁定。在线无结果时，`integrated` 和 `ths` 优先复用同模式的有效快照，保留原 ID 和采集时间。详见[回退规则](docs/reference/data-contracts.md#基金详情来源策略与快照)。

### 链路 B：本地账本估值、交易与收益重建
1. **写入路径**：前端 `AssetLedger.vue` / `FundRealtime.vue` / `AccountView.vue` 提交带 `revision` 的请求至 `apps/api/routes/workspace/ledgers.py`。
2. **事务边界**：`portfolio/ledgers.py` 与 `portfolio/account/journal.py` 在单个数据库事务内校验 `revision`（冲突返回 HTTP `409`），同步更新 `asset_ledger` 与 `ledger_entry`。
3. **估值与穿透**：`portfolio/exposure.py` 经 `DataGateway.fund_quote` 和股票报价计算市值、日盈亏与一层股票披露敞口，标明 `estimated` / 成本替代。
4. **核算引擎**：`portfolio/account/performance.py` 反向还原历史持仓并取历史报价，`analytics/account/returns.py` 与 `attribution.py` 计算 TWR、XIRR 与波动贡献，报告缓存于 `ledger_valuation`。

### 旁路：TypeScript 数据桥接服务（`services/data-bridge`）
`src/index.ts` → `app.ts` → `routes/` → `services/` → `core/providerChain.ts` → `providers/<来源>/index.ts`（`stock-sdk` / `eastmoney` / `tencent` / `baidu` / `cls`）。Python 端仅通过 `data/providers/data_bridge/` 调用该协议，两个运行时各自独立维护来源适配。

---

## 4. 代码地图（Code Map）

这里列出模块职责，完整文件树由脚本维护在 [AGENTS.md](AGENTS.md#6-仓库文件树)：

- `apps/api/`：**HTTP 传输层**。注册蓝图（`routes/instruments/`、`routes/workspace/`、`routes/analysis/`、`routes/system.py`），处理请求解析、Origin 校验、异常映射与 DB 会话生命周期；**不包含业务计算**。
- `apps/web/`：**浏览器工作台**。`src/app/` 管哈希路由、布局与 Pinia 工作台状态；`src/features/` 按业务切分（`market/`、`funds/`、`stocks/`、`comparison/`、`research/`、`portfolio/`、`watchlist/`、`backtesting/`）；`src/shared/` 沉淀共享组件、图表主题、明细表与请求客户端。
- `src/fundforge/core/`：**基础设施内核**。统一路径与配置（`settings.py`）、业务异常（`errors.py`）、基金代码与净值清洗、JSON 工具。
- `src/fundforge/data/`：**统一金融数据层**。对外统一暴露 `gateway.py::DataGateway`；内部按职责隔离：`providers/`（来源适配）、`cleaning/`（通用清洗）、`cache/`（内存缓存、冷却与快照）、`funds/` 与 `markets/`（跨源选择与整合）、`pipelines/`（详情/估值/对比/行业批处理与写库）。
- `src/fundforge/analytics/`：**纯计算分析层**。风险指标（`risk/`）、账户收益与归因（`account/`）、基金对比（`comparison.py`）、技术指标与行业标签；原则上只依赖输入数据，易离线验证。
- `src/fundforge/backtesting/`：**策略回测引擎**。`service.py` 组织输入（支持锁定快照），`engine.py` 分派 `strategies/{allocation,investment,timing,trading}/`，核算与绩效独立拆分。
- `src/fundforge/portfolio/`：**本地持仓域**。自选分组（`watchlist.py`）、多资产账本（`ledgers.py`）、股票穿透（`exposure.py`）与交易流水/估值重建（`account/`）。
- `src/fundforge/application/` & `market/`：**跨模块用例与市场聚合**。协调数据层、分析层与缓存，避免路由层拼装复杂流程；`sdk.py`（`FundForge`）与 `mcp_server.py` 为同层对外入口。
- `src/fundforge/infrastructure/`：**外部基础设施适配**。SQLAlchemy 模型与 Alembic 迁移（`database/`）、文件缓存原子写（`cache/`）、HTTP 与 RSS 传输（`http/`）。
- `services/data-bridge/`：**独立 TS 数据服务**。对外端口 `3100`，遵循 `routes → services → providers` 分层。
- `deploy/` & `scripts/`：Docker Compose / Dockerfile 与本地启动端口检查等辅助脚本。
- `tests/`：Python 离线/集成/契约测试；`tests/architecture/` 强制校验模块依赖边界，`tests/fixtures/` 存放路由清单与回归样本。

---

## 5. 架构不变量（Invariants）

修改或新增代码时严禁打破以下边界（部分由 `tests/architecture/test_providers.py` 自动断言）：

1. **核心业务独立于传输层**：`src/fundforge/` 禁止导入 Flask 或依赖 HTTP 请求上下文；新投研能力先验证脱离 Web 可调用，再接入 HTTP、SDK 与 MCP。
2. **供应商严格隔离**：每个上游在 `src/fundforge/data/providers/<来源>/` 独立维护。源外代码只能导入该目录的 `api.py`；来源之间禁止互导内部实现（唯一例外是共享运行时 `akshare.runtime`）；供应商禁止导入数据库模型或直接写业务表；上游 HTTP/HTTPS URL 禁止泄漏到 `providers/` 之外（TS `services/data-bridge` 同理，服务层只经 `providers/<来源>/index.js` 导入）。
3. **公共清洗与缓存不反向依赖来源**：`data/cleaning/` 和 `data/cache/` 禁止导入 `data/providers/`，只通过参数接收数据或刷新函数。
4. **取数统一收口**：业务层统一经 `DataGateway`（或共享实例 `gateway`）取数；跨源策略、降级、单位归一化与缓存留在数据层。
5. **传输安全**：所有 HTTP 采集默认校验 TLS 证书，禁止 `verify=False` 或屏蔽证书警告。
6. **金融口径诚实性**：缺失值保留 `null`/`None` 而不补零；单次序列不混拼不同复权口径或不同排行来源；披露报告期不等于公告可得日；货币基金收益与近期披露日报禁止写入历史净值回测；估算涨跌幅禁止配给公布净值。
7. **状态与快照约束**：基金快照不可变（24 小时有效期，代码不匹配或过期返回 `409`）；账本和流水写入必须校验 `revision`（冲突返回 `409`）且在单事务内原子更新；回测指定快照时只读快照、禁止联网补齐。
8. **接口与路由同源安全**：Flask 写请求带 `Origin` 时必须同源；`services/data-bridge` 未显式配置 `CORS_ORIGIN` 时拒绝跨域读取；MCP server 独占 stdout 用于 JSON-RPC，所有日志/输出必须重定向到 stderr。

---

## 6. 横切关注点（Cross-Cutting Concerns）

- **错误处理**：Python 业务层抛出 `fundforge.core.errors.ServiceError(payload, status)`，由 `apps/api/main.py` 统一转为 JSON HTTP 响应；HTTPException 在 `/api/` 路径下也包装为 JSON。`services/data-bridge` 经 `core/errors.ts` 和 `core/response.ts` 输出统一 `{ success: false, error: { code, message, detail? }, meta }`。
- **配置与路径**：`src/fundforge/core/settings.py` 在导入时加载 `<FUNDFORGE_HOME>/.env` 并集中定义 `storage/database/funds.db`、`storage/cache/`、`storage/backups/` 与 `apps/web/dist`；`FUNDFORGE_DATABASE_URL` 可覆盖数据库连接。`services/data-bridge` 独立读取自身目录下的 `.env`。
- **数据库生命周期**：`infrastructure/database/session.py::init_db()` 使用 `BEGIN IMMEDIATE` 串行化 SQLite 启动建表与 Alembic `upgrade("head")`，防止多进程（API + SDK）并发初始化冲突。使用 `get_db()` 的路由按请求复用会话并在 `teardown_appcontext` 关闭。账本路由向 SDK 注入 `dependencies.SessionLocal`，SDK 的数据库操作按调用创建会话（可注入 `session_factory` 隔离测试）。
- **缓存、冷却与降级**：通用查询缓存见 `data/cache/queries.py`，板块缓存见 `data/cache/sectors.py`，大盘最近成功快照位于 `data/cache/dashboard.py`（失败时可返回 24 小时内旧值并标 `stale`），上游 HTTP 冷却/熔断局部隔离（如东财熔断器），文件缓存采用原子替换（`infrastructure/cache/files.py`）。投研看板在浏览器 `sessionStorage` 分区缓存。
- **可观测性与审计**：按接口检查实际存在的 `source`、`upstream` / `_data_source`、`failed_sources`、`fallback`、`missing` 与采集时间（`updated_at` / `captured_at`），便于排查断源、延迟与口径差异。

---

## 7. 关键权衡与背景

- **为什么用 SQLite + 模块化单体，而不上 Postgres/微服务？** 个人本地工作台追求零外部服务依赖、开箱即用与强本地事务一致性；`FUNDFORGE_DATABASE_URL` 可指定另一份 SQLite 库。连接参数和 `BEGIN IMMEDIATE` 依赖 SQLite，切换数据库引擎还需改造会话和迁移逻辑。
- **为什么同时保留 Python 直连和 TypeScript `data-bridge`？** `stock-sdk` 等生态位于 Node.js，而核心投研、回测、AKShare/yfinance/SQLAlchemy 位于 Python；将两者作为松耦合 HTTP 协议隔离，既能复用 Node 生态也能保证 Python 端独立回退。
- **为什么不做通用上游透传接口？** 早期 `/api/eastmoney/*` 与 `/api/data-service/*` 会让业务与前端耦合上游响应结构，已改为面向业务语义的统一契约接口。

已整理的决策记录见 [docs/decisions/](docs/decisions/README.md)。
