# Roadmap

> 当前焦点：核对 SDD 文档与实现，恢复可重复的交付检查；下一步核心功能演进待按优先级选定并建立 Spec。
> 协作规则：存量模块坚持“动哪块、补哪块”，不为已上线模块批量补写历史 Spec；新大模块/跨模块改造按 [SPEC.md](SPEC.md) 在 `docs/specs/` 下建档，按 `plan.md` 分组验证，能独立交付的任务可拆分分支与 PR，合并后更新本文件状态。

---

## Milestone 1：核心工作台闭环（已完成）

以下模块均已在仓库落地，回归范围见[验证清单](reference/verification.md)（存量模块，后续大改时再建 Spec）：

- [x] **统一金融数据层与双运行时桥接**：`DataGateway`、供应商目录隔离与 AST 架构测试、TypeScript `services/data-bridge`（`ProviderChain` + 缓存 + 降级）。参考 [data-contracts.md](reference/data-contracts.md)。
- [x] **全球市场大盘与研究列表**：交易日历与时钟、全球指数/宏观、三市场热力图与逐级明细、沪深北成交额与商品期货、现货贵金属与金店报价、RSS/中文快讯、个股与基金研究列表。
- [x] **公募基金深度研究与法定披露**：多源集成详情（`integrated`/`ths`/`legacy`/`data_service`/`auto`）、快照隔离、历史规模/配置/持有人、同花顺/东财/证监会披露与本地存档、货币基金独立存储。
- [x] **个股综合研究与研究序列**：多市场搜索与报价、分时/K 线/技术指标、三表与比率、分红、基准与宏观序列、龙虎榜/大宗/增减持/解禁事件表。参考 [research-series.md](reference/research-series.md)。
- [x] **本地多资产账本与一层穿透**：人民币多账本、乐观锁 `revision`、基金统一报价（公布净值优先于估算）、SVG 穿透图与重合股票筛选。
- [x] **交易流水、账户净值与风险分析**：`ledger_entry` 事务记账、挂单/结算/撤单、浏览器旧数据迁移、TWR/XIRR/波动贡献归因、绩效/回撤/尾部风险/基准/分散度/压力测试。参考 [analytics-and-ledger.md](reference/analytics-and-ledger.md)。
- [x] **同类基金对比与策略回测**：2–5 只同类基金共同交易日对比（收益/风险/费率/重仓/重合度）、12 种回测策略与快照锁定回放。
- [x] **在线投研看板、市场情绪与工具入口**：无库在线分类表现/榜单交集/指数主题/ETF 成交、五日涨跌停情绪与盘口异动、Python `FundForge` SDK 与本地 stdio MCP server。

---

## Milestone 2：能力深化与智能工作台（规划中，未建 Spec）

以下阶段来自 [MISSION.md](MISSION.md) 的下一步目标与 [research-series.md](reference/research-series.md) 仍待核实项，各阶段为候选方向，未确定排期。动工时按任务分级确认关键决策并在 `docs/specs/` 建档：

### [ ] Phase A：资产管理增强
- **目标**：补齐跨账本汇总、多币种与汇率核算、分红处理增强；用公布净值对盘中估值开展样本外验证（比较岭回归与接口估值的误差、覆盖率与时效）。
- **验收闭环**：多账本汇总与真实账本逐项核对一致；样本外估值评估脚本输出可复现的误差报告。
- **Spec**：待创建（动工时建 `docs/specs/`）

### [ ] Phase B：投研与估值深度扩展
- **目标**：扩展市场情绪周期样本与历史验证；补齐多资产回测、组合优化与风险归因；探索统一分类/财报期的同行估值、DCF/股息贴现框架（显式输入假设）及逐日 ETF 份额/逐机构持仓变化。
- **依赖**：现有 `DataGateway`、风险分析与研究序列模块。
- **Spec**：待创建（动工时建 `docs/specs/`）

### [ ] Phase C：Agent 投研助手
- **依赖**：现有 Python SDK 与本地 MCP 工具。
- **目标**：支持任务分解、证据检索、多空论证、风险复核与可追溯研报；用固定样本评估工具选择、数值准确性与引证；写入资产或账本前必须经用户确认。
- **Spec**：待创建（动工时建 `docs/specs/`）

### [ ] Phase D：自动化监控
- **依赖**：资产账本与自选估值链路稳定。
- **目标**：围绕账本和自选按交易时段检查价格异动、暴露集中与回撤；支持阈值、去重、冷却、通知与回放，断源时明确提示数据状态。
- **Spec**：待创建（动工时建 `docs/specs/`）

---

## Backlog（暂存想法，暂不排期）
- 补充 `.github/workflows/` 自动化 CI 流水线（Pytest + Ruff + TS/Vue typecheck/test/build）。
- 逐笔成交、盘口与分钟级因子的数据源评估与统一契约。
- 评估前端 `apps/web` 全量迁移 TypeScript 与清理 `style.css` 历史样式别名（见 [TECH_DEBT.md](TECH_DEBT.md)）。
