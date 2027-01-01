# FundForge

**FundForge 是一款在本地运行的资产管理与投研工作台。** 把基金、A 股和现金记在同一本账上，查看总市值和盈亏。打开持仓穿透图，还能看出哪些基金持有同一只股票，以及它们和你直接持有的股票合计占多少。

[产品使命](docs/MISSION.md) · [路线图](docs/ROADMAP.md) · [系统架构](ARCHITECTURE.md) · [快速开始](#快速开始) · [研究示例](#研究示例) · [数据与存储](#数据与存储) · [Python 与 MCP](#python-与-mcp) · [容器部署](#容器部署) · [开发与验证](#开发与验证)

![市场大盘中的亚太指数分时走势、宏观指标、行业热力图和中文快讯](docs/images/workspace/overview.png)

从市场大盘进入行业热力图，放大后可以比较细分行业的涨跌。想进一步研究一只基金，可以在投研看板对照不同周期的排名，查阅基金披露的持股，再用历史净值回测定投策略。

| 使用方式 | 适合的任务 | 启动入口 |
| --- | --- | --- |
| 浏览器工作台 | 管理账本、查看行情、分析持仓、回测策略 | [本地启动](#快速开始)或 [Docker Compose](#容器部署) |
| Python SDK | 批量取数、计算风险、编写研究脚本 | [调用示例](#python-与-mcp) |
| MCP 客户端 | 让本地工具查询行情、基金和投研数据 | [客户端配置](docs/reference/data-contracts.md#mcp-和自动化) |

三种入口共用 Python 业务逻辑。查询最新行情、榜单和公告需要联网。使用已有净值计算风险可以离线完成。

## 快速开始

准备 Git、Python 3.11+、Node.js 18+ 和 npm。建议安装 uv，按仓库中的 `uv.lock` 同步 Python 依赖。只使用 SDK 或 MCP 时可跳过前端安装，直接前往 [Python 与 MCP](#python-与-mcp)。

```bash
git clone https://github.com/Sebastian6848/FundForge.git
cd FundForge
```

| 系统 | 在仓库根目录运行 |
| --- | --- |
| Linux / WSL | `./start.sh` |
| Windows PowerShell | `.\start.bat` |

首次启动会安装依赖并保留已有配置。没有 uv 时，脚本会使用 Python 虚拟环境和 pip。默认配置无需创建 `.env`。

打开 **[http://localhost:5176](http://localhost:5176/)**。在市场大盘顶部输入 `000001`，从[同码搜索结果](docs/images/asset-search.png)中分别选择股票和基金，进入对应详情。Linux / WSL 下按 Ctrl+C 可停止整组服务，Windows 下关闭工作台和数据服务窗口。

<details>
<summary>排查启动失败、页面空白或接口无响应</summary>

- **工作台打不开**　检查前端构建和 Flask 启动日志。若首页只显示 `Fund Analysis API is running!`，检查 `FUNDFORGE_HOME` 下的 `apps/web/dist/index.html` 是否存在，默认在仓库根目录执行 `npm --prefix apps/web run build`。脚本要求 5176 可用，已有实例运行时可直接访问。
- **页面能打开但没有数据**　依次访问 [工作台 API](http://localhost:5176/api/data/stats) 和 [数据服务健康检查](http://127.0.0.1:3100/api/health)。两者应返回 JSON。健康检查成功后，单个板块仍可能因上游限流或休市而缺少数据。
- **API 端口冲突**　一键启动固定使用 5176，已占用时退出。网页与 API 共用 Flask 进程，数据服务仅在本机 3100 提供接口。
- **从旧版升级**　先备份数据，阅读[迁移说明](docs/reference/data-contracts.md#从旧目录升级)。当前版本已移除旧基金筛选页和后台任务队列，无需启动 worker。更新依赖后重启服务。

</details>

## 研究示例

### 我的基金和股票持仓有多少重合？

进入「资产管理」的[资产账本](http://localhost:5176/#/assets)，创建账本后分别添加基金、A 股和活期现金。四个页签顶部均显示账本总资产、盈亏和资产分布。含 A 股或基金的账本在页面可见时约每分钟刷新估值。资产明细优先显示市值和日涨跌幅。A 股相对昨收，基金优先显示当日公布的日涨跌幅，尚未公布时显示估算并标“估”。单价下方显示对应日期或时间。行情可能延迟。输入部分名称或代码，从下拉列表选择基金或 A 股，再填写当前持有金额和持有收益，亏损填负数。基金按最新公布净值填写金额，股票按最新股价填写市值。账本用金额除以单价折算数量，用金额减去收益再除以数量计算成本价。货币基金请按余额录入现金。打开资产穿透可逐笔核对同一股票的直接持股和基金披露敞口。穿透图在同一张图中展示所有已识别的股票，按股票分色，线越粗表示金额越大。点击「放大查看」可缩放。勾选「只看重合股票」可筛选至少两只不同基金共同披露的股票，直接持股不计入基金数量。选择基金或股票可高亮相关路径，切换到明细表可逐笔核对权重和报告期。当前只穿透一层，未披露部分无法识别。缺少行情时按成本暂计并提示。

在「市场研究」的[投研看板](http://localhost:5176/#/research)查看近五日情绪。点击行业轮动热力格所在行筛选三类股票池，点击色块进入个股研究。「基金排行」联动分类表现与榜单交集。「指数与 ETF」并列展示主题与年榜明细，下方可按涨跌幅或成交额排序。Agent 投研助手与自动化监控仍在规划中。

看板在当前标签页缓存市场情绪 1 分钟、ETF 成交 5 分钟、其余榜单和主题 30 分钟。过期后先显示已有结果并后台更新，也可点击「刷新」。

![投研看板中的六类基金收益中位数、正收益占比和股票型基金明细](docs/images/workspace/research.png)

图中每一行对应一类基金。先看各周期的收益中位数，再看近一个月有多少份额取得正收益。每类只取近一年收益排名前 100 的份额，结果不能代表该类全部基金。

### 哪些基金在短期和年度榜上都出现了？

1. 打开[投研看板](http://localhost:5176/#/research)，在「基金排行」下的「榜单交集」选择股票型和近 3 月。系统从同一来源读取近 3 月和近 1 年收益榜，各取前 100 名。
2. 在「两期入榜」中查看两期名次、收益和净值日。切换到单期入榜分组，查看哪些份额只出现在其中一张榜上。**单期入榜不能直接推断另一期间亏损**，榜外和缺少有效收益的记录都不计入该期。
3. 点击基金进入详情，查看净值走势、最大回撤和修复过程。切到同类排名，读数 75% 表示击败约四分之三的同类份额。A、C 等份额按代码分别统计。
4. 展开[历史披露图表](docs/images/fund-history.png)，对照规模、申赎、资产配置与持有人结构。拖动底部滑块查看局部，切换「明细」核对具体报告期。

想从单个周期开始，可直接打开[基金研究](http://localhost:5176/#/fund)。默认展示股票型基金近一月收益前 20 名，还可切换混合型、指数型、债券型、QDII 和 FOF。

<details>
<summary>查看分类表现、指数主题和 ETF 成交的统计范围</summary>

| 看板 | 如何读取 |
| --- | --- |
| [分类表现](docs/images/research-dashboard.png) | 每类先取近一年收益前 100 个份额，再计算这些份额在各周期的收益中位数。样本偏向年榜前列，不能代表全类基金。 |
| 指数主题 | 根据指数型基金年榜前 500 条记录的名称归类，反映样本中的主题表现。 |
| ETF 成交 | 按数据源返回的 ETF 样本成交额排序，覆盖范围取决于当次来源。 |

</details>

### 基金披露了哪些股票？

在[基金详情](http://localhost:5176/#/fund/110022)中找到重仓持股，先核对报告期。持仓市值以万元计，占比变动以百分点计。例如从 5% 升到 7%，变动为 +2 个百分点。可从[法定披露](docs/images/fund-filings.png)打开公告原文，核对报告日期和披露范围。

点击持股名称，在弹窗中进入个股研究。在「行情走势」选择分时，查看最近交易日相对昨收的涨跌幅与成交量，悬停可查价格。页面可见时每分钟更新，数据源可能延迟。也可对照日、周、月 K 线，查看利润表、资产负债表、现金流量表和现金分红。跨市场比较时，分别核对成交币种和报表币种。

![基金详情中的业绩走势与披露持仓](docs/images/基金详情.png)

也可以从[市场大盘](http://localhost:5176/#/)出发。行业热力图面积与涨跌幅绝对值成正比，颜色区分涨跌。点击「放大查看」展开全部细分行业，可按大类筛选、切换市场或点选板块查看成分股涨跌。持平行业在放大图下方单列。展开 A 股行业和细分板块可定位成分股。[个股研究](http://localhost:5176/#/stock)提供沪深北大市值和涨幅榜，可按交易所筛选，每页展示 20、50 或 100 只并支持跳页。顶部搜索支持直接查找 `0700.HK`、`AAPL`、`7203.T` 等代码。

[市场全景](docs/images/市场大盘.png) · [行业明细](docs/images/行业明细.png) · [个股财报与行情](docs/images/stock-research.png) · [基金档案与费率](docs/images/fund-research.png)

### 如何比较候选基金和定投策略？

| 目标 | 操作 |
| --- | --- |
| 保存候选 | 在基金详情添加自选。点击任意页面右侧箭头打开[我的自选](docs/images/watchlist-drawer.png)，管理分组和排序，按 Esc 收起。 |
| 比较基金 | 在基金研究打开[基金对比](http://localhost:5176/#/fund?tab=compare)，从股票型、混合型、指数型、债券型、QDII、FOF 排行选择，也可搜索或从自选添加。首只基金确定类型，选齐 2 至 5 只同类基金后，查看[收益与风险](docs/images/基金对比.png)、规模与费率、行业与重仓和持仓重合度。点击基金组合可逐股比较双方权重。 |
| 比较策略 | 打开[定投回测](http://localhost:5176/#/backtest)，选择定额、网格、均线或其他策略，再从自选选择一只基金。固定日期区间和资金条件，用买入持有作参照，查看[回测结果](docs/images/回测结果.png)并导出交易记录 CSV。 |
| 跟踪持仓 | 打开[资产账本](http://localhost:5176/#/assets)，选择或新建账本，在「基金估值与交易」录入持仓和买卖记录，查看当日盈亏。 |

回测按单位净值模拟交易。披露持仓有时间差，不能把今天查到的持仓套用到过去的交易日。货币基金的万份收益和七日年化收益率也不能作为单位净值输入。

## 数据与存储

基金估值与交易按公布净值录入持有金额和收益，两者之差为持仓成本。盘中估算只改变市值。假设没有交易或分红，持仓收益率为 −10.88% 时，当日上涨 0.43% 后的收益率约为 −10.50%。当日涨跌幅以昨日市值为基数，持仓收益率以成本为基数。

进入[流水与收益](http://localhost:5176/#/assets?tab=account)，点「记一笔」录入已成交的基金或 A 股买卖、入金、出金和现金分红。买入金额不含另填的费用，卖出填数量。填写结算账户会同步增减对应现金余额，留空按外部资金进出。请勿重复录入已包含在当前持仓中的买卖。

页面按历史持仓重建市值和单位净值。时间加权收益率（TWR）衡量扣除外部资金进出影响后的表现，资金加权年化收益率（XIRR）反映实际投入时点和金额。原有持仓不一定有完整流水，请先核对推算的期初余额，再选首笔交易前有报价的估值日。刷新收益可更新历史估值。请核对报告截止日，实时估值和历史收盘市值可能不同。详见[计算约定](docs/reference/analytics-and-ledger.md#账户净值与交易流水)。

**升级时请用原浏览器、原地址打开资产账本。** 工作台会逐本导入已有交易和挂单，保留现有份额。迁移成功后旧键转为本地备份，失败时保留原记录并提示。不同浏览器、主机名或端口的本地数据互相隔离。未绑定账本的旧版数据用「导入旧基金持仓」手动选择目标。请先核对流水，再清理浏览器数据。

| 内容 | 默认位置 | 使用时注意 |
| --- | --- | --- |
| 自选、分组、基金快照和披露存档 | `storage/database/funds.db` | 本地开发使用 SQLite。迁移前停止写入并备份。 |
| 多资产账本 | SQLite 的 `asset_ledger` 表 | 「导入旧基金持仓」补入未重复的持仓和已结算交易记录，旧挂单不会自动执行。仅在可信本地环境使用，接入的 MCP 客户端可读取和修改账本。 |
| 流水、挂单、撤单和净值报告 | SQLite 的 `ledger_entry`、`ledger_valuation` | 备份完整数据库以保留跨资产记录。基金备份不能单独还原联动现金或实物调整的历史。 |
| 基金分组、排序、行情缓存和迁移备份 | 浏览器 `localStorage` 中的 `ledger:<id>:realtime_*` | 更换浏览器前按账本导出。文件导入将替换所选账本的基金持仓与交易数据，请先备份。 |
| 分类表现与榜单交集 | 当前标签页的 `sessionStorage` | 30 分钟内复用，之后先展示再更新，满 24 小时弃用。手动刷新会重新联网。 |
| 列表缓存与数据库备份目录 | `storage/cache/`、`storage/backups/` | 均为本地运行文件，请勿提交。 |

基金详情默认使用 `integrated`，汇总东财、同花顺和证监会披露，并用新浪补充估值。排查差异时先看净值日、报告期和来源，再检查响应中的 `_data_source` 与 `_snapshot`。行情采集时间可能晚于实际交易时间，盘中估值与最终公布净值也可能不同。

<details>
<summary>自定义数据源和运行目录</summary>

Python 默认读取仓库根目录的 `.env`，TypeScript 数据服务读取 `services/data-bridge/.env`。修改后重启对应进程。

| 变量 | 用途 |
| --- | --- |
| `FUND_DEFAULT_SOURCE` | 基金详情默认来源。可用 `integrated`、`ths`、`legacy`、`data_service` 或 `auto`。显式请求参数优先。 |
| `DATA_SERVICE_BASE_URL` | 数据服务 API 地址，本地开发可设为 `http://127.0.0.1:3100/api`。 |
| `DATA_SERVICE_TIMEOUT` | Python 调用桥接服务的默认超时秒数，默认 5。基金详情单独使用 20 秒。 |
| `FUNDFORGE_HOME` | 在启动进程前设置，改变 Python 查找 `.env`、`storage/` 和静态文件的根目录。 |
| `FUNDFORGE_DATABASE_URL` | 覆盖默认数据库连接。隔离测试时也要检查此项。 |

更多细节见[数据契约与字段单位](docs/reference/data-contracts.md#统一金融数据层)和[数据服务文档](services/data-bridge/README.md)。

</details>

## Python 与 MCP

在仓库根目录执行 `uv sync --frozen`，再用 `uv run --frozen python` 进入解释器。下例用 30 个模拟净值点验证最大回撤，无需启动 Web 服务或连接行情源。

```python
from datetime import date, timedelta
from fundforge import FundForge

start = date(2025, 1, 1)
values = [1.0] * 10 + [1.2] * 10 + [1.08] * 10
points = [
    {"date": (start + timedelta(days=i)).isoformat(), "net_worth": value}
    for i, value in enumerate(values)
]
metrics = FundForge.risk_metrics(points, as_of=date(2025, 1, 30))
print(metrics["max_drawdown_all"])  # 从 1.20 跌至 1.08，输出 10.0（%）
```

下列分析也可以通过同名 MCP 工具调用。新接口回撤为负百分数，旧摘要保留正幅度。年利率输入小数。更多说明见[风险与收益口径](docs/reference/analytics-and-ledger.md#风险与收益口径)。

```python
stats = FundForge.analyze_performance(points, risk_free_rate=0.02, window=10)
episodes = FundForge.analyze_drawdowns(points)
tail = FundForge.analyze_tail_risk(points, confidence=0.95)
print(stats["sortino_ratio"], episodes["worst_episodes"], tail["methodology"])
```

使用 `analyze_benchmark` 传入自己的基准序列，`analyze_diversification` 传入资产净值和权重查看相关性与风险贡献。`stress_test_portfolio` 支持历史回放和逐资产冲击，`analyze_fund_risk` 读取基金详情快照分析规模与披露情况。

联网后，可用同一个 SDK 复现看板中的榜单交集。以下示例按份额代码和两期名次输出结果。

```python
from fundforge import FundForge

board = FundForge.ranking_overlap(category="gp", period="3m")
for row in board["items"]:
    if row["short_rank"] and row["annual_rank"]:
        print(row["code"], row["short_rank"], row["annual_rank"])
```

需要单独查询净值、持仓或股票时，使用 [DataGateway](src/fundforge/data/gateway.py)。通过 HTTP 调用同一榜单的路径为 `GET /api/research/ranking-overlap?category=gp&period=3m`，其他接口见[路由清单](tests/fixtures/routes.txt)。

MCP 客户端以仓库为工作目录，通过标准输入输出启动本地服务。

```bash
uv run --frozen --extra mcp fundforge-mcp
```

客户端从其他目录启动时，按[配置示例](docs/reference/data-contracts.md#mcp-和自动化)填入仓库绝对路径。基金详情和对比可能写入本地快照或缓存。

## 容器部署

安装 Docker 和 Compose 后，在仓库根目录运行以下命令。

```bash
docker compose -f deploy/compose.yaml up -d --build
docker compose -f deploy/compose.yaml ps
```

打开 **[http://localhost:5176](http://localhost:5176/)**。Flask 同时提供前端和 API，数据服务仅在 Compose 网络内使用。启动容器前请先停止本地工作台，避免重复占用 5176。

容器将命名卷 `storage` 挂载到 `/app/storage`，与开发目录下的 `storage/` 分开。执行 `docker compose -f deploy/compose.yaml down` 可停止服务并保留卷。需要保留数据时请勿添加 `-v`。

## 开发与验证

手动开发时先执行 `uv sync --frozen`、`npm --prefix services/data-bridge ci` 和 `npm --prefix apps/web ci`，执行 `npm --prefix apps/web run build`，再分别启动数据服务和 Flask。前端开发可选用监听构建，重新构建后刷新页面。

| 模块 | 命令 | 默认端口 |
| --- | --- | --- |
| [TypeScript 数据服务](services/data-bridge/src/index.ts) | `npm --prefix services/data-bridge run dev` | 3100 |
| [工作台与 Flask API](apps/api/main.py) | `uv run --frozen fundforge-api` | 5176 |
| [Vue 监听构建](apps/web/src/app/router.ts) | `npm --prefix apps/web run dev` | 无 |

[按改动选择回归检查](docs/reference/verification.md) · [Spec 规范](docs/SPEC.md) · [开发指引](AGENTS.md) · [系统架构](ARCHITECTURE.md) · [Git 规范](docs/GIT.md) · [设计规范](docs/DESIGN.md) · [技术债](docs/TECH_DEBT.md)。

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

---

FundForge 仅供学习与研究。公开数据可能延迟、缺失或修订，历史回测无法保证未来表现。页面、脚本及工具输出均不构成投资建议。
