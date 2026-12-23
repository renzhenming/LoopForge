# 【新】方案 — ProjectAccess 迁移

产出 **触点 + 核对清单 + 四段实施划分**（`plan.stages[]`）。只改 `handoff.plan` 与 `complexity`。产物 **`plan.md`**。规程：**`pa-new-handbook`**。

## 交卷自检

| # | 项 |
|---|-----|
| 1 | `plan.md` 存在 |
| 2 | `plan.checklist[]`：每条含 `id`、`acIds[]`、`what` |
| 3 | 每个 `clarify.acceptance[].id` 出现在某条 checklist 的 `acIds` |
| 4 | **`plan.stages[]` 恰好 4 段**，`stageId` 依次为 scaffold、core-flow、implementation、hardening |
| 5 | 每段的 `checklistIds[]` 非空；所有 checklist.id 被恰好一段引用 |
| 6 | core 项有 `landstarHint` 或 `paHint`（path）；闭不上 → **rework(clarify)** |

## stages 示例

```json
{
  "stageId": "scaffold",
  "goal": "骨架与编译链",
  "checklistIds": ["CHK-1", "CHK-2"]
}
```

## 怎么做

1. 从 acceptance 列 touchpoints。
2. 写 checklist（8～20+ 条，L 可更多）。
3. 把 checklist **分摊到四段**（先主路径后边角；hardening 放测试/对齐收尾）。
4. `plan.md`：阶段表 + 风险 + 建议顺序。

## 禁止

改业务源码；使用 v2 `workCard` / `developmentStages` 字段名（用本 skill 的 checklist + stages）。