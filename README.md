# FundForge

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT) [![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)]() [![Vue.js](https://img.shields.io/badge/Vue.js-3-green.svg)]()

FundForge 是基于 Flask 和 Vue 3 的基金研究工具，提供行情查询、基金筛选、组合跟踪、风险评估和策略回测。

## 🚀 功能特性

### 📊 全面数据可视化
*   **基金详情页**：
    *   **基本信息**：实时净值、估算涨幅、费率结构等。
    *   **业绩走势**：多周期业绩趋势图，支持同类对比。
    *   **资产配置**：股票/债券/现金占比分析。
    *   **持仓透视**：前十大重仓股及其占比变化。
    *   **能力雷达**：直观展示基金的盈利能力、抗风险能力等 5 维指标。
*   **市场概览**：
    *   **全球行情**：上证、深证、纳指、恒生等主要指数实时行情。
    *   **贵金属追踪**：黄金、白银等大宗商品的历史走势与实时数据。

### 🛠 便捷工具
*   **基金搜索**：支持代码/名称快速搜索（本地缓存优化）。
*   **自选管理**：一键添加/移除自选基金，随时跟踪关注标的。
*   **一键部署**：提供 Linux 和 Windows 开发环境启动脚本。

### 📊 使用方法

#### （1）市场大盘页面

- 市场指数实时走势：展示了上证指数、深证成指、沪深300指数的当日走势。
- 全球行情板块：展示A股、港股、美股重要指数的走势。
- 近7日A股成交量：展示近7个交易日A股的成交量情况。
- 实时贵金属价格：展示黄金9999、现货黄金、现货白银的实时价格及走势。
-  7×24 快讯（右侧边栏）：展示实时重要新闻及其影响行业。
- 行业板块排行（右侧边栏）：展示当日强势板块和弱势板块、主力资金流动情况。

![市场大盘](docs/images/市场大盘.png)

#### （2）基金详情页面

- 搜索基金代码或名称，可以显示基金的详细信息，辅助挑选基金。
- 左侧自选栏：可以将持有的基金添加自选，实时查询估值情况。
- 业绩走势：包含本基金的历史走势、与同类基金和沪深300指数的收益对比、最大回撤及修复情况。
- 同类排名走势：包含选定基金在同类基金中的收益排名情况。
- 资产配置、持有人结构、基金规模变动、申购赎回情况：反应基金持仓的变化与热门度。
- 基金经理能力评估：调用东方财富API，绘制经理能力雷达图。
- 同类基金涨幅榜：辅助挑选同类型优质基金。

![基金详情.png](docs/images/基金详情.png)

#### （3）基金筛选

> [!NOTE]
>
> 本功能使用需要下载全部基金数据到本地，数据库大小约8G。受限于API接口，下载速度极慢（大概需要6小时），若不使用本功能不建议下载。

- 提供了4433法则、夏普比率、低波动策略等快速筛选策略，点击即可使用。
- 提供了自定义筛选条件的选择，可以根据基金类型、收益率、回撤等选项筛选基金。

![基金筛选.png](docs/images/基金筛选.png)

#### （4）基金对比

> [!NOTE]
>
> 最多支持5只基金同时对比，对比前需要先添加基金到自选页。

- 多维度对比基金的收益率、规模、回撤、经理能力等指标，辅助挑选基金。
- 对比最好在同类型基金中展开，跨板块对比意义不大。

![基金对比.png](docs/images/基金对比.png)

#### （5）定投回测

- 目前只支持单基回测，后续会加入组合回测。

![定投回测.png](docs/images/定投回测.png)

- 回测结果：

![回测结果.png](docs/images/回测结果.png)

#### （6）实时估值

- 可以对持有的基金进行实时估值并计算当日盈亏

## 快速开始

准备 Python 3.11 或更高版本、Node.js 18 或更高版本和 npm。推荐安装 uv，便于同步锁定的 Python 依赖。

Linux 或 WSL 在仓库根目录运行 `./一键启动.sh`，Windows 运行 `一键启动.bat`。脚本会安装依赖并在配置缺失时复制示例文件。打开 [本地工作台](http://localhost:5173/)。Linux 终端按 Ctrl+C 可停止三个服务。

手动开发时，在根目录完成初始化。已有配置文件请保留。

```bash
cp -n .env.example .env
cp -n services/data-bridge/.env.example services/data-bridge/.env
uv sync --frozen
npm --prefix services/data-bridge ci
npm --prefix apps/web ci
```

在三个终端分别执行下表命令。

| 入口 | 在仓库根目录执行 | 默认端口 |
| --- | --- | --- |
| TypeScript 数据服务 | `npm --prefix services/data-bridge run dev` | 3100 |
| Flask API 和内置任务消费者 | `uv run --frozen fundforge-api` | 5000 |
| Vue 工作台 | `npm --prefix apps/web run dev` | 5173 |

根目录 `.env` 管理 Python 端配置。数据服务读取自己的 `services/data-bridge/.env`。请勿提交密钥和数据库。

## 项目结构

```text
apps/
  api/                 Flask 应用工厂、请求会话和分域路由
  web/src/             Vue 工作台、路由、功能页面和请求客户端
  worker/              任务消费、故障恢复和每周同类排名调度
src/fundforge/
  sdk.py               Python 调用入口
  application/         跨模块用例
  funds/ portfolio/    基金详情、估值、对比和自选
  market/ screening/   行情、投研统计和基金筛选
  analytics/           风险指标和同类排名
  backtesting/         策略、执行、核算和绩效
  data/                数据源、采集流程和快照
  jobs/                持久化任务和执行逻辑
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

```bash
docker compose --env-file .env -f deploy/compose.yaml build api data-bridge
docker compose --env-file .env -f deploy/compose.yaml up -d --no-build
```

容器模式由 Flask 提供打包后的前端，访问 [本地部署](http://localhost:5000/)。独立 Worker 与 API 共享挂载到 `/app/storage` 的命名卷 `storage`。该卷与本地 `storage/` 分开保存。已有部署请先按[迁移说明](docs/architecture/fundforge.md)转移数据库。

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
