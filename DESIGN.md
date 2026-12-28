# FundForge Design System — Modern Financial Ledger

本文档定义了 FundForge 基金研究工作台的统一视觉语言、Design Token、组件规范与 ECharts 图表主题。

---

## 1. 设计理念

对标雪球、富途、Linear、Stripe 等现代金融与效率工具，采用**极简中性冷灰画布 + 纯白卡片 + 极细描边 + 克制微影**，取消重弥散蓝阴影与装饰性渐变，把色彩留给真正表达涨跌与焦点的数据。

核心原则：
1. **锐利通透**：画布 `#F4F6F9` 与纯白卡片 `#FFFFFF` 形成干净层次，搭配 `1px solid #E8ECF2` 与 `0 1px 3px rgba(15, 23, 42, 0.04)`。
2. **单一主强调色**：统一使用克制的金融蓝 `#2563EB`，拒绝深藏青与淡蓝/粉彩卡片的生硬反差。
3. **语义色克制**：严格遵循 A 股红涨绿跌（红涨 `#E53935`、绿跌 `#00A870`），其余辅助数据统一使用中性灰阶。
4. **图表与明细不重复堆砌**：同一卡片内通过右上角 `[ 图表 | 明细 ]` 分段控制器切换，默认只展示图表与精准 Hover Tooltip。
5. **数字严格对齐**：全局数字、净值、涨跌幅、金额、表格使用 `font-variant-numeric: tabular-nums` 与 `'Inter', 'DIN Alternate', 'Roboto'` 字体栈。
6. **双主题同构**：所有组件统一引用 `apps/web/src/style.css` 变量，切换 `<html data-theme="dark">` 即进入中性暗灰主题。

---

## 2. Design Tokens

定义位于 `apps/web/src/style.css`（`light` 默认与 `html[data-theme="dark"]`）。

| Token | 浅色值 | 深色值 | 用途 |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | `#f4f6f9` | `#0b0f17` | 页面大背景 |
| `--bg-surface` | `#ffffff` | `#131a26` | 卡片、侧栏、顶栏、弹窗表面 |
| `--bg-subtle` | `#f8fafc` | `#182130` | 表头、子面板（如费率面板）、次级底 |
| `--bg-muted` | `#f1f5f9` | `#1e293b` | 分段控件底槽、轻量灰色标签 |
| `--border-default` | `#e8ecf2` | `#232e40` | 卡片外描边、主分割线 |
| `--border-subtle` | `#eef2f6` | `#1d2738` | 表格行线、内部分割线 |
| `--shadow-card` | `0 1px 3px rgba(15, 23, 42, 0.04)` | `0 1px 3px rgba(0, 0, 0, 0.28)` | 卡片微弱投影 |
| `--text-primary` | `#0f172a` | `#f1f5f9` | 标题、核心数值 |
| `--text-secondary` | `#475569` | `#94a3b8` | 次级标签、正文 |
| `--text-tertiary` | `#94a3b8` | `#64748b` | 辅助日期、说明 |
| `--accent` | `#2563eb` | `#3b82f6` | 主强调色、主按钮、主图表线 |
| `--up` | `#e53935` | `#f87171` | 红涨 / 正收益 / 申购 |
| `--down` | `#00a870` | `#34d399` | 绿跌 / 负收益 / 赎回 |
| `--radius-lg` | `12px` | `12px` | 大卡片 |
| `--radius-md` | `8px` | `8px` | 内部小卡片、按钮、分段控件 |
| `--radius-sm` | `6px` | `6px` | 标签、迷你按钮 |

---

## 3. 共享 UI 组件规范

- **`src/shared/components/UiCard.vue`**：统一卡片标题栏（左侧 `15px` 加粗标题 + 可选灰色 meta，右侧放控件/Toggle/放大按钮，无花哨装饰图标）。
- **`src/shared/components/SegmentedControl.vue`**：紧凑分段控制器（灰槽 `#F1F5F9` + 纯白微影滑块），统一用于主走势 Tab、时间范围选择、`[ 图表 | 明细 ]` 切换。
- **基础原语类**（`src/style.css`）：`.ui-card`、`.ui-btn`、`.ui-btn-primary`、`.ui-tag`、`.ui-data-table`、`.ui-text-up`、`.ui-text-down`。

---

### 研究工具的搜索与列表

- 个股和基金共用 `apps/web/src/shared/components/instrument-search.css`。桌面搜索区居中，最大宽度 440px。输入框与搜索按钮均高 36px。结果按代码、名称、类型或交易所排列。基金数据库刷新按钮保留在输入框内。
- `ResearchList.vue` 将名称和代码分两行显示，行业文字左对齐，数值右对齐。排序列用蓝色表头、向下箭头和加粗数值标识，数值颜色仍表示涨跌方向。
- 宽度不超过 680px 时把排序列移到名称右侧。表格内部横向滚动，名称列固定，页面其余区域保持原宽度。验收时对照[个股列表](docs/images/stock-list.png)和[基金列表](docs/images/fund-list.png)。

## 4. 基金详情页布局规范

- **顶部 Header（`FundBasicInfo.vue`）**：
  - 第一层级：左侧基金名称 + 代码 + 静态轻量标签（类型 / 行业 / 费率 / 起购金额 / 自选按钮）；右侧日涨跌（或盘中估算）/ 单位净值 / 估算净值。
  - 第二层级：4 等分核心收益率条（近1月 / 近3月 / 近6月 / 近1年，放大字号加粗等宽）+ 风险指标条（夏普 / 回撤 / 波动率）。
- **Row 1（7 / 5）**：`FundChart`（左上角维度的分段切换 + 右上角时间范围分段切换，取消拉断的底部时间条）+ `FundPortfolio`（重仓持股、占比变动、持仓市值和行业）。
- **Row 2（12）**：`FundResearch`（档案与费率左 60% 基础信息两列 KV + 右 40% `#F8FAFC` 费率子面板；底部「投资目标/策略/范围」改为二级 Tab，默认展示首项正文）。
- **Row 3（6 / 6）**：`FundRankingTrend`（无彩虹色带，纯蓝线 + 浅灰虚线 击败比例从下向上递增，75%、50%、25% 分别对应前 25%、前 50%、后 25%，带 `[ 图表 | 明细 ]`）+ `FundManagerInfo`（左雷达图 + 右任职业绩/分项评分）。
- **Row 4（4 / 4 / 4）**：`FundAssetAllocation`、`FundHolderStructure`、`FundScaleChange`（全部扁平纯色柱状图，顶部 `3px` 圆角，右上角 `[ 图表 | 明细 ]`）。
- **Row 5（7 / 5）**：`FundSubscription`（带 `[ 图表 | 明细 ]`）+ `FundAbilityEval`（左雷达图 + 右 5 项水平进度条）。
- **Row 6（12）**：`FundSameType`。

---

## 5. ECharts 统一主题（`src/shared/chartTheme.js`）

- 统一通过 `useEChart(elRef, getOption, watchSources)` 管理实例创建、`ResizeObserver` 自适应、暗色主题响应和卸载销毁。
- **柱状图**：禁用糖果色渐变，使用纯色扁平填充 + `[3, 3, 0, 0]` 顶部圆角。
- **多序列色板**：主数据 `#2563EB`，辅助序列 `#93C5FD` / `#64748B` / `#CBD5E1`；上涨/申购 `#E53935`，下跌/赎回 `#00A870`。
- **Tooltip / 网格**：白底（暗色 `#182130`）细边圆角 `8px` Tooltip，虚线网格 `#EEF2F6`（暗色 `#1D2738`），画布背景透明。
