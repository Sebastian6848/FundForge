# apps/web/ — Vue 3 前端工作台规范

前端界面与样式改动前必读 [docs/DESIGN.md](../../docs/DESIGN.md)。所有颜色、圆角、阴影与字体令牌真源为 `src/style.css`，禁止硬编码与主题冲突的色值或新增历史别名变量（`--glass-*`、`--accent-navy` 等）。

## 目录与标杆文件
- **入口与状态**：`src/main.js`、`src/App.vue`、`src/app/router.ts`（Hash 路由）、`src/app/workspace.ts`（Pinia：抽屉开关、基金选择、对比状态）、`src/app/WorkspaceLayout.vue`（侧栏、顶部搜索、右滑自选抽屉）。默认路由为市场大盘 `#/`；旧 `#/compare` → `#/fund?tab=compare`，旧 `#/portfolio` → `#/assets?tab=funds`。
- **公共能力**：`src/shared/api/client.js`（Axios）、`src/shared/charts.js`、`src/shared/chartTheme.js`（`useEChart`）、`src/shared/dates.js`（上海时区自然日）、`src/shared/content.js`（外链与提示文本处理）、`src/shared/components/{UiCard.vue,SegmentedControl.vue,InstrumentSearch.vue,instrument-search.css}`、`src/shared/tables/{DetailTable.vue,TableViewport.vue,rows.js,detail.css}`、`src/shared/performance/{MonthlyPanel.vue,months.js}`。
- **业务模块（`src/features/<业务>/`，对比复用 `funds/api.js`，其他模块各有 `api.js`）**：
  - `market/`：`Dashboard.vue`、`MarketOverview.vue`、`components/StockPopup.vue`、`components/overview/`（时钟/分时/宏观/热力图 `SectorMap.vue`+`SectorDetails.vue`/成交与期货 `TrendPanel.vue`/贵金属与金店 `LocalMarkets.vue`/新闻 `GlobalNews.vue`/`feed.js`）。
  - `funds/components/`：入口 `FundDetail.vue`、`FundResearch.vue`、`FundSearch.vue`；子目录按 `profile/`、`performance/`、`holdings/` 组织。
  - `stocks/`：`StockResearch.vue`、`PriceChart.vue`、`Financials.vue`、`ratios.js`、`DataStatus.vue`。
  - `comparison/components/`：`FundComparison.vue`、`PeerDisclosures.vue`、`PeerCosts.vue`、`PeerPositions.vue`、`PeerOverlap.vue`（挂载于 `research/components/ResearchList.vue` 对比页签，请求复用 `funds/api.js`）。
  - `research/`：`ResearchDashboard.vue`、`useResearchBoard.js`、`ResearchList.vue`、`GroupAnalysis.vue`、`RankingOverlap.vue`、`EtfTracking.vue`、`components/pulse/`（`MarketPulse.vue` 等）、`components/series/`（`SeriesPanel.vue`、`TradeEvents.vue`、`eventTables.js`）。
  - `portfolio/`：`AssetLedger.vue`、`LedgerEditor.vue`、`FundRealtime.vue`、`positions.js`、`components/account/{AccountView.vue,migration.js}`、`components/exposure/{ExposureView.vue,ExposureFlow.vue,exposure.js}`、`components/realtime/`（`quotes.js`、`FundTrend.vue`、`useTrades.js`、`settlement.js`、`useLedgerBackup.js`、`useFundSearch.js`、`useFundGroups.js`）。
  - `watchlist/`：`store.js`（Pinia，基金详情增删自选后刷新同一实例）、`components/{FundWatchlist.vue,FundListItems.vue}`。
  - `backtesting/`：`StrategyLab.vue`、`components/FundBacktest.vue`、`strategies.js`（策略卡、初值、请求字段与免手续费配置）。

## 关键交互规则与踩坑沉淀
1. **顶部搜索与路由切换**：市场大盘、资产账本、投研看板开启 `InstrumentSearch` 的 `includeFunds`（并发搜股基，取消旧请求，单侧失败仍可选另一侧）；个股列表/详情只搜股票，基金列表/详情用 `FundSearch.vue`。列表页首次进入不加载详情，返回列表保留筛选。
2. **异步与取消**：切换基金/股票/列表或筛选条件时取消旧请求并隔离错误（参考 `features/stocks/api.js`、`features/market/components/overview/feed.js`）。可见页面每 60s 刷新报价/选中分时与账本估值，后台暂停、返回立即检查。
3. **浏览器缓存键与迁移**：
   - 投研看板用当前标签页 `sessionStorage`：市场情绪 1 分钟、ETF 成交 5 分钟、指数主题/分类表现/榜单交集 30 分钟（交集按类别和周期隔离）；过期先展示再后台更新，隐藏延至可见，满 24 小时弃用；失败保留上次结果与时间。
   - 账本基金分组、排序、行情缓存与旧迁移备份使用 `localStorage` 键 `ledger:<id>:realtime_*`。`account/migration.js` 须等服务端确认后再备份并清理旧键；未绑定账本的旧数据仍须手动选择目标。
4. **明细表、事件表与显示精度**：
   - 基金与个股明细表共用 `DetailTable.vue` + `TableViewport.vue` + `rows.js::fitColumns`，省略分类筛选、来源、搜索、条数和底部说明。基金放大时用 `FundDetail.vue` 的 `modalView` 保留放大前视图。
   - `FundPortfolio.vue` 使用六列持股表（排名/股票/占比/占比变动/持仓市值/行业），与放大视图共用报告期。`FundPositionTrend.vue` 估算少于两条时改绘规模增减额。`FundRankingTrend.vue` 按击败同类比例显示（75% 对应前 25%）。
   - `portfolio/positions.js` **仅在显示时**将份额取两位、成本价与单位净值取四位；`ExposureFlow.vue` 按穿透金额平方根缩放线宽，重合股票仅按不同基金代码计数（直接持股不计入）。
   - `MonthlyPanel.vue` 单位净值不计分红再投，收盘价跟随复权选择，仅算相邻自然月。`FundBasicInfo.vue` 仅跟踪基金也走报价接口，`nav-history` 仅用于历史图与交易日期查询。
   - `GlobalNews.vue` 在全部和中文分类合并国内快讯；`SectorMap.vue` 与 `SectorDetails.vue` 共用同一份热力图快照。

## 验证命令与浏览器核对重点
- 单测（优先跑对应目录）：`node --test apps/web/tests/shared/*.test.js`、`node --test apps/web/tests/portfolio/*.test.js`、`node --test apps/web/tests/backtesting/*.test.js`
- 全量检查：`npm --prefix apps/web test && npm --prefix apps/web run typecheck && npm --prefix apps/web run build`
- 界面验收：启动本地服务后（`./start.sh` 或 `npm --prefix apps/web run dev` + `fundforge-api`），检查 **`390px` 窄屏、`1440px` 桌面、浅色与深色主题**。常用核对样本：`000001`（同码搜索）、`014855`（债券/报告期/估算转公布/行业月度）、`000198`（货币万份收益）、`000311`（分红登记日/复权）、`510300`（ETF 份额变动）、`300750`（分时/K 线/财报/派息/两融）、`600519`（复权与三表比率）、`688981`（解禁计划日期与事件表）、`0700.HK`/`AAPL`/`7203.T`（跨市场）。
