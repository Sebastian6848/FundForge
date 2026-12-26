# FundForge / GoFundBot Design System — Frost Ledger（冰雾账本）

> 本文档固定了 FundForge 基金分析面板的**玻璃拟态（Glassmorphism）**视觉语言、设计 Token、组件规范与图表配色方案，便于后续新增页面与组件直接复用。

---

## 1. 设计理念与参考来源

本设计系统综合了四组参考视觉的核心特征，构建面向高密度金融数据的现代轻盈玻璃拟态仪表盘：

| 维度 | 核心特征 | 视觉来源 |
| --- | --- | --- |
| **主视觉氛围** | 冰蓝霜雾（Ice-Blue Frost）多层径向渐变画布，使磨砂玻璃层产生真实折射与景深 | 参考图 1（TIDELINE）/ 参考图 4（healthy） |
| **暗色主题** | 烟熏暖炭玻璃（Smoked Dark Glass）+ 奶油白反色激活胶囊与重点卡片 | 参考图 2（Automatic Payment） |
| **表面材质** | 半透明磨砂面板 + `backdrop-filter: blur()` + 顶部 1px 高光内描边 + 柔和大半径投影 | 参考图 1 / 2 / 3 |
| **色彩克制** | 以深海藏青 `#0f2137` 作为主操作按钮/激活态锚点，告别高饱和度蓝色渐变通栏 | 参考图 1 / 4 |
| **指标呈现** | 柔和粉彩渐变（冰蓝 / 薰衣草 / 蔷薇 / 薄荷 / 琥珀）KPI 卡片 + 等宽数字 `tabular-nums` | 参考图 4 / 2 |
| **导航与状态** | 胶囊式（Pill）分段导航栏、圆点状态徽章、细线圆环进度、无框线感轻盈表格 | 参考图 1 / 4 |

### 核心原则
1. **流动的氛围画布，折射真实玻璃质感**：底层采用缓慢漂移的柔和极光渐变光球（Animated Aurora Orbs），禁止将半透明卡片放在静态纯白/纯灰背景上，并尊重 `prefers-reduced-motion`。
2. **左侧导航 + 呼吸感 Bento 网格**：主导航固定于左侧磨砂侧栏（支持折叠为图标栏，参考 `healthy` 界面），主内容区遵循 12 栅格 Bento 布局，保持舒展的信息层级。
3. **柔和低饱和莫兰迪金融语义色**：严格遵循 A 股 / 中国基金市场惯例 —— **红涨绿跌**，但摒弃高饱和霓虹红/绿/蓝，统一采用**柔雾玫瑰红 `#c86b73`**、**柔雾鼠尾草绿 `#4f9a83`** 与 **雾霾蓝紫 `#6b7fd7`**。
4. **数字严格对齐**：所有净值、涨跌幅、金额、收益率均启用 `font-variant-numeric: tabular-nums`。
5. **双主题同构**：所有组件一律引用 CSS 变量 Token，切换 `data-theme="dark"` 即可无缝进入烟熏暗夜玻璃模式，严禁硬编码刺眼白底或深黑文字。

---

## 2. 色彩与材质 Tokens

所有 Token 定义在 `Frontend/src/style.css` 的 `:root`（默认浅色：冰蓝霜雾）与 `[data-theme="dark"]`（暗色：烟熏暗夜玻璃）中。

### 2.1 流动氛围画布（Animated Aurora Canvas）

使用固定定位的 `.aurora-bg` 背景层承载 4 颗超大高模糊度（`blur(80px)`）有机光球，通过 GPU `transform` 以 `22s–34s` 周期缓慢漂移与呼吸，使上方所有磨砂玻璃面板呈现真实的流动光影折射：

- **浅色（Soft Mist Frost · 柔雾冰蓝）**：
  - 底色：`#edf1f7`
  - 流动光球：雾霾冰蓝 `#c2d8f8`、柔薰衣紫 `#d8cff7`、蔷薇裸粉 `#f3d2dc`、鼠尾草薄荷 `#c5e7dc`
- **暗色（Smoked Dark Glass · 烟熏暗夜）**：
  - 底色：`#161514`
  - 流动光球：暖琥珀棕 `#5c4534`、烟熏蓝灰 `#364254`、暗梅灰紫 `#4b3d4e`、柔苔灰绿 `#2f443e`

### 2.2 玻璃表面与边框

| Token | 浅色值（Ice-Blue Frost） | 暗色值（Smoked Dark Glass） | 用途 |
| --- | --- | --- | --- |
| `--glass-bg-shell` | `rgba(255, 255, 255, 0.56)` | `rgba(34, 32, 30, 0.62)` | 顶部导航壳、侧栏容器 |
| `--glass-bg-card` | `rgba(255, 255, 255, 0.68)` | `rgba(42, 40, 38, 0.58)` | 标准业务卡片、图表容器 |
| `--glass-bg-card-strong` | `rgba(255, 255, 255, 0.86)` | `rgba(52, 49, 46, 0.84)` | 弹窗、下拉菜单、悬浮搜索结果 |
| `--glass-bg-subtle` | `rgba(241, 246, 252, 0.56)` | `rgba(255, 250, 242, 0.06)` | 嵌套子卡片、表头、输入框底色 |
| `--glass-bg-hover` | `rgba(255, 255, 255, 0.84)` | `rgba(255, 250, 242, 0.11)` | 列表行/卡片悬停态 |
| `--glass-border` | `rgba(255, 255, 255, 0.82)` | `rgba(255, 248, 236, 0.14)` | 玻璃外描边（亮边） |
| `--glass-border-subtle` | `rgba(120, 148, 184, 0.22)` | `rgba(255, 248, 236, 0.09)` | 内部分割线、表行线 |
| `--glass-border-strong` | `rgba(255, 255, 255, 0.96)` | `rgba(255, 248, 236, 0.24)` | 悬停 / 聚焦强化边 |
| `--glass-blur` | `blur(18px) saturate(145%)` | `blur(20px) saturate(135%)` | 标准卡片模糊 |
| `--glass-blur-sm` | `blur(10px) saturate(130%)` | `blur(12px) saturate(125%)` | 输入框、胶囊标签 |
| `--glass-blur-lg` | `blur(28px) saturate(160%)` | `blur(30px) saturate(150%)` | 顶部栏、弹窗、抽屉 |

### 2.3 文字层级

| Token | 浅色值 | 暗色值 | 用途 |
| --- | --- | --- | --- |
| `--text-primary` | `#0f2137` | `#f5f2ea` | 标题、核心数值、基金名称 |
| `--text-secondary` | `#4a607a` | `#bdb6aa` | 次级标签、正文说明 |
| `--text-tertiary` | `#7b91aa` | `#8a847a` | 辅助日期、代码、占位符 |
| `--text-inverse` | `#ffffff` | `#1b1a18` | 主按钮文字、反色激活胶囊文字 |

### 2.4 品牌色与柔和强调色（Low-Saturation Morandi）

| Token | 浅色值 | 暗色值 | 用途 |
| --- | --- | --- | --- |
| `--accent-navy` | `#243041` | `#f5f2ea` | 主 CTA 按钮、高对比度锚点 |
| `--accent-navy-hover` | `#324258` | `#ffffff` | 主 CTA 悬停态 |
| `--accent-primary` | `#6b7fd7` | `#9aa9ee` | 雾霾蓝紫：图表主线、焦点环、链接 |
| `--accent-primary-soft` | `rgba(107, 127, 215, 0.12)` | `rgba(154, 169, 238, 0.16)` | 选中态底色、标签柔底 |
| `--accent-violet` | `#9389c9` | `#b6b0ec` | 浅薰衣紫：辅助序列 |
| `--accent-cyan` | `#7aa4c9` | `#8bb8de` | 冰灰蓝：辅助图表序列 |

### 2.5 金融语义色（低饱和红涨绿跌）

| Token | 浅色值 | 暗色值 | 用途 |
| --- | --- | --- | --- |
| `--up-color` | `#c86b73` | `#de8a90` | 柔雾玫瑰红：上涨 / 正收益 / 盈利 |
| `--up-bg` | `rgba(200, 107, 115, 0.11)` | `rgba(222, 138, 144, 0.16)` | 涨徽章 / 指数卡柔光底 |
| `--up-border` | `rgba(200, 107, 115, 0.24)` | `rgba(222, 138, 144, 0.28)` | 涨态描边 |
| `--down-color` | `#4f9a83` | `#76bfa7` | 柔雾鼠尾草绿：下跌 / 负收益 / 亏损 |
| `--down-bg` | `rgba(79, 154, 131, 0.11)` | `rgba(118, 191, 167, 0.15)` | 跌徽章 / 指数卡柔光底 |
| `--down-border` | `rgba(79, 154, 131, 0.24)` | `rgba(118, 191, 167, 0.28)` | 跌态描边 |
| `--warning-color` | `#c69253` | `#dfb074` | 暖杏香槟金：贵金属、风险提示 |
| `--warning-bg` | `rgba(198, 146, 83, 0.12)` | `rgba(223, 176, 116, 0.16)` | 警告徽章 / 黄金卡片底 |
| `--flat-color` | `#8a9ab0` | `#8d877d` | 雾灰：平盘 / 空值 |

### 2.6 KPI 粉彩渐变底色（参考图 4）

- `--tint-ice`：冰蓝雾（默认主指标 / 市场概览）
- `--tint-lavender`：薰衣草雾（评分 / 夏普比率）
- `--tint-rose`：蔷薇雾（正收益 / 关注 / 热度）
- `--tint-mint`：薄荷雾（风险控制 / 回撤 / 胜率）
- `--tint-amber`：琥珀雾（贵金属 / 费用 / 提醒）

---

## 3. 排版规范（Typography）

- **字体栈**：`'Inter', 'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif`
- **数字等宽**：全局金额、净值、百分比、代码容器应用 `font-variant-numeric: tabular-nums;`
- **字阶规范**：

| 层级 | 字号 | 字重 | 行高 | 用途 |
| --- | --- | --- | --- | --- |
| Display / Hero KPI | `28px–34px` | `700` | `1.15` | 看板核心总资产/涨跌大数字 |
| Page Title | `20px–22px` | `700` | `1.3` | 模块主标题 |
| Card Title | `15px–16px` | `650` | `1.35` | 玻璃卡片标题 |
| Body / Table Cell | `13px–14px` | `400–500` | `1.5` | 列表正文、表格数据 |
| Label / Meta | `11.5px–12px` | `500` | `1.4` | 指标标签、日期、基金代码 |
| Micro Badge | `11px` | `600` | `1.2` | 胶囊状态标签、计数徽章 |

---

## 4. 圆角、间距与阴影

### 4.1 圆角阶梯（统一柔和几何）

| Token | 数值 | 用途 |
| --- | --- | --- |
| `--radius-xs` | `8px` | 迷你图标按钮、行内角标 |
| `--radius-sm` | `10px` | 小型输入框、表格内标签 |
| `--radius-md` | `14px` | 嵌套子卡片、指数格、下拉面板 |
| `--radius-lg` | `20px` | 标准玻璃卡片、侧栏容器 |
| `--radius-xl` | `24px` | 顶部浮动导航栏、大型模态框 |
| `--radius-pill` | `9999px` | 导航切换胶囊、筛选 Chips、主 CTA、状态徽章 |

### 4.2 间距网格
采用 `4px` 基础栅格，卡片内边距统一 `16px–20px`，卡片间距统一 `16px`（大屏仪表盘）或 `12px`（紧凑侧栏）。

### 4.3 阴影与高光边
- 玻璃卡片标准组合：
  ```css
  background: var(--glass-bg-card);
  backdrop-filter: var(--glass-blur);
  -webkit-backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-glass);
  border-radius: var(--radius-lg);
  ```
- `--shadow-glass` = 柔和扩散外阴影 + 顶部 1px `rgba(255,255,255,0.9)` 高光内线，模拟真实玻璃倒角反光。

---

## 5. 核心组件规范

### 5.1 左侧导航栏 + 轻盈工作台顶栏
- **左侧磨砂侧栏（`232px` / 折叠 `74px`）**：参考 `healthy` 界面，按「概览 / 分析工具 / 快捷」分组；激活项为浮起的磨砂白胶囊（暗色模式为奶油白反色胶囊），底部固定主题切换与数据状态指示。
- **右侧顶部轻工具栏**：仅保留当前视图标题、极简磨砂搜索框、返回按钮、自选抽屉触发按钮与「基金对比」主按钮，彻底告别厚重顶部通栏。
- **自选抽屉**：任何页面（包括基金详情页）均可一键呼出右侧磨砂自选面板，不挤占核心图表视野。

### 5.1.1 单个基金详情页 Bento 布局（12 栅格）
- **Hero 概览层**：基金身份与操作（左）+ 三枚粉彩玻璃 KPI 胶囊（涨跌 / 净值 / 实时估值）+ 风险指标微胶囊行。
- **Tier 1（8 / 4）**：业绩净值主曲线 `FundChart` + 前十大持仓明细 `FundPortfolio`（等高对齐）。
- **Tier 2（6 / 6）**：同类排名走势 `FundRankingTrend` + 基金经理能力 `FundManagerInfo`。
- **Tier 3（4 / 4 / 4）**：资产配置 `FundAssetAllocation` + 持有人结构 `FundHolderStructure` + 规模变动 `FundScaleChange`。
- **Tier 4（8 / 4）**：申购赎回情况 `FundSubscription` + 能力综合评估 `FundAbilityEval`。
- **Tier 5（12）**：同类绩优基金横向列表 `FundSameType`。

### 5.2 标准玻璃卡片（Glass Card）
- 卡片头部采用 **无色透明 + 底部分割微线** 设计，**禁止使用实色渐变蓝横幅**作为卡片标题栏。
- 标题左侧可放置 28×28 柔和底色图标徽章，右侧放置胶囊 Tab、刷新按钮或更新时间徽章。
- 可点击放大的卡片 hover 时轻微上浮（`translateY(-2px)`）并增强 `--glass-border-strong` 描边亮度。

### 5.3 按钮规范
- **Primary Button**：`background: var(--accent-navy); color: var(--text-inverse); border-radius: var(--radius-pill);`
- **Ghost / Glass Button**：`background: var(--glass-bg-subtle); border: 1px solid var(--glass-border-subtle); color: var(--text-primary);`
- **Accent Button（特殊功能）**：柔和靛蓝/冰蓝玻璃渐变，避免高饱和纯色按钮。
- **Danger Button**：`color: var(--up-color); background: var(--up-bg); border: 1px solid var(--up-border);`

### 5.4 状态徽章与筛选 Chips
- 统一为 `border-radius: var(--radius-pill)`，内边距 `3px 10px`，配合 6px 语义色圆点（参考图 1 `● Ready for arrival`）。
- 筛选标签未选中态为半透明玻璃片，选中态为 `--accent-navy` 实色反色胶囊。

### 5.5 表格与 vxe-table 适配
- 移除生硬的灰色网格线，使用横向 `1px solid var(--glass-border-subtle)` 微线分隔。
- 表头使用 `--glass-bg-subtle`，文字为 `--text-secondary` 小号加粗。
- 悬停行高亮为 `--glass-bg-hover`，选中行高亮为 `--accent-primary-soft`。

### 5.6 模态框与弹窗
- 遮罩层：`rgba(15, 33, 55, 0.34)` + `backdrop-filter: blur(8px)`
- 弹窗本体：`--glass-bg-card-strong` + `--glass-blur-lg` + `--radius-xl` + `--shadow-lg`

---

## 6. 数据可视化（ECharts）规范

为确保图表与玻璃卡片浑然一体：
- **画布背景**：始终设为 `'transparent'`。
- **网格参考线**：细虚线 `rgba(120, 148, 184, 0.18)`（暗色 `rgba(255, 248, 236, 0.10)`）。
- **坐标轴标签**：浅色 `#647b96`，暗色 `#9e978c`，字号 `11px`。
- **主曲线**：雾霾蓝紫 `#6b7fd7`（线宽 `2.2px`），搭配柔和垂直渐变填充 `rgba(107,127,215,0.22) → rgba(107,127,215,0.01)`。
- **低饱和多序列调色板**：
  1. 雾霾蓝紫 `#6b7fd7`
  2. 柔雾鼠尾草 `#4f9a83`
  3. 浅薰衣紫 `#9b95d8`
  4. 暖杏香槟 `#c69253`
  5. 柔雾玫瑰 `#c86b73`
  6. 冰灰青蓝 `#7aa4c9`
- **Tooltip**：使用玻璃质感白底（`rgba(255,255,255,0.92)`）+ 圆角 `12px` + 柔和阴影，避免黑底默认框。
- **柱状图**：统一顶部圆角 `[6, 6, 0, 0]`，横向柱状图右侧圆角 `[0, 6, 6, 0]`。

---

## 7. 复用与后续开发清单

新增组件或页面时，请遵循以下检查清单：
- [ ] 使用 `.glass-card` / `.glass-panel` / `var(--glass-bg-card)`，不直接写 `background: white` 或 `#fff`。
- [ ] 卡片标题使用干净排版与底部分割线，不再使用 `#1677ff → #0958d9` 蓝色横幅。
- [ ] 所有文字色使用 `var(--text-primary)` / `var(--text-secondary)` / `var(--text-tertiary)`。
- [ ] 所有边框使用 `var(--glass-border)` / `var(--glass-border-subtle)`。
- [ ] 所有涨跌颜色使用 `var(--up-color)`（红）与 `var(--down-color)`（绿），并启用 `tabular-nums`。
- [ ] 在浏览器中同时检查 **浅色（Ice-Blue Frost）** 与 **暗色（Smoked Dark Glass）** 两种主题下的可读性与对比度。
- [ ] 避免在导航和标题中堆砌花哨 Emoji，优先使用统一的 1.75px 线性 SVG 图标。

---

## 8. 主题切换实现约定

在根元素 `<html data-theme="light|dark">` 上控制主题，默认 `light`：
```js
const theme = localStorage.getItem('gofundbot-theme') || 'light'
document.documentElement.setAttribute('data-theme', theme)
```
在 `Frontend/index.html` 的 `<head>` 中同步注入上述初始化脚本，避免刷新时发生闪烁（FOUC）。
