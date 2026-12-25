# 【新】方案 — ProjectAccess 迁移

产出 **触点 + 核对清单 + 四段实施划分**（`plan.stages[]`）。只改 `handoff.plan` 与 `complexity`。产物 **`plan.md`**。规程：**`pa-new-handbook`**。

DAG 上四段 build 节点是**固定节奏槽**（`scaffold` → `core-flow` → `implementation` → `hardening`）；每段装什么由 **切分主型 A 或 B** 决定（见下文），不得默认「implementation = 整项需求一次做完」。

## 交卷自检（主干）

| # | 项 |
|---|-----|
| 1 | `plan.md` 存在，且含 **`## 切分策略`**（写明 `primary` A 或 B、`units[]`、四段角色说明） |
| 2 | `plan.checklist[]`：每条含 `id`、`acIds[]`、`what` |
| 3 | 每个 `clarify.acceptance[].id` 出现在某条 checklist 的 `acIds` |
| 4 | **`plan.stages[]` 恰好 4 段**，`stageId` 依次为 scaffold、core-flow、implementation、hardening |
| 5 | 每段的 `checklistIds[]` 非空；所有 checklist.id 被恰好一段引用 |
| 6 | 核心 checklist 有 `landstarHint` 或 `paHint`（path）；闭不上 → **rework(clarify)** |
| 7 | `clarify.resolvedDecisions[]` 须覆盖影响实现的口径；`openQuestions` 不得含影响实现的 INCONCLUSIVE；否则 → **rework(clarify)** |
| 8 | `handoff.plan.slicing.primary` ∈ **A \| B**，`units[]` 与 `plan.md` 一致（供 build/review 只读） |
| 9 | 另满足下方 **附录 A** 或 **附录 B** 的交卷追加项（与 primary 一致） |

## 切分主型：A 与 B（二选一）

| 型 | 何时选 | `units[]` 表示什么 |
|----|--------|-------------------|
| **A 深栈** | 单能力、调用链深、模块/子域有先后依赖（典型：一次导出/GCP） | 模块、子报告、链路阶段等**竖切单元** |
| **B 广栈** | ≥2 个**并列** LandStar 触点且语义相对独立（典型：多格式导入、多 Parser） | 每格式 / 每 Parser / 每独立 LS 类 |

**判定提示**：深链单能力 → A；并列多 Parser/多格式 → B。介于两者时写在 `resolvedDecisions`，只选一种 primary。

> C/D（横切管道、纯修补）尚未在生产需求验证，**本 SOP 不写入**；日后新类型单独扩 catalog revision。

## 四段角色（槽位语义；随 primary 填内容）

| stageId | 共性 |
|---------|------|
| scaffold | 契约、接口、边界、目录/注册 |
| core-flow | 打通**关键纵向路径**（见附录 A/B） |
| implementation | 其余分摊单元（见附录 A/B） |
| hardening | 单测/金样/回归/错误语义；全单 checklist 证据 |

## Checklist 条目（每条建议）

- `id`、`acIds[]`、`what`（可关闭的一句话）
- `sliceUnit`（**必填**：分摊单元名，含义随 primary，见附录）
- `landstarHint` / `paHint`（核心项须至少有其一 path）
- `doneWhen`：完成判据（类名、测试名、行为句）
- `antiPattern`（**建议**：本项禁止的偷懒写法，见附录）

**禁止**单条 checklist 写「实现全部子模块/全部格式/整项需求」。

## stages 示例

**A 深栈（导出类）**

```json
{
  "stageId": "core-flow",
  "goal": "主编排 + 主路径子域端到端",
  "checklistIds": ["CHK-3", "CHK-4"]
}
```

**B 广栈（多格式导入）**

```json
{
  "stageId": "core-flow",
  "goal": "分派主链 + 1 个格式/parser 样板端到端",
  "checklistIds": ["CHK-3", "CHK-4"]
}
```

## 怎么做

1. Read `handoff.clarify`、acceptance、`resolvedDecisions`、`recommendedSlicing`。
2. 确认 **primary**（与 clarify 推荐一致或说明调整理由）。
3. 写 **`## 切分策略`** + 按附录 A/B 列 `units[]` 与四段分摊规则。
4. 从 acceptance 列 touchpoints，写 checklist（8～20+ 条，L 可更多），补字段与 `antiPattern`。
5. 分摊到四段；合并 `handoff.plan`（含 `slicing`）。

## 附录 A — 深栈（`primary=A`）

**四段分摊**

| stageId | 宜放什么 |
|---------|----------|
| scaffold | 契约、公开面、子模块目录 |
| core-flow | **主调用链**上的关键模块端到端（可含多个 checklist，但须同一主链依赖顺序） |
| implementation | 同能力内**次级/并行**子域（子报告、辅助模块等），非主链一次性堆满 |
| hardening | 分层单测、错误语义、主编排回归 |

**交卷追加自检**

| # | 项 |
|---|-----|
| A1 | `core-flow` 至少一条 checklist 标「主链」；不得把全部子模块 checklist 只挂在 `implementation` |
| A2 | 每个 `sliceUnit` 至少一条 checklist；各有 `landstarHint` 或 `paHint` |
| A3 | 每条实现类 checklist 的 `doneWhen` 含**可验证类名或测试名** |

**antiPattern（建议写入 checklist）**

- 整棵能力树（全部子报告/子模块）只在一个 `implementation` 段关单。
- core-flow 仅为空壳编译通过、主链行为留到 implementation 一次写完。
- 无 `landstarHint` 的「大段实现」checklist。

## 附录 B — 广栈（`primary=B`）

**四段分摊**

| stageId | 宜放什么 |
|---------|----------|
| scaffold | 统一模型、分派/注册、夹具目录 |
| core-flow | **恰好 1 个** `sliceUnit` 的纵向样板（到统一模型/主路径） |
| implementation | **其余** units（各格式/parser） |
| hardening | 逐 unit 金样/往返/回归 |

**交卷追加自检**

| # | 项 |
|---|-----|
| B1 | 每个并列 `sliceUnit` 至少一条 checklist，且各有 `landstarHint` |
| B2 | 不得把全部并列 units 的 checklist 只挂在同一 `stageId` |
| B3 | 每条实现类 checklist 的 `doneWhen` 含**独立 C++ 类型名**（或明确 reader 类名） |

**antiPattern（建议写入 checklist）**

- 多个 LS Parser 类共用「一个通用基类 + 分支」糊弄多项 checklist。
- 单条 checklist 覆盖「全部格式/全部 parser」。
- 仅完成 registry/分派即视为 implementation 完成。

## 禁止（主干）

改业务源码；v2 `workCard` / `developmentStages` 字段名；未写切分策略或未选 A/B 就 pass；同时混用附录 A 与 B 的互斥规则（primary 只能一个）。