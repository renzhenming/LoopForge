# 【新】实现 — ProjectAccess 迁移（分段）

DAG 节点 id = **`scaffold` | `core-flow` | `implementation` | `hardening`** 之一。只改 `handoff.build` 与 **`change.md`**（本 attempt 全文重写）。规程：**`pa-new-handbook`**、**`pa-new-landstar`** + C++/git rules。

## 当前段怎么判

- 以节点 **`nodePrompt` / 节点 id** 为准，对齐 `plan.stages[]` 中同 `stageId` 的 `checklistIds[]`。
- 设置 `build.currentStage` = 本段 id。

## 交卷自检（每段）

| # | 项 |
|---|-----|
| 1 | `change.md` 存在；**`## 本段交付（{stageId}）`** 记录本段 checklist |
| 2 | 更新 `build.stageResults`：本段 `status=complete`，`checklistDone` = 本段完成的 id |
| 3 | 保留上游 stageResults，不删段 |
| 4 | **非 hardening**：`build.status` 不得 `done`；不写全单 `checklistResults` |
| 5 | **hardening**：汇总全单 `checklistResults`（覆盖 plan 全部 checklist.id）；`build.status=done` |
| 6 | pass 项 `refs[]` 非空（path:line 或测试名） |

## change.md

- scaffold～implementation：`## 本段交付` + 简要对照。
- hardening：增加 **`## 全单对照`**（与 ship 复核共用）。

## 禁止

跨段实现；非本段 checklist；未 hardening 就 `done`。