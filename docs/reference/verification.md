# 按改动选择回归检查

在仓库根目录用 `uv run --frozen --extra mcp pytest` 加上表中测试路径执行单组回归。先复现具体问题，再跑关联系统。交付检查见[开发指引](../../AGENTS.md#3-常用命令)。

| 改动 | 优先运行 | 需要保留的证据 |
| --- | --- | --- |
| 来源、单位和降级 | `tests/architecture`、`tests/test_gateway.py`、`tests/test_equities.py` | 主源为空、失败、显式选源、缺失值和真实零值。核对 SDK 的股与 HTTP 的手、复权和交易所日期 |
| 大盘、列表和研究序列 | `tests/test_market_dashboard.py`、`tests/test_research_series.py` | 部分市场缺失、旧值标记、排序分页、报告期与可得日 |
| 基金详情、披露和行业 | `tests/test_fund_research.py`、`tests/test_fund_industry_classification.py` | 同份额、同报告期匹配，持仓占比单位，货币基金收益隔离 |
| 估值、对比和账本 | `tests/test_workspaces.py`、`tests/test_account.py` | 公布净值替代估算、期初余额、挂单结算、失败回滚、旧版本冲突和现金流 |
| 风险与回测 | `tests/test_risk.py`、`tests/test_backtest_engine.py`、`tests/test_platform.py` | 固定日期和净值，核对手续费、分红、回撤符号、快照过期。修改 [策略样本](../../tests/fixtures/strategies.json) 前解释差额 |
| 存储与迁移 | `tests/test_storage.py`、`tests/test_account.py` | 空库初始化、缓存写失败保留旧值。另用旧库副本检查升级和重复启动 |
| HTTP、SDK 与 MCP | `tests/test_platform.py`、`tests/test_mcp.py` | 核对[路由](../../tests/fixtures/routes.txt)和[响应样本](../../tests/fixtures/responses.json)，用真实 stdio 客户端验证工具发现和调用 |

## 隔离数据

以下 Bash 示例在子 shell 内隔离 Python 存储，退出后原环境不变。临时目录仅用于合成样本。测试旧版本升级时，将一致性副本放入独立目录，启动前核对最终连接路径。不要在个人账本上演练恢复、导入或冲突。

```bash
(
  set -eu
  export FUNDFORGE_HOME="$(mktemp -d)"
  export FUNDFORGE_DATABASE_URL="sqlite:///$FUNDFORGE_HOME/check.db"
  uv run --frozen --extra mcp pytest tests/test_storage.py tests/test_account.py tests/test_mcp.py
)
```

`FUNDFORGE_HOME` 同时改变前端静态目录与 Python 的配置路径。浏览器联调可保留项目根目录，单独设置临时数据库 URL，并使用独立浏览器配置文件。此时仓库文件缓存仍会共用。数据服务的环境变量和端口另行配置。

## 浏览器验收

按 [README](../../README.md#快速开始) 启动。对受影响路径检查 1440px、390px 和明暗主题，记录路由、操作、预期与实际结果。报价随时间改变，固定金额用离线样本断言。截图先脱敏。

- **搜索与列表**　输入 `000001` 验证同码股基任选、键盘选择和快速换词。仅进入列表时不加载详情。切换沪深北、排序、页码后进入详情再返回，核对筛选。窄屏横滑时名称列固定。
- **个股与基金**　用 `688825` 对照列表和详情的公司总市值，用 `300750` 切换分时和日 K，核对涨跌基准。用 `014855` 切换持仓报告期和放大明细，核对行业、占比变动与持仓市值。用 `000198` 检查万份收益与普通净值分开。
- **账本与流水**　创建两个测试账本，切换后核对持仓和挂单。两标签页编辑同一版本，后提交应返回 409，重新加载后应保留先提交的结果。旧流水重复导入不应重复改变份额。
- **投研看板**　切换榜单类别与周期，验证缓存隔离。断源后区分旧结果与空结果，恢复后手动刷新。时效见[看板契约](data-contracts.md#在线投研看板)。

若缺少行情、浏览器或旧库副本，标明具体未验证项。构建成功只能证明产物生成。
