# services/data-bridge/ — TypeScript 数据服务规范

对外 API、环境变量与 curl 样例见 [README.md](README.md)。

## 分层与边界
- 入口：`src/index.ts` 启动 Express，`src/app.ts` 挂载 `/api/{health,funds,market,stocks,news}`。
- 调用链严格遵循：`routes/` → `services/` → `providers/`。供应商选择与内存缓存查 `core/providerChain.ts`、`core/cache.ts`，响应包装与错误查 `core/response.ts`、`core/errors.ts`，共用请求与快讯清洗查 `core/http.ts`、`cleaning/news.ts`。
- **公共入口约束**：`services/*.ts` 只能导入 `../providers/<来源>/index.js` 或 `../providers/types.js`（由仓库根 `tests/architecture/test_providers.py::test_bridge_services_use_public_entries` 校验）；上游 HTTP/HTTPS URL 禁止泄漏到 `providers/` 之外。
- 第三方原始响应解析严格留在对应 `providers/<来源>/`，统一映射到 `src/types/`（股票资料见 `types/stock.ts`）。

## 关键规则与踩坑沉淀
- **东财净值时间戳**：`stock-sdk` 封装的东财净值使用毫秒时间戳，必须经 `cleaning/dates.ts` 转为上海日期后再筛选区间（回归样例见 `tests/providers/stock-sdk.test.mjs`）。
- **北交所 `920` 代码**：股票资料查询必须**先处理 `920` 开头代码**，再判断其他 `9` 开头代码。
- **并发去重**：东财基金并发分区按基金代码共用在途脚本请求。
- **占比单位**：数据服务持仓占比使用**小数**（Python 端 `data/providers/data_bridge/mapper.py` 负责转为百分数）。
- **安全默认值**：默认监听 `127.0.0.1:3100`（容器内经 `BRIDGE_HOST` 调整）；未配置 `CORS_ORIGIN` 时默认禁用跨域读取。
- **格式约定**：2 空格缩进、`camelCase`、**语句使用分号**、**相对导入保留 `.js` 扩展名**。
- 区分路由前缀：本服务为 `/api/funds`、`/api/stocks`，Flask 工作台为 `/api/fund`、`/api/stock`。

## 验证命令
- 离线供应商单测（故障切换需另按 [README](README.md#故障切换验证) 验证）：`npm --prefix services/data-bridge test`
- 类型检查与构建：`npm --prefix services/data-bridge run typecheck && npm --prefix services/data-bridge run build`
- 架构边界联动检查：`uv run --frozen pytest tests/architecture`
