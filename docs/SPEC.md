# SPEC 写作规范与模板

> 目的：把 **“做什么、怎么做、怎么算做完”** 彻底解耦，并作为跨会话记忆锚点，防止 AI 在长任务中偏离范围或遗忘上下文。

## 使用原则
1. **存量项目按需补齐**：`docs/specs/` 坚持“动哪块、补哪块”，不要提前为近期不改动的老模块批量补写历史 Spec。
2. **靠踩坑沉淀局部规则**：反复出现的错误优先补自动化回归。无法自动检查的经验写入对应目录的 `AGENTS.md`（根目录 / `src/fundforge/` / `src/fundforge/data/` / `apps/web/` / `services/data-bridge/`）。
3. **顺手记录技术债**：探索或重构老模块时发现的问题与历史包袱，随手记入 [TECH_DEBT.md](TECH_DEBT.md)。
4. **严控目录颗粒度**：`docs/specs/` 下每个目录对应一个完整大模块或核心能力（如 `01-ledger-multicurrency/`），严禁为每个子功能建目录；细分步骤写进 `plan.md` 的任务组。

---

## 任务分级处理

| 任务类型 | 判定标准 | 处理方式 |
| :--- | :--- | :--- |
| **只读分析 / 纯文档维护** | 不改变业务行为 | 不建功能 Spec。只读任务不改文件，文档修改核对引用、命令与文件树 |
| **修 Bug / 小微调** | 缺陷修复、文案或样式微调、无新增业务规则 | 不新建 Spec；优先复现失败测试驱动修复，若改变了既有 Spec 或口径文档则顺手更新原文件 |
| **局部重构 / 中小改动** | 单模块内、单会话可闭环、不涉及数据库迁移或跨模块公共契约变更 | 在 `docs/specs/` 下新建单文件 `[编号]-[功能名称].md`，用下方精简模板，走 3 步快捷流程 |
| **新模块 / 跨模块大改** | 跨模块联动、涉及 Alembic 迁移 / HTTP·SDK·MCP 公共契约变更 / 金融口径调整，或需多会话推进 | 在 `docs/specs/` 下新建目录 `[编号]-[功能名称]/`，启用 `requirements.md`、`plan.md`、`validation.md` 三件套 |

---

## 单文件精简模板（中小改动专用，≤ 30 行）

```markdown
# Spec: [功能或改动名称]

## 1. 范围与不做
- **目标**：[1-2 句话说明要解决什么问题及预期行为]
- **不做（Out of Scope）**：[明确排除的边界，防止顺手重构无关代码]

## 2. 改动文件与步骤
- **涉及文件**：`src/fundforge/...`、`tests/test_...py`
- **步骤**：
  - [ ] 1. 补充/更新覆盖核心行为与边界条件的离线测试（确认先红）
  - [ ] 2. 完成最小必要实现并确保单测通过
  - [ ] 3. 运行受影响模块检查并按授权与 `docs/GIT.md` 交付

## 3. 验收命令与标准
- `uv run --frozen pytest tests/<file>.py`（退出码 0）
- `npm --prefix apps/web test && npm --prefix apps/web run build`（若改前端）
- [可观察业务结果，如：接口返回 200 且保留缺失值为 null]

## 4. 清理方法
- PR 合并后移入 `docs/specs/archive/` 或直接删除（Git 历史已留存），保持 `docs/specs/` 整洁。
```

---

## 完整 SDD 三件套（大模块 / 跨模块大改，单文件 ≤ 200 行）

| 文件 | 核心回答的问题 | 使用时机与读者 |
| :--- | :--- | :--- |
| `requirements.md` | **Why & What**（解决什么、边界在哪、决策依据） | 规划阶段人机敲定，实现阶段按已确认范围执行，需求变更时同步修订 |
| `plan.md` | **How & Order**（垂直切片任务组、接口约定与顺序） | 实现阶段作为看板，每组实际验证通过后打勾 |
| `validation.md` | **Proof of Done**（可独立复验的验收契约） | 验收阶段交给**新会话或独立 Subagent** 盲测核对 |

### 1. `requirements.md` 模板
- 重点消除歧义并锁死 **Out of Scope** 与 **关键决策（含否决方案）**，不写底层代码实现细节。

```markdown
# Requirements

## 1. 背景与目标
- **要解决的问题**：[1-2 句话说明当前痛点]
- **预期结果**：[用户或系统可观察的具体变化]

## 2. 功能范围（In Scope）
- [R1] ...
- [R2] ...

## 3. 明确不做（Out of Scope）
- ...

## 4. 关键决策与约束
- **数据口径 / 来源**：[单位、币种、复权、日期、缺失值语义]
- **方案取舍**：[选定方案与否决备选方案的理由]
- **架构约束**：遵循 `ARCHITECTURE.md`（脱离 Flask、走 `DataGateway`、供应商隔离等）
```

### 2. `plan.md` 模板
- 按**垂直切片（Tracer Bullet）**组织，严禁水平分层（不要“先建完所有表 → 再写所有 API → 最后写前端”）。
- 显式标注核心接口签名、涉及文件、`[AFK]`（可自主推进）与 `[HITL: ...]`（写清待确认的决策，例如破坏性迁移或尚未确定的金融计算口径）。任务分级决定文档深度，是否暂停按根指引和已有授权判断。

```markdown
# Plan

## 变更总览与接口约定
- 涉及模块：`src/fundforge/...`、`apps/api/routes/...`、`apps/web/src/features/...`
- 核心契约（先定签名再填实现）：
  - `DataGateway.<method>(...) -> dict`

## 任务组（Task Groups）

### Task 1: [垂直切片 1 — 核心逻辑与离线测试] [AFK]
- **依赖**：无
- **目标**：[脱离 Web 可运行的最小闭环]
- **涉及文件**：`src/fundforge/...`、`tests/test_...py`
- **步骤**：
  - [ ] 1.1 先写覆盖正常与边界条件（空值/断源/非法值）的测试（确认先红）
  - [ ] 1.2 实现核心逻辑
  - [ ] 1.3 运行单测全绿并提交 Commit

### Task 2: [垂直切片 2 — 迁移与 HTTP/MCP/UI 接入] [HITL: 确认迁移与契约变更]
- **依赖**：Task 1
- **目标**：[接入持久化与调用端]
- **涉及文件**：`src/fundforge/infrastructure/database/migrations/versions/...`、`apps/api/routes/...`、`tests/fixtures/routes.txt`
- **步骤**：
  - [ ] 2.1 新增迁移脚本并在旧库副本上验证升级（涉及破坏性操作时先确认方案）
  - [ ] 2.2 接入路由、SDK、MCP 并同步更新 `tests/fixtures/routes.txt`
  - [ ] 2.3 运行全量校验并提交 Commit
```

### 3. `validation.md` 模板
- 所有条件必须客观、可量化、可复制执行，并映射回 `[R1]` `[R2]`。

```markdown
# Validation

## 复验范围
- 基线与待验版本：[基线 SHA、目标 SHA、未提交及新增文件清单]
- 环境与样本：[可重复的准备步骤、隔离库、固定日期、模拟断源方法]
- 排除范围与禁止变更：[摘录关键限制，避免依赖开发者口述]
- 证据：[逐项记录命令、退出码、观测值、通过/失败/阻塞及原因]

## 1. 自动化检查清单（全量必过，退出码 0）
- [ ] 文件树：`python3 scripts/update_tree.py --check`
- [ ] 架构边界：`uv run --frozen pytest tests/architecture`
- [ ] 目标测试：`uv run --frozen --extra mcp pytest tests/<target>.py tests/test_mcp.py`
- [ ] Python 回归：`uv run --frozen --extra mcp pytest`
- [ ] 前端与数据服务：`npm --prefix services/data-bridge test && npm --prefix services/data-bridge run typecheck && npm --prefix services/data-bridge run build && npm --prefix apps/web test && npm --prefix apps/web run typecheck && npm --prefix apps/web run build`

## 2. 需求逐项验收（对应 requirements.md）
- [ ] **[R1] ...**：[具体输入/命令/接口请求 + 预期返回字段/数值/截图验证]
- [ ] **[R2] ...**：[含 390px 窄屏、1440px 桌面、深色主题检查（若涉 UI）]

## 3. 审查红线（独立 Subagent / 新会话核对）
- [ ] `git diff origin/master...HEAD` 未削弱或删除既有测试断言
- [ ] 核对未提交、已暂存和未跟踪文件，未触碰 `Out of Scope` 中排除的模块，未泄漏敏感信息/本地库文件
- [ ] 金融计算使用固定日期与净值样例，口径变更已同步 `docs/reference/`
- [ ] 偏离原计划处已同步更新 `requirements.md`、`plan.md` 与对应 `AGENTS.md`

## 4. 合并条件（Merge Gate）
- 以上 1–3 全部勾选，无合并冲突，等待人类开发者确认后按 `docs/GIT.md` 合并。
```
