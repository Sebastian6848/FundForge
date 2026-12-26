# FundForge 架构与迁移

## 从哪个目录开始

一次请求从 `apps/api/main.py` 注册的蓝图进入。路由读取参数、取得请求会话并返回 HTTP 响应。跨业务流程由 `src/fundforge/application/` 组织，单一业务可以直接调用相应模块。数据库会话在请求结束时关闭。Python SDK 每次调用独立创建会话，业务包不依赖 Flask。

| 要改的功能 | 主要位置 | 对应测试 |
| --- | --- | --- |
| 基金详情和快照 | `funds/detail.py`、`data/gateway.py`、`data/snapshots.py`、`application/funds.py` | `tests/test_platform.py` |
| 行业标签、持仓归属 | `funds/industry.py`、`data/pipelines/` | `tests/test_fund_industry_classification.py` |
| 风险指标、筛选 | `analytics/`、`screening/` | `tests/test_platform.py` |
| 回测和策略 | `backtesting/engine.py`、`backtesting/strategies/` | `tests/test_backtest_engine.py` |
| 自选、分组和估值 | `portfolio/`、`funds/valuation.py` | `tests/test_platform.py` |
| 市场行情、快讯与投研 | `market/`、`application/market.py`、`application/research.py` | `tests/test_platform.py` |
| 批量任务 | `jobs/`、仓库根目录的 `apps/worker/` | `tests/test_platform.py` |

表中业务路径相对于 `src/fundforge/`。Web 端从 `apps/web/src/app/router.ts` 查页面，从 `features/<业务>/api.js` 查请求。工作台导航和对比状态由 Pinia 管理。页面使用哈希路由，Flask 仅需提供首页和静态资源。开发时 Vite 将 `/api` 转发至 5000 端口。跨域部署可在构建前配置 `VITE_API_BASE_URL`。

## 数据流

基金详情经 `load_detail` 和 `fetch_detail` 选择来源。根目录的 `FUND_DEFAULT_SOURCE` 指定默认策略，单次请求可传 `source`。

| 值 | 行为 |
| --- | --- |
| `legacy` | 默认，Python 直接请求天天基金及东方财富，取不到详情时查询本地记录 |
| `data_service` | 调用 TypeScript 服务并映射到统一详情结构，失败返回明确错误 |
| `auto` | 先检查数据服务返回的基本信息、估值、净值、持仓、风险、收益和配置，未通过时切换到 Python 来源 |

返回值的 `_data_source` 说明实际来源和降级情况。`_snapshot` 提供 ID、采集时间、净值日期及来源。详情以压缩 JSON 写入 SQLite，保留 24 小时，写入新记录时清理过期记录。SDK 和回测可传入 `snapshot_id` 复用该数据，过期或基金代码不匹配时返回 409。

净值清洗在 `core/nav.py` 完成。风险与回测使用相同的有效交易日和正净值，同日多条记录取最后一条有效值。调用历史风险计算时可显式传入 `as_of`。策略回归样本覆盖 420 天、12 种策略。

```python
from fundforge import FundForge

ff = FundForge()
detail = ff.get_detail("000001", source="auto")
pinned = ff.snapshot("000001", detail["_snapshot"]["id"])
metrics = ff.risk_metrics(pinned["net_worth_trend"])
```

## 后台任务

本地 `fundforge-api` 默认内置消费者。需要独立运行时，设置 `FUNDFORGE_WORKER=external`，另开终端执行 `uv run --frozen fundforge-worker`。使用 WSGI 应用工厂 `apps.api.main:create_app()` 时也要单独启动消费者。API 与 Worker 必须连接同一个 SQLite 文件。当前部署使用一个 Worker，同时承担每小时检查、每周刷新同类排名的工作。

筛选更新与补风险共享一个活动任务名额，重复提交返回 409。行业重建独立去重。看板读取不会触发重建，刷新操作通过 POST 提交。任务状态保存在 `data_fetch_task` 中。超过一小时没有更新进度的运行中任务允许重新领取，最多执行三次。恢复会重跑任务并更新已有记录，无法从每一条中断位置精确续传。旧执行者无法覆盖新执行者或手动停止后的状态。停止操作在进度检查点生效，已提交的记录会保留。

## 运行时存储

`src/fundforge/core/settings.py` 统一定义路径。API、Worker、SDK 和 Alembic 初始化数据库时都会创建以下目录。源码中的 `src/fundforge/data/` 只存放数据处理代码。

| 位置 | 用途 |
| --- | --- |
| `storage/database/funds.db` | SQLite 主数据库 |
| `storage/cache/` | 可重建的 `fund_list.json`、`stock_list.json` 和 `sector_rank.json` |
| `storage/backups/` | 单独存放备份，应用不会自动执行定时备份 |

## 从旧目录升级

1. 停止原有 API、定时任务与数据服务。完整备份数据库和配置。若存在 SQLite WAL 文件，请在进程退出后使用 SQLite 备份接口制作一致性副本。
2. 将 Python 配置放到根目录 `.env`，将数据服务配置放到 `services/data-bridge/.env`。把主库移至 `storage/database/funds.db`，历史备份单独放在 `storage/backups/`。缓存可按上表改名后移入，也可重新生成。已有 Docker 部署需要在启动前将原卷中的主库复制到新卷的 `database/funds.db`，并确保容器用户（UID 5678）有读写权限。应用不会探测或自动导入旧路径。已迁移的工作区请勿重复覆盖。密钥只存在本地配置中。
3. 按根目录 README 安装并启动。首次启动创建缺失表并执行 Alembic 增量升级。旧进程中未完成的运行中任务标记为失败，需要重新提交。可执行 `uv run --frozen alembic current` 查看版本。使用 `FUNDFORGE_HOME` 可指定单独的配置、数据和静态文件根目录，应在进程启动前设置。测试可用 `FUNDFORGE_DATABASE_URL` 指向独立 SQLite 文件。
4. 验证自选分组、详情和历史净值。需要回滚时停止新服务，保留升级后的数据副本，将升级前的一致性备份与对应旧版本代码、配置一起恢复。新写入内容不会自动合并回旧库。容器的命名卷需要单独备份，普通停机使用 `docker compose -f deploy/compose.yaml down`，避免删除卷。

## 已移除入口

- 旧目录、启动文件和导入路径已删除。应用使用 `fundforge-api`、`fundforge-worker` 启动，脚本用 `from fundforge import FundForge`。
- Flask 的 `/api/data-service/*` 透传接口已删除。内部调用直接使用数据服务的 `/api/*`，例如开发环境的 `http://127.0.0.1:3100/api/health`。容器内使用 `http://data-bridge:3100/api`，默认只在 Compose 网络内可见。
- 通用东方财富转发入口 `/api/eastmoney/*` 已删除。工作台通过 `/api/market/` 和 `/api/stock/` 下的业务接口访问行情。完整清单见 [routes.txt](../../tests/fixtures/routes.txt)。
- 原单指数分时接口 `/api/market/sse` 已合并到 `/api/market/indices/intraday`，上证数据位于 `data.sh`。
