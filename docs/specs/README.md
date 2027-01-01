# Feature Specs

本目录存放 FundForge 的增量功能规格说明，遵循 [SPEC.md](../SPEC.md) 的分级规则：

- **存量模块不批量补写**：已上线的核心模块参考 [ARCHITECTURE.md](../../ARCHITECTURE.md) 与 [reference/](../reference/data-contracts.md)，仅在对其进行大改时补建 Spec。
- **中小改动（单模块、单会话闭环）**：新建单文件 `[编号]-[功能名称].md`（参考 [SPEC.md](../SPEC.md) 精简模板，≤ 30 行）；PR 合并后移入 `archive/` 或直接删除。
- **新模块 / 跨模块大改（涉迁移、公共契约、金融计算口径变化或多会话推进）**：新建目录 `[编号]-[功能名称]/`，包含 `requirements.md`、`plan.md`、`validation.md` 三件套。
- **命名约定**：编号至少两位，按活动、归档和已合并历史中的最大编号递增（如 `01-`、`02-`），名称使用 kebab-case。并行任务合并前检查重号。
- **交接与归档**：在 [路线图](../ROADMAP.md) 链接活动 Spec，跨会话在计划中记录已验证项、阻塞和下一步。合并后将大模块目录整体移入 `archive/`，同步修复相对链接。删除精简 Spec 前将长期口径、决策与验证方法迁入对应参考文档。
