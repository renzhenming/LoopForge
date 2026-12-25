# ProjectAccess 迁移 SOP — 设计方案

> 正式 workflow：**`project-access-migration-new`**（`apply` 为 project-access 默认 SOP）。v2 staged 已退役。

## 1. 设计目标（什么叫「最佳」）

在 LoopForge 里，一条能长期跑的迁移 SOP 应同时满足：

| 原则 | 含义 |
|------|------|
| **人读得懂** | 一张流程图、四个角色、一页 handoff 说明，新人 10 分钟能复述 |
| **机读少而准** | 只有 **交付关**（`mr-pushed`）由引擎执行；中间不靠脚本墙 |
| **契约硬、语义软** | JSON 字段闭合、产物齐全由 **自检清单** 保证；设计好坏由 agent + 抽检 |
| **可对比** | 与 v2 用同一批需求 A/B，用 **漏斗指标** 定留哪套 |

本方案 **刻意不做**：discover/spec/design 三角重复、巨型 `workCard` DSL、Run 期 `gate_*.py`。

## 2. 流程：五 **阶段**，八 **DAG 节点**

**澄清 → 方案 → 分段实现 → 审阅 → 交付**。实现仍四段 DAG；**审阅**在 push 前独立节点（只读、可打回 hardening）。

```mermaid
flowchart LR
  C[澄清] --> P[方案]
  P --> SC[scaffold]
  SC --> CF[core-flow]
  CF --> IM[implementation]
  IM --> HD[hardening]
  HD --> R[审阅]
  R --> S[交付]
  P -. rework .-> C
  R -. rework .-> HD
```

| 阶段（5） | DAG 节点 | Agent | 产物 |
|-----------|----------|-------|------|
| 澄清 | `clarify` | `pa-new-clarify` | `clarify.md` |
| 方案 | `plan` | `pa-new-plan` | `plan.md` |
| 实现 | `scaffold`～`hardening` | `pa-new-build`（×4） | `change.md` |
| 审阅 | `review` | `pa-new-review` | `review.md` |
| 交付 | `ship` | `pa-new-ship` | `release.md` |

**唯一机读**：`ship` 节点 `mr-pushed`（与 v2 相同脚本，借用 `v2/gates/mr_pushed_gate.sh`）。

## 3. 与 v2 对照

| 维度 | v2-staged（旧） | 【新】new |
|------|-----------------|-----------|
| DAG 节点 | 8 | **8**（+review，无 script gate） |
| 对人阶段 | 8 步 | **5 阶段**（含审阅） |
| handoff | `schemaVersion=2`，discover/spec/design/build 多段 | **`schemaVersion=3`**，`clarify/plan/build` 三段 |
| 工卡 | `workCard.assertions` + 四 `developmentStages` | **`plan.checklist[]` + `plan.stages[]`**（按段分配 checklist id） |
| 阶段交付 | 四 build 节点 + design.developmentStages | **四 build 节点 + plan.stages**（无 workCard DSL） |
| 打回 | design→spec | **plan→clarify** |
| Rules | core + sop-runtime + landstar 等 | **`pa-new-handbook` + `pa-new-landstar`**（两页） |
| 默认 SOP | 是 | **否**（对比后再切换） |

### 从 v2 **保留** 的实质

- 一需求一 Run、一工作分支、一 MR；Git 纪律（`project-access-git-workflow`）。
- LandStar 只读、PA 落点 `main/…`；parity / public-engineering 等 **实现期** rules。
- `complexity` M/L；禁止 legacy 字段（`slice`、`waves`、`acLedger` 等）。
- release 仅 `mr-pushed`，无一堆 script gate。

### 从 v2 **去掉** 的实质

- 把「考古 + AC」拆成两个 DAG 节点（合并进 **澄清**）。
- 把 design/spec/discover **卷宗段** 收成 clarify/plan；实现仍 **四段 DAG**，但阶段定义在 **`plan.stages`** 而非 design.developmentStages。
- `gates/*.py` 与 Run 期 JSON 强校验（改为 skill 自检 + 日后可选 **单次 submit 校验**）。

## 4. 卷宗：`handoff.json`（v3）

见 [`handoff.schema.json`](handoff.schema.json)。口诀：

1. **`clarify`** — 入口、调用链摘要、开放问题、**验收条 `acceptance[]`**（下游唯一 AC 真源）。
2. **`plan`** — `touchpoints[]`、`checklist[]`、**`stages[]`**（每段 `stageId` + `checklistIds[]`）。
3. **`build`** — `currentStage`、`stageResults[]`（分段提交）；**仅 hardening** 后可 `status=done` 并写全单 `checklistResults[]`。

禁止整文件覆盖；合并写回。规程见 rule **`pa-new-handbook`**。

## 5. 角色与职责（全部【新】）

### 【新】澄清 · `pa-new-clarify`

- **做**：只读考古 LandStar + PA 差距；写出 **可测验收条**（不是长文 PRD）。
- **不做**：施工方案、改业务仓。
- **借 v2**：`pa-discovery` 的对齐清单思路、`pa-spec` 的 AC 结构（收敛为 `acceptance[]`）。

### 【新】方案 · `pa-new-plan`

- **做**：触点 + 核对清单（每条对应 AC）；复杂度仍写 `complexity`。
- **不做**：写实现代码。
- **打回**：清单依赖的入口/AC 站不住 → **`rework(clarify)`**（`rejectTo: clarify`）。
- **借 v2**：`pa-design` 的 touchpoints、landstar 路径闭合要求（收成 checklist 字段，无 workCard DSL）。

### 【新】实现 · `pa-new-build`（四 DAG 节点）

- **做**：当前节点 id = `plan.stages[].stageId` 之一；只完成本段 `checklistIds`；更新 `stageResults`；本 attempt **重生** `change.md`。
- **不做**：跨段实现；非 hardening 设 `build.status=done` 或写全单 checklistResults。
- **借 v2**：四段 id（scaffold / core-flow / implementation / hardening）与分段纪律；rules 同 v2 build。

### 【新】审阅 · `pa-new-review`

- **做**：`build.status=done` 后只读评审；写 `handoff.review` + `review.md`；blocking → **rework(hardening)**。
- **不做**：改代码、push。

### 【新】交付 · `pa-new-ship`

- **做**：`review.verdict=pass` 后 push、**一个** open MR；`release.md`。
- **借 v2**：`mr-pushed` 机读。

## 6. Skill / Rule 清单

| 类型 | ID | 显示名 |
|------|-----|--------|
| rule | `pa-new-handbook` | 【新】PA 迁移手册 |
| rule | `pa-new-landstar` | 【新】LandStar 对照尺 |
| skill | `pa-new-clarify` | 【新】澄清 |
| skill | `pa-new-plan` | 【新】方案 |
| skill | `pa-new-build` | 【新】实现 |
| skill | `pa-new-review` | 【新】审阅 |
| skill | `pa-new-ship` | 【新】交付 |

实现期另挂既有 `catalog/project-access/rules/*`（与 v2 build 同类子集），见 `apply` 脚本 `AGENT_RULES`。

## 7. 三道墙（推荐 enforcement，非 DAG 节点）

| 墙 | 位置 | 内容 | 本版谁来做 |
|----|------|------|------------|
| 进门 | 每节点交卷前 | 上游段存在、本节点 md 存在 | skill 自检 |
| 闭合 | plan / build 交卷 | 每个 `acId` 至少一条 checklist；build done 时 results 全覆盖 | skill 自检 |
| 出门 | ship | 干净树 + origin tip + 单 MR | **引擎 `mr-pushed`** |

对比实验稳定后，可把「进门/闭合」收到 **一个** submit-time 校验器（不必回到八个 gate 节点）。

## 8. A/B 对比方法

1. `python3 scripts/apply-project-access-migration-new.py`（不碰默认 workflow）。
2. 选 **同一需求** 或成对相似需求：一个 Run 用 v2-staged，一个用 **new**。
3. 记录：各节点 attempt 数、是否 human、是否到达 open MR、总 token/时长。
4. 连续 **5～10 对** 后再决定：留 new / 留 v2 / 混合（例如 new 流程 + v2 的 checklist 字段）。

## 9. 已知取舍（诚实边界）

- **M 级小需求**仍走四段 DAG（略重），换取与 L 同一套漏斗与 handoff；若对比后太冗，可为 complexity=M 增「快捷 workflow」变体（日后）。
- **无 Run 期 gate**：通过率初期可能低于「全脚本墙」，但 human 原因会更可读，便于补墙。
- **schemaVersion=3** 与 v2 不兼容：勿在同一 Run 混用。
- **四段切片**：DAG 上 `scaffold`～`hardening` 为固定节奏槽；**每段 checklist 内容由 plan 选主型 A 或 B**（见 **`pa-new-plan`**）。A/B 在 skill 中**附录平权**；历史曾草拟 C/D，未遇生产需求，**暂不写入** skill/schema，遇需求再扩 revision。

## 9.1 plan 切分策略（摘要）

| 型 | 典型需求 | core-flow / implementation 分工要点 |
|----|----------|-------------------------------------|
| A 深栈 | GCP 类导出竖井 | core-flow：**主调用链**关键模块；implementation：次级子域，禁止整树只塞一段 |
| B 广栈 | 多格式导入 | core-flow：**1 个** unit 样板；implementation：**其余** parser/格式 |

clarify / plan / build / review 均为 **主干通用 + 附录 A 或附录 B**（与 `handoff.*.slicing.primary` 一致）。

**澄清与方案同级严格**：影响实现的口径在 **clarify** 用 `resolvedDecisions` 闭合（见 `pa-new-clarify`）；plan 不再承接「悬空 INCONCLUSIVE」。

## 10. 目录与安装

```text
catalog/project-access-migration-new/
  DESIGN.md          ← 本文件
  README.md
  handoff.schema.json
  rules/pa-new-*.md
  skills/pa-new-*/SKILL.md

scripts/apply-project-access-migration-new.py
```

```bash
python3 scripts/apply-project-access-migration-new.py
# Studio：issue → 选 workflow project-access-migration-new → 新建 Run
```