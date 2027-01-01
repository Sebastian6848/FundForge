# src/fundforge/data/ — 数据层维护约定

排查取数问题时，先看响应里的 `source`、`upstream`、`_data_source.sections`、`missing` 与采集时间，再从 `gateway.py` 能力入口追到具体来源的 `api.py`。详尽单位与来源策略见 [data-contracts.md](../../../docs/reference/data-contracts.md) 与 [research-series.md](../../../docs/reference/research-series.md)。

## 目录职责与硬边界
- `gateway.py`：对外统一入口 `DataGateway`（共享实例 `gateway`）。
- `providers/<来源>/`：每个上游独立维护 URL、请求头、分页、字段映射、单位转换、熔断与特有错误；**源外代码只允许导入 `<来源>/api.py`**，来源间禁止互导内部实现（共享 `akshare/runtime.py` 线程锁除外），来源禁止导入数据库模型或直接写业务表。
- `cleaning/`：通用日期、代码、数字、净值、财报、排行与板块清洗；**禁止导入 `providers/`**；保留缺失值，禁止把空值转为零。
- `cache/`：请求冷却（`http.py`）、内存缓存（`queries.py`）、大盘快照（`dashboard.py`）、基金快照（`snapshots.py`）、披露存档（`disclosures.py`）、名录缓存（`stocks.py`）；**禁止导入 `providers/`**（通过参数接收刷新函数）。
- `funds/` 与 `markets/`：跨源选择、刷新、降级、质量校验与结果合并。
- `pipelines/`：详情、对比、估值、行业补缺等批处理与数据库写入。

以上依赖与证书校验边界由 `tests/architecture/test_providers.py` 自动断言（禁止 `verify=False` 或关闭证书警告）。

## 关键踩坑沉淀（修改相关来源前必看）
1. **AKShare 并发崩溃**：内部使用 MiniRacer 的巨潮与新浪接口必须共用 `providers/akshare/runtime.py` 的锁，防止并发初始化导致进程退出。
2. **沪深北代码与板块**：
   - `cleaning/symbols.py` 识别交易所与板块（返回可选 `board`）。东财搜索科创板分类为 `23`，北交所需在 `NEEQ` 中核对京 A 标识。
   - 腾讯科创板成交量原值为股；北交所与科创板历史 K 线优先 AKShare 新浪，禁止把单条快照当成整段历史或用不复权数据填前复权。
3. **A 股速览总市值**：沪深从 TradingView 热力图取代码与行业，再由 `providers/tencent/prices.py::mainland_rank_quotes` 批量取人民币公司总市值（用 `688825` 核对速览与个股报价）；**禁止用热力图单一股类权重推算公司总市值**。北交所由 `providers/sina/beijing.py` 按代码升序分页补充，市值从万元转元；缺源看 `missing`，沪深无有效行情计数见 `excluded`。
4. **基金估值、净值与披露**：
   - `funds/estimates.py`（`resolve_quote`）按上海最近交易日依次选公布净值、天天基金估算、新浪估算；旧净值仅计市值；**禁止把估算涨幅配给公布净值**。
   - 证监会披露（`csrc/filings.py`）主代码和份额代码分别校验，禁止混用其他份额净值；近期披露日报禁止填入历史回测；HTML 用 Beautiful Soup 解析，**禁止执行上游脚本**。
   - 货币基金收益单独存入 `money_market`，禁止当成净值回测。
   - 历史持仓必须匹配指定报告期；联网失败时才回退 `cache/disclosures.py` 的同报告期存档（带 `cached`、`captured_at`），禁止用最新一期代替。多页排行必须固定第一页来源。
   - 集成模式下 `_detail_holdings` 只按同报告期、同股票代码补入东财行业，再由 `pipelines/industry.py` 本地字典填缺。东财内部解析持仓代码后由 `funds/stock_references.py` 补名称与交易所；`data_bridge/mapper.py` 把数据服务的小数占比转为百分数。
   - 单基历史（`eastmoney/fund/research.py`）申赎用亿份、规模用亿元，`_extend_charts` 只补早于近期序列的记录，资产配置与规模变动各保留原表净资产。
5. **同源识别**：天天基金、基金移动接口、AKShare 东财封装共享东财上游；`data_bridge` 只是传输层，多条路径无法消除单上游故障。`public_funds.get` 连续 3 次连接失败/403/429/5xx 对该主机冷却 60 秒。
6. **子进程与线程隔离**：`baostock/worker.py` 用子进程隔离连接。不要在包导入时发起网络请求。

## 来源索引（相对于 `providers/`）
- **东方财富系**：`eastmoney/fund/`（净值/详情/估值/披露/排行/目录；`estimates.py::ledger_estimate` 核对多处公布净值与前值）、`eastmoney/equity/`（报价/搜索/财报/代码）、`eastmoney/market_data/`（K 线/板块/ETF/快讯/熔断/`pulse.py`/`indicators.py`）。
- **国内基金与股票**：`ths/`（基金/分红/板块）、`csrc/`（法定披露）、`cninfo/`（巨潮统计/档案/分红）、`jisilu/`（QDII）、`tushare/`（单位净值，无 `TUSHARE_TOKEN` 时跳过）、`tencent/`（报价/分时/K 线/搜索，累计量转每分钟股数）、`sina/`（行情/北交所/ETF/指数/估值/财报）、`baostock/`（子进程 K 线）、`biying/`（港股名录）、`mairui/`（A 股名录）。
- **海外与全球大盘**：`yahoo/`（海外报价/分时/K 线/财报/指数成交量/商品期货）、`nasdaq/`、`stockanalysis/`、`tradingview/`（全球报价/行业/证券范围）、`cnn/`（情绪指数）、`sse/`（上交所休市日补充）、`csindex/`（中证指数）、`ecb/`（汇率 + RSS）、`mofcom/`（社融）。
- **新闻与贵金属**：`bbc/`、`cnbc/`、`dowjones/`、`ft/`、`federalreserve/`（复用 `infrastructure/http/rss.py`；BBC 中英文、道琼斯旗下 MarketWatch/WSJ 分别共享上游）、`baidu/`（成交额/快讯）、`cls/`（财联社快讯）、`jijinhao/`（现货贵金属与金店报价）。
- **共享与桥接**：`akshare/`（仅放跨上游 SDK 辅助与锁，具体解析归实际上游）、`data_bridge/`（封装 `services/data-bridge` HTTP 协议）。

## 验证命令
- 架构边界（必跑）：`uv run --frozen pytest tests/architecture`
- 跨源、单位与回退：`uv run --frozen pytest tests/test_gateway.py tests/test_equities.py tests/test_fund_research.py tests/test_market_dashboard.py tests/test_research_series.py`
- 公开能力变更补跑：`uv run --frozen --extra mcp pytest tests/test_platform.py tests/test_mcp.py`
- `DISABLE_AKSHARE_FALLBACK=1` 仅影响显式检查它的选源分支，不能保证离线。测试需替换实际联网入口。
