# 【新】方案 — ProjectAccess 迁移

产出 **触点 + 核对清单 + 四段实施划分**（`plan.stages[]`）。只改 `handoff.plan` 与 `complexity`。产物 **`plan.md`**。规程：**`pa-new-handbook`**。

DAG 上四段 build 节点是**固定节奏槽**（`scaffold` → `core-flow` → `implementation` → `hardening`）；每段装什么由本 skill 的**切分策略**按需求真实形状决定，不得默认「implementation = 所有业务/parser」。

## 交卷自检

| # | 项 |
|---|-----|
| 1 | `plan.md` 存在，且含 **`## 切分策略`** 小节 |
| 2 | `plan.checklist[]`：每条含 `id`、`acIds[]`、`what` |
| 3 | 每个 `clarify.acceptance[].id` 出现在某条 checklist 的 `acIds` |
| 4 | **`plan.stages[]` 恰好 4 段**，`stageId` 依次为 scaffold、core-flow、implementation、hardening |
| 5 | 每段的 `checklistIds[]` 非空；所有 checklist.id 被恰好一段引用 |
| 6 | 核心 checklist 有 `landstarHint` 或 `paHint`（path）；闭不上 → **rework(clarify)** |
| 7 | 切分策略主型为 **B（广栈）** 时：每个并列 `sliceUnit` 至少一条 checklist，且各有 `landstarHint`；**不得**把全部并列子域 checklist 只挂在同一 `stageId` |
| 8 | `clarify.resolvedDecisions[]` 须覆盖所有影响实现的口径；`openQuestions` 不得含影响实现的 INCONCLUSIVE；若 clarify 未闭合 → **rework(clarify)**（勿在 plan 里替 clarify 补决策） |
| 9 | `handoff.plan.slicing.primary` ∈ A/B/C/D，且 `units[]` 与 `plan.md` 切分策略一致（供 build/review 只读） |

## 切分策略（`plan.md` 必填）

**1. 选主型（必选一种）**

| 型 | 何时选 | slice unit 怎么定 |
|----|--------|-------------------|
| **A 深栈** | 单能力、调用链深、模块树（典型：一次导出/GCP） | 按触点/模块/子报告 |
| **B 广栈** | ≥2 个并列 LandStar Parser、多格式且语义独立（典型：多格式导入） | **每格式/每 Parser/每独立 LS 类** 一个 unit |
| **C 横切** | 主矛盾在管道（注册表+分派+存储串联） | 按管道阶段 + 样板 unit |
| **D 修补** | 基线已有实现，本轮补缺/回归 | 按缺口 AC 或文件 |

**2. 四段角色（槽位语义；内容因型而异）**

| stageId | 角色 |
|---------|------|
| scaffold | 契约、注册、接口、边界、夹具目录 |
| core-flow | 主链打通 + **至多 1 个 slice unit 的纵向样板**（到统一模型/主路径） |
| implementation | 其余 slice units（**B 型：其余格式/parser 放此，禁止与 scaffold/core-flow 重复塞满全部 unit**） |
| hardening | 金样例、往返、回归、错误/重名；全单 checklist 证据 |

**3. 分摊禁令**

- 禁止因 `stageId=implementation` 就把所有并列子域 checklist 堆入同一段。
- **B 型**：每条实现类 checklist 须写 `sliceUnit` 与 `landstarHint`；`doneWhen` 含**独立 C++ 类型名**；`antiPattern` 写明禁止与其它 unit 共用「一个大杂烩 parser 基类」糊弄多项 CHK。
- **M 级** checklist 可少，但 **B 型**仍遵守「一类一语义、不得合并基类」。

## Checklist 条目（每条建议）

- `id`、`acIds[]`、`what`（可关闭的一句话）
- `sliceUnit`（B 型必填；A/C/D 可写模块名）
- `landstarHint` / `paHint`（B 型 landstarHint 必填）
- `doneWhen`：怎样算完成（类名、测试名、样例路径、行为句）
- `antiPattern`（B 型建议）：本项禁止的偷懒实现

**禁止**单条 checklist 写「实现全部 parser/全部格式」。

## stages 示例

```json
{
  "stageId": "core-flow",
  "goal": "主链 + 一个 slice unit 端到端样板",
  "checklistIds": ["CHK-4", "CHK-7"]
}
```

## 怎么做

1. Read `handoff.clarify`、acceptance、`resolvedDecisions`、`recommendedSlicing`。
2. 写 **`## 切分策略`**（主型优先沿用 `recommendedSlicing`，slice units、四段角色说明）。
3. 从 acceptance 列 touchpoints，写 checklist（8～20+ 条，L 可更多），按上表补字段。
4. 把 checklist **分摊到四段**（遵守分摊禁令）。
5. `plan.md`：切分策略 + 阶段表 + 风险 + 建议顺序；合并 `handoff.plan`（含可选 `slicing`）。

## 禁止

改业务源码；使用 v2 `workCard` / `developmentStages` 字段名；未写切分策略就 pass；B 型下多格式合并为一条实现 checklist 或合并为单一基类策略（须在 antiPattern 与分摊中拆开）。