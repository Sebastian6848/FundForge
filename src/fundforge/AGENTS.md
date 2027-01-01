# src/fundforge/ — Python 业务层规范

本目录承载无头核心业务逻辑。修改数据采集与多源适配时同时阅读 [data/AGENTS.md](data/AGENTS.md)；风险、对比、账本与回测公式见 [analytics-and-ledger.md](../../docs/reference/analytics-and-ledger.md)。

## 职责与标杆文件
- **对外入口**：`sdk.py`（`FundForge`）、`mcp_server.py`（stdio MCP 工具注册，启动期间 stdout 必须重定向到 stderr 以独占 JSON-RPC）。
- **内核与异常**：`core/settings.py`（统一路径、`FUNDFORGE_HOME`、`FUNDFORGE_DATABASE_URL`）、`core/errors.py`（`ServiceError(payload, status)`）、`core/nav.py`（有效交易日与正净值清洗）、`core/fund_codes.py`。
- **跨模块用例**：`application/`（`funds.py`、`comparison.py`、`research.py`），避免在 Flask 路由里拼装跨模块逻辑。
- **分析层**：`analytics/risk/`（`core.py`、`reports.py`、`relative.py`、`disclosures.py`）、`analytics/account/`（`returns.py`、`attribution.py`）、`analytics/comparison.py`、`analytics/technical.py`、`analytics/fund_industry.py`。
- **回测引擎**：`backtesting/service.py`、`engine.py`、`parameters.py`、`indicators.py`、`execution.py`、`accounting.py`、`metrics.py`，策略按 `strategies/{allocation,investment,timing,trading}/` 分类，共用周期规则在 `strategies/base.py`。
- **本地账本与自选**：`portfolio/watchlist.py`、`ledgers.py`、`exposure.py`，交易流水与净值重建在 `portfolio/account/{entries,journal,performance}.py`。
- **数据库与迁移**：`infrastructure/database/session.py`（`init_db()` 须保持 `BEGIN IMMEDIATE` 串行建表与升级）、`models/{funds,portfolio,market,analytics,base}.py`、`migrations/versions/`。

## 关键约束与踩坑沉淀
1. **脱离 Flask**：本包任何模块严禁导入 Flask 或依赖请求上下文；新能力先验证无 Web 可调用，再接入 HTTP/SDK/MCP。
2. **交易与账本原子性**：账本与流水写入必须在单个事务内校验 `revision`（冲突返回 `409`）；`merge`/`restore` 不得修改非基金资产；禁止重放已计入持仓的交易；开始记账或保存估值后直接改份额须生成当日 `transfer` 流水。
3. **风险与回测一致性**：
   - 金融计算测试使用**固定日期和固定净值样例**（如 `tests/fixtures/strategies.json`）；变更结果前必须先解释指标变化，再更新预期。
   - 新增回测策略时同步核对：`backtesting/engine.py` 分派、前端 `apps/web/src/features/backtesting/strategies.js` 策略卡与参数映射、回归样本。
   - 定盈与年度翻倍定投免手续费，普通翻倍定投沿用输入费率；回测指定 `snapshot_id` 时只读快照，严禁联网补齐。
   - 风险持久化仅写原有摘要列，读取缓存时按净值重算（`risk_metrics` 正回撤与新接口非正回撤并存）。
4. **同类基金对比**：`application/comparison.py` 严格按代码核验分类（指数型和 QDII 还需类型标签一致），拒绝货币基金、未知分类与混合类型；重合度仅匹配报告期相同的前十大股票，不对前十权重归一化。
5. **在线投研看板**：`application/research.py`、`market/{dashboard,etf,industry}.py` 不读写旧看板数据库表（`fund_industry_performance`、`fund_etf_tracking`）；跨期交集从同源绕过缓存取齐两期，取不全返回 `503`。
6. **数据库迁移红线**：`0002_task_queue` 仅保留迁移链位置，严禁修改旧迁移脚本；新增迁移必须在已有数据库副本上实测升级。`infrastructure/cache/files.py` 写本地 JSON 缓存须保持原子替换。
7. **基金行业归类**：`analytics/fund_industry.py` 仅做规则计算；持久化与缺省填补归 `data/pipelines/industry.py`。

## 验证命令
- 账本、估值、对比与 MCP：`uv run --frozen --extra mcp pytest tests/test_workspaces.py tests/test_mcp.py`
- 流水、TWR/XIRR 与归因：`uv run --frozen --extra mcp pytest tests/test_account.py tests/test_mcp.py`
- 风险口径与复投：`uv run --frozen --extra mcp pytest tests/test_risk.py tests/test_platform.py tests/test_workspaces.py tests/test_backtest_engine.py tests/test_mcp.py`
- 回测引擎：`uv run --frozen pytest tests/test_backtest_engine.py`
- 行业归类与存储：`uv run --frozen pytest tests/test_fund_industry_classification.py tests/test_storage.py`
