# Known Issues & Tech Debt

记录 FundForge 当前已确认的技术债、历史兼容包袱与数据覆盖缺口。按 SDD 原则，探索或重构时随手补充，不要求为此专门停工。

---

## 历史审查复核

用 `git show 2f89c0b:spec/problem.md` 查阅迁移前的完整审查报告。报告中部分路径和行为已与当前实现不符。处理旧条目时先复现，再按当前测试判断。

| 旧报告关注点 | 当前证据与后续工作 |
| --- | --- |
| 供应商互导、关闭证书校验、持仓占比猜测 | [架构测试](../tests/architecture/test_providers.py) 检查直接导入、TLS 开关和小数占比映射。新增来源还需人工排查传递依赖 |
| 写请求跨域、错误请求体 | [平台回归](../tests/test_platform.py) 覆盖写入来源和对象校验。无 Origin 的请求仍可进入，工作台只应在可信环境运行 |
| 自定义均线与手续费回显 | [回测测试](../tests/test_backtest_engine.py) 覆盖自定义窗口和实际适用费率。免手续费策略见[核算约定](reference/analytics-and-ledger.md#回测核算口径) |
| 估值写入失败影响外层事务 | [估值管线](../src/fundforge/data/pipelines/valuation.py) 已使用嵌套事务。后续补充估值写入失败后其余详情分区仍可提交的故障注入测试 |
| 基金详情重复请求与超时 | 东财脚本已有并发复用测试。[分区超时](../services/data-bridge/src/services/fundService.ts) 会清理定时器，但等待超时后底层请求可能继续。后续验证取消传递与迟到结果写缓存的行为 |

## 1. 文档工具链与工程化

- **数据服务故障切换缺少自动化覆盖**：现有 [供应商测试](../services/data-bridge/tests/providers/) 覆盖脚本复用、重试、字段及日期。补充模拟主源异常与全源失败的服务级测试，断言实际 provider、fallback 和失败分区。
- **缺少自动化 CI 流水线**：仓库目前没有 `.github/workflows/`，PR 校验依赖本地手动执行 `pytest`、`npm test`、`typecheck` 与 `build`。
- **前后端 JS/TS 混用**：`apps/web/src/` 中 `router.ts`、`workspace.ts` 为 TypeScript，其余大量 `api.js`、工具与组件仍为 JS；`services/data-bridge` 测试为 `.mjs`。
- **Python 与 TS 数据服务双实现**：东方财富基金/行情等能力在 `src/fundforge/data/providers/` 与 `services/data-bridge/src/providers/` 各自独立维护，字段或上游变更时需双端核对。

## 2. 数据库、存储与历史兼容包袱

- **迁移链占位与废弃表**：Alembic 版本 `0002_task_queue` 仅保留迁移链位置（后台任务队列已移除）；旧表 `fund_industry_performance`、`fund_etf_tracking` 不再维护但保留历史数据未删除。
- **浏览器本地状态分散**：自选分组与排序保存在 SQLite。账本内的基金分组、排序、行情缓存及旧迁移备份仍存储在 `localStorage`（`ledger:<id>:realtime_*`），跨浏览器、主机名或端口互相隔离，需手动按账本导出备份。
- **HTTP 与 SDK 口径历史差异**：
  - 为兼容 Vue，HTTP 股票报价/K 线/分时的 A 股成交量仍返回「手」、K 线日期返回 `YYYYMMDD`，而 SDK 统一使用「股」和 `YYYY-MM-DD`。
  - 风险摘要接口 `risk_metrics` 仍保留正幅度 `max_drawdown_*`，新接口 `analyze_drawdowns` 使用非正回撤；`analyze_performance` 仍保留兼容字段 `legacy_sharpe_ratio`。
  - 交易流水记录中股票也沿用 `fundCode` 字段名；单基旧接口 `compare-data` 与新 `nav-history` / `comparison` 并存。
- **账本能力局限**：当前资产账本仅支持人民币单币种，尚未支持跨账本汇总、自动除权分红记账及多币种换汇。
- **CSS 历史语义别名**：`apps/web/src/style.css` 仍保留 `--glass-*`、`--accent-navy`、`--accent-violet`、`--bg-primary` 等兼容别名，新组件应统一使用新版 Token。

## 3. 数据覆盖与研究口径缺口

以下限制来自 [research-series.md](reference/research-series.md) 与 [data-contracts.md](reference/data-contracts.md)，短期内属于上游或建模边界：

- **上游同源故障与限流**：天天基金、基金移动接口与 AKShare 东财封装共享东方财富上游，多条路径无法消除单上游故障；免费接口存在延迟、限流与地域差异。
- **历史深度与披露滞后**：东财研究报表最多取最近一页（无法假定包含上市以来全历史）；基金披露持仓仅含重仓且存在滞后，一层股票穿透无法覆盖未披露部分；集思录匿名接口仅覆盖部分 QDII。
- **复权与周月线差异**：yfinance 不提供后复权（前复权标 `yahoo_auto_adjust`），Stock Analysis 仅覆盖最近 5 年日线且不提供后复权，不同供应商调整因子与周月日期可能不同。
- **研究建模尚未补齐**：
  - 缺乏统一分类、财报期和样本范围的同行估值。
  - 无 DCF / 股息贴现模型及显式预测假设框架，未给出模型目标价。
  - 逐日 ETF 份额、逐机构持仓变化、盘口、逐笔成交与分钟级因子尚未接入统一序列（现有分钟行情不能还原逐笔成交）。
- **XIRR 有限扫描限制**：`calculate_xirr` 在对数利率区间 `[-36, 36]` 搜索求根，对非传统多次变号现金流可能漏掉相邻根。检测到无解或多解时返回空值与原因，漏检时可能无法识别多解。
