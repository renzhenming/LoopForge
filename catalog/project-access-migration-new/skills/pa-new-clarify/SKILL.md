# 【新】澄清 — ProjectAccess 迁移

**一个节点做完「考古 + 验收条 + 实现口径闭合」**。只改 `handoff.clarify`、`handoff.acceptance`（写在 clarify 段内）与根级 `complexity`。产物 **`clarify.md`**。规程：**`pa-new-handbook`**、**`project-access-migration-parity`**。

澄清与 **plan 同级严格**：实现口径在 clarify 闭合；无法闭合则 **human**。

## 交卷自检（主干）

| # | 项 |
|---|-----|
| 1 | `schemaVersion=3`；`complexity` ∈ M,L |
| 2 | `clarify.md` 存在，且含 **`## 调用链`**、**`## 对齐表`**、**`## 实现口径闭合`** |
| 3 | `clarify.entrypoints[]` 非空：LandStar 入口须 **path:line**；PA 若无现成入口（绿地）写明 `greenfield` + LandStar 参照 path |
| 4 | `clarify.acceptance[]` 至少 1 条：含 `id`、`statement`（可测）、`priority`；**彼此无矛盾** |
| 5 | 每条 acceptance 至少一条可追溯证据（LandStar 或 PA **path:line**）；闭不上 → **human** |
| 6 | **`resolvedDecisions[]`**：影响实现的口径须 **R-xx + 结论 + 证据**；不得留待 plan 猜 |
| 7 | **`openQuestions[]`** 仅允许不改变实现口径的项；影响实现的 INCONCLUSIVE → `resolvedDecisions` 或 **human** |
| 8 | `handoff.clarify.recommendedSlicing.primary` ∈ **A \| B**；`units[]` 与 primary 一致（见附录） |
| 9 | 另满足 **附录 A** 或 **附录 B** 的交卷追加项（与推荐 primary 一致） |
| 10 | 未改业务仓；无 plan/build 内容 |

## 切分推荐：A 与 B（二选一）

| 型 | 识别特征 |
|----|----------|
| **A 深栈** | 单能力、LandStar **一条主链**深、子模块/子报告/编排有顺序依赖 |
| **B 广栈** | ≥2 个**并列** Parser/格式/独立 LS 类，语义可分开验收 |

二者判定字数相当：既要看链深（A），也要数并列触点（B）。只选一种 primary。

## `clarify.md` 必填结构

1. **结论**（范围 / 保持项 / 复杂度 / **推荐 primary A 或 B**）  
2. **调用链**（LandStar 主路径 M≥5 / L≥8 步，带 path:line）  
3. **对齐表**（对齐项 | LandStar 行为摘要 | PA 现状 | 证据 path）  
4. **实现口径闭合**（`resolvedDecisions` 摘要；与 AC 一致）  
5. **开放问题**（仅非阻塞项）

## 怎么做（顺序）

1. 读需求；检索知识库（有出处）；不可用则记明。  
2. LandStar 跟读 + PA 现状，写入对齐表。  
3. 写出 **`acceptance[]`**（可测、可验收）。  
4. 闭合 **实现口径** → `resolvedDecisions`；无法闭合 → **human**。  
5. 判 **recommendedSlicing**：深链单能力 → **A**；并列多 Parser/格式 → **B**；写入 `units[]`（含义见附录）。  
6. 合并写回 `handoff.clarify` 与 `clarify.md`。

## 附录 A — 推荐 `primary=A` 时

**对齐表**：列出主链上**关键模块/子域**的 LandStar 触点（path:line）；PA 侧对应模块或 `greenfield` + 参照。

**`units[]`**：模块名、子报告名或链路阶段名（竖切单元）。

**`resolvedDecisions` 举例域**：错误语义、编排副作用边界、导出/存储契约、与 parity 偏离项。

**交卷追加自检**

| # | 项 |
|---|-----|
| A1 | 调用链覆盖主链关键模块，非仅入口类一行 |
| A2 | 对齐表按**模块/子域**分行，不要求「每文件格式」 |

## 附录 B — 推荐 `primary=B` 时

**对齐表**：**每个**并列 Parser/格式的 **LandStar path:line**；PA 分派/注册/Importer 触点闭合。

**`units[]`**：列全并列 unit（每格式或每 Parser 类）。

**`resolvedDecisions` 举例域**：保存后缀/CXL、CSV 字段契约、模型不可表达字段、失败边界。

**交卷追加自检**

| # | 项 |
|---|-----|
| B1 | 对齐表**每个** unit 有 LS path；缺 → **human** 或补齐 |
| B2 | `units[]` 与对齐表 unit 一一对应，无遗漏 |

## 与 plan 的衔接

- plan 对 `resolvedDecisions`、`recommendedSlicing`（主干 #6～#8）及 **附录 A1/A2 或 B1/B2**（clarify #9）与 plan 主干 #7～#9 同标准；clarify pass 仍缺项 → plan **rework(clarify)**。  
- clarify 提供 `recommendedSlicing`；plan 写 checklist/stages，不负责替 clarify 补决策。

## 禁止

写实现代码或 checklist；pass 时遗留影响实现的 INCONCLUSIVE；编造 path；primary 写 C/D（本 SOP 未开放）。