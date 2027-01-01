# FundForge 数据服务

这里是独立的 Express 服务。基金、股票、市场和快讯接口通过供应商链获取数据。Python 端由 `DataGateway` 组织取数，经 `data/providers/data_bridge/api.py` 接入服务，也可从其他数据源直接读取。开发规范与边界约束见 [AGENTS.md](AGENTS.md)，系统整体架构见 [ARCHITECTURE.md](../../ARCHITECTURE.md)，跨端数据契约见 [data-contracts.md](../../docs/reference/data-contracts.md)。

在本目录执行 `npm ci` ，需要覆盖默认配置时再复制 `.env.example` 为本地 `.env`。用 `npm run dev` 启动，检查 [健康接口](http://localhost:3100/api/health)。发布前运行 `npm run typecheck` 和 `npm run build`，编译后用 `npm start` 启动。

## ProviderChain 工作方式

`ProviderChain<P>` 按优先级顺序调用已注册的 provider。主源（如 stock-sdk）失败时，自动 fallback 到下一个（如 eastmoney）。仅当**所有** provider 都失败时才抛出错误。

每次响应包含统一 meta：

```json
{
  "source": "DataService",
  "provider": "stock-sdk",
  "fallback": false,
  "cached": false,
  "stale": false,
  "updatedAt": "2026-06-19T10:00:00.000Z"
}
```

多 provider 混合时（如 batch estimates、news flash）：

```json
{
  "source": "DataService",
  "provider": "mixed",
  "fallback": true,
  "cached": false,
  "stale": false,
  "updatedAt": "..."
}
```

统一错误：

```json
{
  "success": false,
  "error": {
    "code": "PROVIDER_UNAVAILABLE",
    "message": "...",
    "detail": { "providerErrors": [...] }
  },
  "meta": {}
}
```

## 当前 Provider 列表

| Provider | 名称 | 已实现能力 |
| --- | --- | --- |
| `stock-sdk` | `stock-sdk` | 基金估值、净值历史、排名历史、分红、市场行情、K线、指数 |
| `eastmoney` | `eastmoney` | 基金估值、净值历史、基金搜索、基本信息、持仓、基金经理、资产配置、业绩、认购赎回、板块、成分股、指数、快讯 |
| `tencent` | `tencent` | 沪深北和港股名称、交易所等参考信息 |
| `baidu` | `baidu` | 快讯（百度股市通） |
| `cls` | `cls` | 快讯（财联社） |

## 安装与启动

Node.js 版本要求：`>= 18`。

```bash
cd services/data-bridge
npm ci
```

开发模式：

```bash
npm run dev
```

构建：

```bash
npm test
npm run typecheck
npm run build
```

生产启动：

```bash
npm start
```

默认端口：`3100`。

## 已支持 API 列表

### 健康检查
- `GET /api/health`

### 基金
- `GET /api/funds/search?q=<keyword>`
- `GET /api/funds/estimates?codes=161725,110022`（按代码去重，分别检查 `data.items`、`data.failed` 和 `data.summary`）
- `GET /api/funds/:code/estimate`
- `GET /api/funds/:code/basic`
- `GET /api/funds/:code/detail`（并发聚合 16 个分区，见 [getFundDetail](src/services/fundService.ts)）
- `GET /api/funds/:code/nav-history?startDate=&endDate=`
- `GET /api/funds/:code/rank-history`
- `GET /api/funds/:code/dividends`
- `GET /api/funds/:code/holdings`
- `GET /api/funds/:code/managers`
- `GET /api/funds/:code/asset-allocation`

### 市场
- `GET /api/market/quotes?symbols=sh600519,sz000001`
- `GET /api/market/kline/:symbol?period=daily&adjust=none&startDate=&endDate=`
- `GET /api/market/indices`
- `GET /api/market/sectors`
- `GET /api/market/sectors/:code/constituents`

### 股票
- `GET /api/stocks/:code/reference`
- `GET /api/stocks/references?codes=600519,000001`（单次最多 100 个）

### 新闻
- `GET /api/news/flash?count=30`

### 分区失败与缓存策略

详情接口每个分区最多等待 12 秒。即使所有分区失败，聚合请求仍可能返回 HTTP 200 和 `success=true`。先检查 `data.failedSections`，再读 `data.sections.<名称>` 的 `data`、`provider`、`cached` 和 `updatedAt`。失败分区返回 `data=null` 和 `error.code=SECTION_FAILED`。顶层 `meta.fallback` 在有东财分区时就可能为真，不能据此断定主源故障。

| 数据类型 | TTL |
| --- | --- |
| 基金估值 | 30 秒 |
| 市场行情 | 15 秒 |
| 市场 K 线 | 1 小时 |
| 基金信息（basic/holdings/managers 等） | 24 小时 |
| 基金历史净值 | 24 小时 |
| 基金排名历史 | 24 小时 |
| 基金分红 | 7 天 |
| 股票参考 | 7 天 |

## curl 测试样例

```bash
curl "http://localhost:3100/api/health"
curl "http://localhost:3100/api/funds/search?q=招商"
curl "http://localhost:3100/api/funds/161725/basic"
curl "http://localhost:3100/api/funds/161725/detail"
curl "http://localhost:3100/api/funds/161725/estimate"
curl "http://localhost:3100/api/funds/estimates?codes=161725,110022"
curl "http://localhost:3100/api/funds/161725/holdings"
curl "http://localhost:3100/api/funds/161725/managers"
curl "http://localhost:3100/api/stocks/600519/reference"
curl "http://localhost:3100/api/stocks/references?codes=600519,000001"
curl "http://localhost:3100/api/market/indices"
curl "http://localhost:3100/api/market/sectors"
curl "http://localhost:3100/api/news/flash"
```

## 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `PORT` | `3100` | 服务端口 |
| `NODE_ENV` | `development` | 环境 |
| `BRIDGE_HOST` | `127.0.0.1` | 本地监听地址，容器内设为 `0.0.0.0` |
| `CORS_ORIGIN` | 未配置时关闭跨域 | 允许的来源以逗号分隔，示例配置为 `http://localhost:5176` |
| `CACHE_MAX_ENTRIES` | `2000` | 内存缓存条目上限，非法值使用默认值 |
| `STOCK_SDK_TIMEOUT_MS` | `10000` | stock-sdk 超时 |
| `DATA_SERVICE_FORCE_STOCK_SDK_FAILURE` | （未设置） | 设为 `1` 模拟 stock-sdk 失败（验证 eastmoney fallback） |

## 故障切换验证

此检查需要联网。在独立终端从服务目录运行 `DATA_SERVICE_FORCE_STOCK_SDK_FAILURE=1 PORT=3101 npm run dev`（Bash），再请求 `curl http://127.0.0.1:3101/api/funds/161725/estimate`。东财可用时检查 `meta.provider=eastmoney`、`meta.fallback=true`。两条路径均失败时应返回 503 和 `PROVIDER_UNAVAILABLE`。结束后停止测试进程。健康接口只检查服务是否响应。

## Python 调用

从仓库根目录使用公开入口。要验证桥接服务本身，请显式指定来源。

```python
from fundforge import FundForge

detail = FundForge().get_detail("161725", source="data_service")
print(detail["_data_source"])
```

该示例需要启动数据服务，会写入本地快照。桥接错误由 Python 数据层转换为 `ServiceError`。自动质量检查与回退见[来源策略](../../docs/reference/data-contracts.md#基金详情来源策略与快照)。新增供应商时在来源目录内完成字段映射，服务层负责选源、缓存与超时。
