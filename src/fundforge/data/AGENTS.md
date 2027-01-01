# 数据层维护约定

先定位接口返回的 `source`、`upstream` 和 `_data_source.sections`。从 `gateway.py` 的能力入口追到具体来源的 `api.py`，再进入实现。源外调用者只依赖公开入口，来源内部可用相对导入。测试可直接验证来源内部的解析器。

| 变更 | 维护位置 |
| --- | --- |
| 某来源改 URL、参数、字段、分页、单位 | `providers/<来源>/` 中对应实现和离线样例。保持 `api.py` 的输入、输出稳定 |
| 选择来源、刷新、降级、合并结果 | `funds/`、`markets/` 和 `gateway.py` |
| 日期、代码、数字、净值、财报、排行等通用规则 | `cleaning/`。保留缺失值，避免把空值转为零 |
| 请求冷却、行情缓存、基金快照、披露存档 | `cache/http.py`、`cache/queries.py`、`cache/market.py`、`cache/sectors.py`、`cache/snapshots.py`、`cache/disclosures.py` |
| 详情、对比、估值的处理和数据库写入 | `pipelines/`。来源仅返回数据，禁止直接写业务表 |

- 基金详情选源、质量校验和回退在 `funds/detail_sources.py`。东财只解析持仓代码，`funds/stock_references.py` 调用数据服务并以名录补缺。`cache/stocks.py` 接收刷新函数，不导入来源。数据服务持仓占比使用小数，`providers/data_bridge/mapper.py` 转为百分数。
- `cleaning/sectors.py` 负责排序和有限数检查。板块列名与缩放系数由同花顺、东财分别提供。`cache/queries.py` 统一行情与板块内存缓存，`cache/dashboard.py` 独立保存最近成功结果。请求默认校验证书。

账本和基金详情的报价共用 `DataGateway.fund_quote`，由 `funds/estimates.py` 组合东财与新浪并优先选当日公布净值。A 股速览由 `markets/dashboard/stocks.py` 聚合热力图行业、腾讯沪深批量总市值报价与新浪北交所行情。新浪 `beijing.py` 按代码升序分页至沪深记录，市值从万元转为元。沪深和北交所分别缓存，缺源查看 `missing`，沪深无有效行情的数量见 `excluded`。

## 来源索引

以下路径相对于 `providers/`。新增来源需提供独立目录和 `api.py`，新增能力时同步检查调用端和来源选择。不要在包导入时联网。

- `eastmoney/` 下的 `fund/` 管理净值、详情、估值、披露、排行和基金目录，`equity/` 管理个股报价、搜索、财报和代码转换，`market_data/` 管理 K 线、板块、ETF、快讯和行情熔断。`market_data/pulse.py` 解析涨停、炸板、跌停和盘口异动，由 `markets/pulse.py` 按上交所交易日汇总。`fund/estimates.py` 的 `ledger_estimate` 核对移动端、估算接口与历史表中的公布净值和前值。
- `ths/` 管理同花顺基金、分红和板块，`csrc/` 管理法定披露，`cninfo/` 管理巨潮统计和公司信息，`jisilu/` 管理 QDII，`tushare/` 管理单位净值。
- `tencent/` 管理腾讯报价、分时、K 线和搜索，`prices.py` 将累计量转为每分钟股数，`yahoo/prices.py` 提供海外分钟行情和回退，两者由 `markets/market.py` 调度并经 `cleaning/series.py` 过滤，`sina/` 管理新浪行情、估值、财报和 ETF，`baostock/` 隔离行情子进程，`biying/` 和 `mairui/` 分别提供港股和 A 股名录。
- `yahoo/`、`nasdaq/`、`stockanalysis/`、`tradingview/` 管理海外数据。各自维护交易所编码和字段格式。
- `tradingview/board.py` 维护全球报价、行业与证券范围，`yahoo/board.py` 维护日内分时、海外指数成交量和商品期货日线，`cnn/` 管理情绪指数，`sse/` 管理上交所休市日补充。跨源组合归 `markets/dashboard/`，缓存归 `cache/dashboard.py`。
- `markets/indicators.py` 组织研究序列，`csindex/api.py` 提供指数点位，`ecb/api.py` 补充 EXR 汇率，`mofcom/api.py` 读取社融，`eastmoney/market_data/indicators.py` 处理宏观、国债、个股估值、资金与事件。指数对齐沪市交易日。分位仅用正样本。见 `tests/test_research_series.py`。
- `bbc/`、`cnbc/`、`dowjones/`、`ft/`、`ecb/`、`federalreserve/` 各自维护 RSS 入口，复用 `infrastructure/http/rss.py`。新闻汇总按频道展示，BBC 中英文与道琼斯旗下 MarketWatch、华尔街日报分别共享上游。
- `baidu/` 管理成交额和快讯，`cls/` 管理财联社快讯，`jijinhao/` 管理贵金属。
- `data_bridge/` 封装 TypeScript 服务协议。服务端来源目录见仓库的 `services/data-bridge/src/providers/`。
- `akshare/` 只放多个上游共用的 SDK 辅助代码和线程锁。特定接口调用及其响应解析归实际上游。例子见 `eastmoney/fund/nav.py` 中的 `akshare_nav`。同一上游的两种传输方式不算两份独立数据。

## 验证

在仓库根目录执行 `uv run --frozen pytest tests/architecture tests/test_market_dashboard.py tests/test_gateway.py tests/test_equities.py tests/test_fund_research.py`。修改公开能力时再运行 `uv run --frozen --extra mcp pytest`，核实 SDK、HTTP 和 MCP。目录变动后更新根 AGENTS.md 的文件树。

## 文件树
```
src/fundforge/data/
├── AGENTS.md
├── gateway.py       # 统一数据入口
├── providers/       # 各数据源独立维护
│   ├── eastmoney/
│   │   ├── api.py
│   │   ├── fund/
│   │   ├── equity/
│   │   └── market_data/
│   ├── tencent/
│   ├── sina/
│   ├── ths/
│   └── ...
├── cleaning/        # 通用清洗与标准化
├── cache/           # 缓存、快照与存档
├── funds/           # 基金数据整合
├── markets/         # 市场数据整合
└── pipelines/       # 采集与批处理
```
