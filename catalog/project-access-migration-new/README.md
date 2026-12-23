# ProjectAccess 迁移 SOP

| 项 | 值 |
|----|-----|
| Workflow ID | `project-access-migration-new` |
| 阶段 | 澄清 → 方案 → 分段实现 → **审阅** → 交付 |
| DAG | … → hardening → **review** → ship |
| handoff | `schemaVersion: 3` |
| 设计说明 | [`DESIGN.md`](DESIGN.md) |

```bash
python3 scripts/apply-project-access-migration-new.py
```

`apply` 将 **project-access** 默认 workflow 设为 **`project-access-migration-new`**，并清理 v2 staged / legacy delivery 流程与 **pa-discover … pa-release** 等旧角色。

机读仅 **ship · mr-pushed**（`gates/mr_pushed_gate.sh`）。