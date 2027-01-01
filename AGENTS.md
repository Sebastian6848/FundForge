# AGENTS.md

## 1. 项目概述
FundForge 是本地运行的多资产管理与市场研究工作台，支持市场行情、股基研究与对比、本地资产账本与穿透、投研看板和策略回测。核心业务能力必须脱离 Web、Flask 与 LLM 独立运行，由浏览器工作台（Vue 3 + Flask）、Python SDK、本地 MCP server 共同复用，默认使用 SQLite 本地存储。

## 2. 文档导航
采用渐进式披露，按当前任务按需阅读：
- 项目介绍、启动与排查：[README.md](README.md)
- 系统架构、模块边界与不变量（跨模块改动前必读）：[ARCHITECTURE.md](ARCHITECTURE.md)
- 产品定位、原则与 Non-Goals：[docs/MISSION.md](docs/MISSION.md)
- 实施阶段与当前路线：[docs/ROADMAP.md](docs/ROADMAP.md)
- 分支、提交、PR 与 Worktree 规范：[docs/GIT.md](docs/GIT.md)
- UI/UX 设计令牌与表格/组件规范（改前端前必读）：[docs/DESIGN.md](docs/DESIGN.md)
- Spec 写作规范与模板：[docs/SPEC.md](docs/SPEC.md)
- 进行中/待归档功能需求：[docs/specs/](docs/specs/README.md)
- 架构决策记录（ADR）：[docs/decisions/](docs/decisions/README.md)
- 已知问题与技术债：[docs/TECH_DEBT.md](docs/TECH_DEBT.md)
- 领域详尽参考（按需取用）：
  - 数据层契约、选源、单位、存储与迁移：[docs/reference/data-contracts.md](docs/reference/data-contracts.md)
  - 风险收益、对比、账本核算与流水公式：[docs/reference/analytics-and-ledger.md](docs/reference/analytics-and-ledger.md)
  - 基准、宏观与 A 股研究序列口径：[docs/reference/research-series.md](docs/reference/research-series.md)
- 子目录专属规则（编辑对应目录时就近生效）：
  - Python 业务、分析、回测与账本：[src/fundforge/AGENTS.md](src/fundforge/AGENTS.md)
  - 金融数据层与多源适配：[src/fundforge/data/AGENTS.md](src/fundforge/data/AGENTS.md)
  - Vue 3 前端工作台：[apps/web/AGENTS.md](apps/web/AGENTS.md)
  - TypeScript 数据服务：[services/data-bridge/AGENTS.md](services/data-bridge/AGENTS.md)（接口文档见 [services/data-bridge/README.md](services/data-bridge/README.md)）

## 3. 常用命令
开始工作前先运行 `git status -sb`，识别并保留用户已有改动。包管理：Python 用 `uv`（保持 `uv.lock`），前端与数据服务用 `npm`（`ci` 安装，勿混用 `pnpm`/`yarn`）。

**入口与职责**：启动脚本调用 `scripts/dev/api_port.py` 检查 5176，构建 `apps/web/`，启动 `services/data-bridge/` 和 `apps/api/server.py`。Flask 由 `apps/api/main.py::create_app` 组装，业务在 `src/fundforge/`，容器配置在 `deploy/`。接口基线见 [routes.txt](tests/fixtures/routes.txt)，按任务选取[回归与浏览器验收](docs/reference/verification.md)。

**快速定位（单文件 / 单模块验证优先）**
- 架构边界检查：`uv run --frozen pytest tests/architecture`
- 单个 Python 测试：`uv run --frozen pytest tests/<file>.py`（含 MCP 协议：`uv run --frozen --extra mcp pytest tests/test_mcp.py`）
- Python 代码检查（Ruff）：`uv run --frozen ruff check <path/to/file.py>`
- 前端单个测试：`node --test apps/web/tests/<area>/<file>.test.js`
- 前端类型检查：`npm --prefix apps/web run typecheck`
- 数据服务单测：`npm --prefix services/data-bridge test`
- 数据服务类型检查：`npm --prefix services/data-bridge run typecheck`

**本地启动**
- 一键启动（构建 Vue + 启动 Flask 5176 + data-bridge 3100）：Linux/WSL `./start.sh`，Windows `.\start.bat`
- 分别启动：`npm --prefix services/data-bridge run dev`（3100）、`uv run --frozen fundforge-api`（5176）、`npm --prefix apps/web run dev`（监听构建）
- 本地 MCP（stdio）：`uv run --frozen --extra mcp fundforge-mcp`

**全量校验（提交 / PR 前）**
```bash
python3 scripts/update_tree.py --check
uv run --frozen --extra mcp pytest
npm --prefix services/data-bridge test
npm --prefix services/data-bridge run typecheck
npm --prefix services/data-bridge run build
npm --prefix apps/web test
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
```

## 4. 开发工作流
默认采用 Spec-Driven Development（SDD）。收到任务后，在授权范围内主动闭环推进，无需逐步等待例行确认。

### 4.1 任务分级
- **只读分析**：直接调查并回答，不修改文件，不建分支。
- **纯文档维护**：不改变业务行为时直接核对实现、链接、命令和文件树，无需另建功能 Spec。
- **修 Bug / 已有功能微调**：跳过新建 Spec；先写复现失败的测试，在不削弱测试的前提下修复并验证。若改变了既有 Spec 或文档口径，顺手同步。
- **局部重构 / 中小改动**（单模块、单会话可闭环、不涉 Schema 或跨模块公共契约）：在 `docs/specs/` 下参考 [docs/SPEC.md](docs/SPEC.md) 的精简模板新建单文件 `[编号]-[功能名称].md`，按「写清范围与验收 → 开发与自测 → 按授权和 `docs/GIT.md` 交付」完成。
- **新模块 / 跨模块大改**（跨模块联动、涉数据库迁移/公共 API/SDK/MCP 契约变更、金融计算口径调整或多会话推进）：执行 4.2 完整 SDD 流程，在 `docs/specs/` 下建立 `[编号]-[功能名称]/` 目录与三件套。
- **重大架构、数据兼容或破坏性变更**：动手前必须先向人类开发者确认方案。

### 4.2 SDD 标准流程（大改 / 新模块启用）
1. **Understand**：读 [ARCHITECTURE.md](ARCHITECTURE.md)、[docs/MISSION.md](docs/MISSION.md) 与相关子目录 `AGENTS.md`、代码及已有 Spec，恢复上下文。
2. **Clarify**：可从代码库查证的事实自行查证；通用基础设施或复杂选型优先调研复用现有依赖。仅关键产品需求和顶层架构问题询问人类，实现细节自行决策。
3. **Setup**：按 [docs/GIT.md](docs/GIT.md) 从最新 `origin/master` 建立独立任务分支（并行任务用独立 worktree）。
4. **Specify**：依据 [docs/ROADMAP.md](docs/ROADMAP.md) 在 `docs/specs/<编号>-<名称>/` 创建或更新 `requirements.md`、`plan.md`、`validation.md`。
5. **Implement**：按 `plan.md` 逐个完成垂直切片任务组；涉及 UI 先读 [docs/DESIGN.md](docs/DESIGN.md)；优先测试驱动，每组验证通过后更新进度并提交。
6. **Validate**：由独立 Subagent 或新会话以自足的 `validation.md` 和完整差异为起点独立复验，按需读实现和测试，记录实际结果，避免自审偏差。
7. **Deliver**：按授权与 [docs/GIT.md](docs/GIT.md) 推送、提 PR、响应 CI 与审查反馈。
8. **Replan**：同步受影响的文档、[docs/ROADMAP.md](docs/ROADMAP.md)、[docs/TECH_DEBT.md](docs/TECH_DEBT.md)，重要取舍写入 [docs/decisions/](docs/decisions/README.md)。
9. **Report**：汇报实际改动、验证证据、Git 状态、剩余风险，请求人类确认是否合并。

### 4.3 自主执行与退出机制
- 需求明确且风险可控时连续推进；需求变化时同步更新 Spec 与实现。
- 仅在实际命令/浏览器验证通过后标记完成；严禁削弱测试、跳过校验或降低验收标准。
- **停下来求助（Escape Hatch）**：同一错误连续修复 3 次仍未解决、缺少权限、不可恢复的环境故障或需关键产品/架构决策时，保留现场和证据并向人类说明选项。
- 超出授权范围的操作（`git push` 到非目标仓库、删库/迁移生产数据、安装新依赖等）先确认；未满足合并条件不得合并。

## 5. 全局红线与编码约定
- **能力与边界**：业务代码禁止依赖 Flask；业务取数统一走 `src/fundforge/data/gateway.py::DataGateway`；来源外代码禁止导入供应商内部实现（由 `tests/architecture/test_providers.py` 强制校验）；HTTP 契约变更须核对 `tests/fixtures/routes.txt` 与响应样本。
- **金融数据底线**：缺失值保持为空，禁止补零；复权、周期、币种与单位必须显式标注；禁止用未来披露或货币基金收益充当历史净值回测；禁止把估算涨幅配给公布净值。
- **按职责分目录**：发现多个独立职责时按业务拆分，避免平铺文件；优先复用已有实现，不要重复造轮子，不硬编码配置/密钥/路径（统一走 `src/fundforge/core/settings.py` 与 `.env`）。
- **代码风格**：Python 4 空格、`snake_case`；JS/TS 2 空格、`camelCase`；Vue 组件 `PascalCase`；`services/data-bridge` 使用分号且相对导入保留 `.js` 扩展名。格式化与 Lint 以 `pyproject.toml`（Ruff）和 TypeScript 配置为准。
- **敏感信息与提交禁区**：禁止把密钥、`.env`、个人持仓、数据库、缓存、备份、依赖目录或构建产物写入代码、文档或 Git 暂存区；禁止直接提交或推送受保护分支（如 `master`）。
- **文档维护**：大幅变更目录、模块入口、调用链、数据口径或测试方式时，在同一批变更中同步更新对应层级文档。

## 6. 仓库文件树

增删、迁移文件后运行 `python3 scripts/update_tree.py`，人工同步职责和调用入口。脚本只重写以下标记间的索引。生成前检查未跟踪文件，避免收录本地数据。未跟踪的 `文档模板/`、`spec/` 草稿和 `docs/images/` 截图不入树。批准发布的截图加入索引后重新生成。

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
│   │   ├── AGENTS.md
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
│   ├── decisions/
│   │   ├── 0001-provider-boundaries.md
│   │   └── README.md
│   ├── images/
│   │   ├── workspace/
│   │   │   ├── overview.png
│   │   │   └── research.png
│   │   ├── asset-exposure.png
│   │   ├── asset-ledger.png
│   │   ├── asset-search.png
│   │   ├── exposure-table.png
│   │   ├── fund-filings.png
│   │   ├── fund-history.png
│   │   ├── fund-list.png
│   │   ├── fund-research.png
│   │   ├── ledger-card-colors.png
│   │   ├── ledger-entry.png
│   │   ├── ledger-funds.png
│   │   ├── ledger-quotes.png
│   │   ├── ledger-stock.png
│   │   ├── market-pulse.png
│   │   ├── peer-costs.png
│   │   ├── peer-overlap.png
│   │   ├── peer-positions.png
│   │   ├── research-dashboard.png
│   │   ├── research-etf.png
│   │   ├── research-overlap.png
│   │   ├── sector-map.png
│   │   ├── stock-boards.png
│   │   ├── stock-intraday.png
│   │   ├── stock-list.png
│   │   ├── stock-percent.png
│   │   ├── stock-research.png
│   │   ├── watchlist-drawer.png
│   │   ├── 回测结果.png
│   │   ├── 基金对比.png
│   │   ├── 基金详情.png
│   │   ├── 定投回测.png
│   │   ├── 市场大盘.png
│   │   └── 行业明细.png
│   ├── reference/
│   │   ├── analytics-and-ledger.md
│   │   ├── data-contracts.md
│   │   ├── research-series.md
│   │   └── verification.md
│   ├── specs/
│   │   └── README.md
│   ├── DESIGN.md
│   ├── GIT.md
│   ├── MISSION.md
│   ├── ROADMAP.md
│   ├── SPEC.md
│   └── TECH_DEBT.md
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
│       ├── AGENTS.md
│       ├── README.md
│       ├── package-lock.json
│       ├── package.json
│       └── tsconfig.json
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
│       ├── AGENTS.md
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
├── ARCHITECTURE.md
├── README.md
├── alembic.ini
├── pyproject.toml
├── start.bat
├── start.sh
└── uv.lock
```
<!-- file-tree:end -->
