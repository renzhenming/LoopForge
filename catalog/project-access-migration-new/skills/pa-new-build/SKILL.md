# 【新】实现 — ProjectAccess 迁移（分段）

DAG 节点 id = **`scaffold` | `core-flow` | `implementation` | `hardening`** 之一。只改 `handoff.build` 与 **`change.md`**（本 attempt 全文重写）。规程：**`pa-new-handbook`**、**`pa-new-landstar`** + C++/git rules。

## 切分主型（只读）

读 `handoff.plan.slicing.primary`；缺失时从 `plan.md` 的 **`## 切分策略`** 读取；仍无法判定 → 按 **A 深栈** 处理并记入 `change.md`。只适用 **A 或 B** 对应附录，不混用。

## 当前段怎么判

- 以节点 **`nodePrompt` / 节点 id** 为准，对齐 `plan.stages[]` 中同 `stageId` 的 `checklistIds[]`。
- 设置 `build.currentStage` = 本段 id。

## 交卷自检（主干，每段）

| # | 项 |
|---|-----|
| 1 | `change.md` 存在；**`## 本段交付（{stageId}）`** 逐条点名本段 checklist id |
| 2 | 更新 `build.stageResults`：本段 `status=complete`，`checklistDone` = 本段完成的 id |
| 3 | 保留上游 stageResults，不删段 |
| 4 | **非 hardening**：`build.status` 不得 `done`；不写全单 `checklistResults` |
| 5 | **hardening**：汇总全单 `checklistResults`（覆盖 plan 全部 checklist.id）；`build.status=done` |
| 6 | pass 项 `refs[]` 非空（path:line 或测试名） |
| 7 | 不得用笼统一句（如「子模块都已实现」「各格式都已支持」）替代 checklist id 列表 |
| 8 | 另满足 **附录 A** 或 **附录 B** 的交卷追加项（与 plan.primary 一致） |

## change.md

- scaffold～implementation：`## 本段交付` + 按 checklist id 对照（LandStar 行为摘要 → PA 位置）。
- hardening：增加 **`## 全单对照`**（与 ship 复核共用）。

## 附录 A — `primary=A`

| # | 项 |
|---|-----|
| A1 | 本段每条完成的 checklist 须有可达 `refs`；**core-flow** 段须含主链相关 id 的交付记录 |
| A2 | 不得在非 hardening 段提前 claim 全单 done |
| A3 | 不得把 plan 标在其它段的 checklist 在本段一并实现却不改 stageResults |

**禁止（A）**

- 在 `implementation` 一段内一次性提交全部子模块/子报告且 core-flow 未交付主链项。
- 用单个「大而全」类/ref 覆盖多个 `sliceUnit` 的 checklist。

## 附录 B — `primary=B`

| # | 项 |
|---|-----|
| B1 | 本段每完成的 `sliceUnit` 须有**独立** `paHint` refs |
| B2 | 不得用单个基类 + 分支标志覆盖多个 `landstarHint` 指向的不同 LS 类 |
| B3 | 每个 checklist id 在本段交付中可单独对应到类名或测试名 |

**禁止（B）**

- 「Delimited + Xml 两个通用类」一次收工多项并列 parser checklist（除非 plan 仅一条且 antiPattern 明确允许）。
- 本段未列出的 format/parser 用笼统表述冒充完成。

## 禁止（主干）

跨段实现；非本段 checklist；未 hardening 就 `done`。