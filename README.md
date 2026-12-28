# FundForge

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT) [![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)]() [![Vue.js](https://img.shields.io/badge/Vue.js-3-green.svg)]()

FundForge 是本地运行的基金与股票研究工作台。你可以从全球行情和行业表现出发，查看个股财报、基金净值与披露持仓，再做基金对比、持仓跟踪和历史回测。Vue 工作台、Python SDK 和本地 MCP 工具共用 Python 业务逻辑。

[快速开始](#快速开始) · [研究工具](#研究工具) · [市场大盘](#市场大盘) · [Python 和 MCP](#python-和-mcp) · [部署与验证](#部署与验证)

## 快速开始

准备 Python 3.11 或更高版本、Node.js 18 或更高版本和 npm。推荐安装 uv，便于同步锁定的 Python 依赖。

Linux 或 WSL 在仓库根目录运行 `./一键启动.sh`，Windows 运行 `一键启动.bat`。脚本会安装依赖，保留已有配置。缺少配置时，有示例文件就复制，否则使用默认值。未指定 `FLASK_PORT` 时，脚本会在 5000 至 5010 中选择可用端口，并同步设置前端代理。打开 [本地工作台](http://localhost:5173/)。Linux 终端按 Ctrl+C 可停止三个服务。

手动开发时，在根目录完成初始化。已有配置文件请保留。

```bash
for dir in . services/data-bridge; do
  if [ -f "$dir/.env.example" ]; then cp -n "$dir/.env.example" "$dir/.env"; fi
done
uv sync --frozen
npm --prefix services/data-bridge ci
npm --prefix apps/web ci
```

在三个终端分别执行下表命令。

| 入口 | 在仓库根目录执行 | 默认端口 |
| --- | --- | --- |
| TypeScript 数据服务 | `npm --prefix services/data-bridge run dev` | 3100 |
| Flask API | `uv run --frozen fundforge-api` | 5000 |
| Vue 工作台 | `npm --prefix apps/web run dev` | 5173 |

Python 默认配置可直接使用。如需自定义，在根目录创建 `.env`。数据服务读取自己的 `services/data-bridge/.env`。请勿提交密钥和数据库。

从旧版本升级后，请同步依赖并重启 API 和前端。若涨幅榜缺少最新价和市值，请检查前端代理是否仍指向旧版 API。

## 研究工具

从侧栏选择「个股研究」或「基金研究」先看列表。点击整行，或在顶部输入名称、代码或拼音并选择搜索结果，即可打开详情。再次点击侧栏入口可返回列表。已有的个股和基金详情链接仍可直接打开。

蓝色表头和向下箭头标记当前排序列。窄屏下排序列移到名称旁，左右滑动可看其余指标，名称和代码保持可见。缺失值显示为「—」。

### 个股研究

[打开个股研究](http://localhost:5173/#/stock) 后可在两种 A 股榜单之间切换。

| 榜单 | 样本与排序 |
| --- | --- |
| 大市值（默认） | 从各行业市值前五名中按市值降序取前 20 只 |
| 涨幅榜 | 从行情样本中选出最近交易日上涨的股票，按涨幅降序取前 20 只 |

列表同时展示行业、细分板块、行业涨跌、市值（亿元）、最新价（元）和个股涨跌幅。行业涨跌按样本市值加权。榜单与大盘热力图共用快照，缓存 5 分钟。采集时间与交易时间可能不同。

![个股列表与行业表现](docs/images/stock-list.png)

也可以从基金重仓股弹窗进入个股详情。海外股票建议输入英文名或带交易所后缀的代码，例如 `7203.T`。链接可直接打开对应股票，例如 [腾讯控股](http://localhost:5173/#/stock/0700.HK)。

- 报价每分钟更新，部分市场提供延迟报价或日线收盘价。请查看来源和行情时间。
- 日、周、月 K 线支持蜡烛图、折线和明细。区间涨跌按所选区间首末收盘价计算。「全部」显示本次来源返回的全部历史记录。
- 在利润表、资产负债表、现金流量表之间切换。图表展示主要指标，明细显示来源提供的全部标准化字段。留意报表币种和交易币种的区别。
- 在现金分红区切换来源核对记录，例如 A 股可选巨潮查看派息日。

![个股研究](docs/images/stock-research.png)

### 基金研究

[打开基金研究](http://localhost:5173/#/fund) 默认按股票型基金近一月收益率降序展示前 20 名。可切换股票型、混合型、指数型、债券型、QDII 和 FOF，也可以选择其他收益周期重新排名。

每行列出净值日、单位净值、日涨幅，以及近一月、近三月、近半年、近一年、近三年的收益率。不同份额分别列示。比较前先核对净值日，尤其是 QDII 基金。

![基金多周期收益排行](docs/images/fund-list.png)

## 市场大盘

- 顶部显示上海、香港、东京、伦敦、纽约当地时间和交易状态。切换涨跌配色后，浏览器会记住偏好。
- 全球行情按区域筛选。点击指数查看当日分时、报价日期和来源。休市时保留最近交易日，免费行情可能延迟。
- 宏观与情绪默认显示 CNN 恐惧与贪婪、VIX、美债收益率、美元指数、离岸人民币、现货黄金、WTI 原油和比特币。点击「更多资产」查看其余报价及时间。
- 行业热力图可切换 A 股、标普 500 和美股上市中概股。面积表示样本市值，颜色表示涨跌幅。点击行业查看涨跌幅绝对值最大的五只股票，点击名称进入个股研究。A 股明细支持依次展开行业、细分板块和成分股，可按名称或代码搜索，按涨跌幅排序。
- 市场成交支持查看沪深北近 7、20、60 个交易日成交额。海外指数成交量和金属、能源、农产品共 12 个期货品种还可查看近一年走势。走势图颜色按区间首尾值判定，「较前日」单独显示日变化。现货贵金属栏并排展示黄金9999、现货黄金、现货白银及中国黄金、周大福的价格与涨跌幅。金店显示最近一次报价，悬停可查看报价时间。现货和期货的报价时间与交易日可能不同。
- 右栏「全球新闻」按市场、财经、央行和中文筛选，可搜索标题、筛选来源并打开原文。国内快讯合并到「全部」和「中文」，点击标题可展开正文。

![市场大盘](docs/images/市场大盘.png)

![行业和成分股明细](docs/images/行业明细.png)

## 基金分析与持仓

### 基金详情

- 搜索基金代码或名称，可以显示基金的详细信息，辅助挑选基金。
- 点击任意页面最右侧的常驻箭头，「我的自选」从右侧滑入，主页面变暗。可查看估值、管理分组和选择基金。点击遮罩、关闭按钮或按 Esc 收起。
- 业绩走势：包含本基金的历史走势、与同类基金和沪深300指数的收益对比、最大回撤及修复情况。
- 同类排名走势显示击败同类的比例，越高排名越靠前。图中 75% 为前 25% 的分界线，25% 为后 25% 的分界线。
- 资产配置、持有人结构、基金规模变动、申购赎回情况默认展示可获取的全部历史。超过 8 期时可拖动图表底部滑块查看局部，切换「明细」按日期倒序查看数值。各表起始时间与披露频率可能不同。
- 基金经理能力评估：调用东方财富API，绘制经理能力雷达图。
- 同类型基金涨幅榜按基金大类展示前 20 名，A/C 等份额分列。切换排序周期可查看近一月到近三年、今年来的排行，并对照净值日、单位净值、日涨幅和近一周等收益。点击一行打开对应基金。

- 重仓持股明细按披露报告期展示股票、行业、持仓占比、占比变动和持仓市值。占比变动以百分点计，红色表示增加，绿色表示减少。持仓市值以万元计，缺失值显示为「—」。
- 「档案与费率」可查看投资理念、策略与范围。「分红与公告」列出派息、拆分与公告。「法定披露」支持按文件类型筛选公告，点击标题打开 PDF 原文。跨基金排行见[基金研究](#基金研究)。
- 默认使用 `integrated`。如已有环境配置显式指定 `FUND_DEFAULT_SOURCE=legacy`，改为 `integrated` 并重启 API 才会启用新面板。

![自选抽屉](docs/images/watchlist-drawer.png)

![基金详情与重仓持股](docs/images/基金详情.png)

![档案与投资策略](docs/images/fund-research.png)

![法定披露公告](docs/images/fund-filings.png)

![历史披露图表与同类型基金涨幅榜](docs/images/fund-history.png)

### 投研看板

[打开投研看板](http://localhost:5173/#/research) 查看分类表现、榜单交集、指数主题和 ETF 成交。分类表现按各类型近一年收益排名前 100 的份额统计，点击分组查看明细。榜单交集可比较短期与年度榜单，查看两期都入榜或仅在其中一期入榜的基金。

![投研看板](docs/images/research-dashboard.png)

### 基金对比

> [!NOTE]
>
> 最多支持 5 只基金同时对比。点击「基金对比」后，在自选抽屉中选择至少 2 只基金，收起抽屉即可查看结果。

- 多维度对比基金的收益率、规模、回撤、经理能力等指标，辅助挑选基金。
- 对比最好在同类型基金中展开，跨板块对比意义不大。

![基金对比.png](docs/images/基金对比.png)

### 定投回测

- 目前支持单基回测。点击右侧箭头，从自选抽屉选取基金后，在当前页面继续设置回测参数。

![定投回测.png](docs/images/定投回测.png)

- 回测结果：

![回测结果.png](docs/images/回测结果.png)

### 实时估值

- 可以对持有的基金进行实时估值并计算当日盈亏

## Python 和 MCP

脚本、定时任务和 Agent 可以直接调用 Python 数据层。查询报价、K 线、公司资料、财报、估值、分红和基金净值无需启动 Flask。

```python
from fundforge import DataGateway

data = DataGateway()
matches = data.search_stocks("Toyota")
quote = data.quote("600519.SH")
bars = data.kline("0700.HK", start_date="20240101", end_date="20240201")
profile = data.company_profile("600519.SH")
financials = data.financial_statements("AAPL", period="quarterly", limit=4)
valuation = data.valuation("0700.HK")
dividends = data.dividends("7203.T", start_date="2024-01-01")
stock = data.stock_detail("SAP.DE")
print(stock["missing"], stock["sections"]["quote"]["source"])
nav = data.nav_history("110022", "20240101", "20240201")
detail = data.fund_detail("110022")
filings = data.filings("110022")
holdings = data.holdings("110022", report_date="2025-12-31")
ranking = data.rankings("gp", period="1y", page_size=20)
qdii = data.qdii("A")
coverage = data.institutional_holdings("20240930", scope="industry")
```

MCP 客户端可在仓库目录运行 `uv run --frozen --extra mcp fundforge-mcp`。详见[数据源、字段单位与 MCP 配置](docs/architecture/fundforge.md#统一金融数据层)。

## 项目结构

```text
apps/
  api/                 Flask 应用工厂、请求会话和分域路由
  web/src/             Vue 工作台、路由、功能页面和请求客户端
src/fundforge/
  sdk.py               Python 调用入口
  application/         跨模块用例
  funds/ portfolio/    基金行业、存储和自选
  market/              投研统计和 ETF 成交
  analytics/           风险指标和行业暴露
  backtesting/         策略、执行、核算和绩效
  data/                DataGateway、数据源、采集流程和快照
  core/                配置、错误、净值等公共类型和函数
  infrastructure/      数据库、缓存和 HTTP 客户端
services/data-bridge/  Express 与外部数据供应商
storage/               本地运行文件，启动时自动创建，Git 忽略
  database/            SQLite 主库 funds.db
  cache/               基金、股票和板块排行缓存
  backups/             数据库备份
tests/                 行为测试、接口清单和回归样本
deploy/                容器构建与编排
docs/                  架构、开发笔记和示例
```

## 部署与验证

在根目录运行以下命令。使用默认配置时无需创建 `.env`。如需更改容器对外端口，可在根目录 `.env` 中设置 `FUNDFORGE_PORT`。

```bash
docker compose -f deploy/compose.yaml build api data-bridge
docker compose -f deploy/compose.yaml up -d --no-build
```

容器模式由 Flask 提供打包后的前端，访问 [本地部署](http://localhost:5000/)。API 使用挂载到 `/app/storage` 的命名卷 `storage`。该卷与本地 `storage/` 分开保存。已有部署请先按[迁移说明](docs/architecture/fundforge.md)转移数据库。

```bash
uv run --frozen pytest
npm --prefix services/data-bridge run typecheck
npm --prefix services/data-bridge run build
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
```

升级已有安装前，请阅读[架构与迁移说明](docs/architecture/fundforge.md)，尤其是存储位置和已移除的代理接口。数据服务接口见[数据服务文档](services/data-bridge/README.md)。

## 📝 免责声明

本项目所有数据均来自公开接口，仅供个人学习及参考使用。数据可能存在延迟，不作为任何投资建议。
