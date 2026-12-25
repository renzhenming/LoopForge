# 【新】澄清 — ProjectAccess 迁移

**一个节点做完「考古 + 验收条 + 实现口径闭合」**。只改 `handoff.clarify`、`handoff.acceptance`（写在 clarify 段内）与根级 `complexity`。产物 **`clarify.md`**。规程：**`pa-new-handbook`**、**`project-access-migration-parity`**。

澄清与 **plan 同等严格**：实现口径在 clarify 闭合，减少 plan 因「触点未闭合 / 影响实现的 INCONCLUSIVE」反复打回；真无法闭合则在 clarify **human**。

## 交卷自检

| # | 项 |
|---|-----|
| 1 | `schemaVersion=3`；`complexity` ∈ M,L |
| 2 | `clarify.md` 存在，且含 **`## 调用链`**、**`## 对齐表`**、**`## 实现口径闭合`** |
| 3 | `clarify.entrypoints[]` 非空：LandStar 入口须 **path:line**；PA 若**尚无**现成入口（绿地），须写明 `greenfield` + LandStar 参照 path，不得空白 |
| 4 | `clarify.acceptance[]` 至少 1 条：含 `id`、`statement`（可测）、`priority`；**彼此无矛盾**（如保存格式/后缀/副作用边界一致） |
| 5 | **并列 LandStar Parser / 多格式导入**（广栈，与 plan 主型 B 同类）：`clarify.md` 对齐表列出 **每个** Parser/格式的 **LandStar path**；PA 侧分派/注册/Importer 触点闭合；缺一 → **human** 或补齐后再 pass |
| 6 | 每条 acceptance 至少一条可追溯证据（LandStar 或 PA **path:line**）；闭不上 → **human**，不得 pass |
| 7 | **`resolvedDecisions[]`**：凡影响实现的口径（保存后缀是否统一 CXL、CSV 字段契约、模型不可表达字段、失败/副作用边界、与 parity 是否偏离）须 **R-xx + 结论 + 证据**；不得留待 plan 猜 |
| 8 | **`openQuestions[]`** 仅允许 **不改变实现口径** 的项（如金样例文件来源、运维环境）；标 `INCONCLUSIVE` 且 **会影响实现** 的项 → 必须先写入 `resolvedDecisions` 或 **submit_gate human** |
| 9 | 写入 `handoff.clarify.recommendedSlicing.primary`（A/B/C/D）；主型 **B** 时 `units[]` 列全并列 unit |
| 10 | 未改业务仓；无 plan/build 内容（不写 checklist/stages） |

## `clarify.md` 必填结构

1. **结论**（范围 / 保持项 / 复杂度理由）  
2. **调用链**（LandStar 主路径 M≥5 / L≥8 步，带 path:line）  
3. **对齐表**（对齐项 | LandStar 行为摘要 | PA 现状 | 证据 path）  
4. **实现口径闭合**（对应 `resolvedDecisions` 摘要；与 AC 一致）  
5. **开放问题**（仅非阻塞项）

## 怎么做（顺序）

1. 读需求；检索知识库（有出处）；不可用则记明，勿编造。  
2. LandStar 跟读 + PA 现状（`rg`/Read），差距写入对齐表。  
3. 从 parity 与需求写出 **`acceptance[]`**（可测、可验收，不写施工步骤）。  
4. 逐项闭合 **实现口径** → `resolvedDecisions`；无法闭合则 **human**。  
5. 判断 **recommendedSlicing**（多 Parser/多格式 → 倾向 **B**）。  
6. 合并写回 `handoff.clarify` 与 `clarify.md`。

## 与 plan 的衔接（plan 将检查）

- plan 自检 #6/#8 与 clarify #6/#7/#8 **同标准**；clarify 已 pass 仍缺闭合项时 plan **rework(clarify)**（见 handbook），不在 plan 内补决策。  
- plan 负责 checklist/stages；clarify **不负责**分摊四段，但须提供 `recommendedSlicing` 供 plan 沿用或细化。

## 禁止

写实现代码或 checklist；**pass 时禁止**遗留「影响实现的 INCONCLUSIVE」；编造 path；用「待方案阶段再定」逃避口径闭合（应 human 或写 `resolvedDecisions`）。