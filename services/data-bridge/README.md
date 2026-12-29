# FundForge 数据服务

这里是独立的 Express 服务。基金、股票、市场和快讯接口通过供应商链获取数据。Python 端通过 `fundforge.data.providers.data_bridge.client` 调用，也可从其他数据源直接读取。

在本目录执行 `npm ci` 并从 `.env.example` 创建本地 `.env`。用 `npm run dev` 启动，检查 [健康接口](http://localhost:3100/api/health)。发布前运行 `npm run typecheck` 和 `npm run build`，编译后用 `npm start` 启动。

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
- `GET /api/funds/estimates?codes=161725,110022`（按代码去重）
- `GET /api/funds/:code/estimate`
- `GET /api/funds/:code/basic`
- `GET /api/funds/:code/detail`（聚合：basic + estimate + nav + rank + dividends + holdings + managers + assetAllocation + performance + subscriptionRedemption）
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

### 缓存策略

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

## Python 调用

```python
from fundforge.data.providers.data_bridge.client import get_data_service_client

client = get_data_service_client()
estimates = client.get_fund_estimates(["161725"])
```

数据源失败时客户端抛出 `DataServiceError`。新增供应商时请把第三方响应映射到 `src/types/` 定义的字段，将供应商选择、缓存与超时策略放在服务层。
