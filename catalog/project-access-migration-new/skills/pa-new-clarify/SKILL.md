# 【新】澄清 — ProjectAccess 迁移

**一个节点做完「考古 + 验收条」**。只改 `handoff.clarify`、`handoff.acceptance`（写在 clarify 段内）与根级 `complexity`。规程：**`pa-new-handbook`**。

## 交卷自检

| # | 项 |
|---|-----|
| 1 | `schemaVersion=3`；`complexity` ∈ M,L |
| 2 | `clarify.md` 存在 |
| 3 | `clarify.entrypoints[]` 非空（LandStar 或 PA 入口，带 path） |
| 4 | `clarify.acceptance[]` 至少 1 条：含 `id`、`statement`（可测）、`priority` |
| 5 | 短链或疑点：`openQuestions[]` 诚实列出 |
| 6 | 未改业务仓；无 plan/build 内容 |

## 怎么做（顺序）

1. 读需求；用运行时已挂载的 **LoopForge 个人知识库**（如飞书连接器）检索相关领域文档，引用须带出处；连接器不可用则记明继续，勿编造已读。
2. LandStar 跟读主路径（M≥5 / L≥8 步），记 **path:line**。
3. 看 PA 现状与差距（parity rule）。
4. 把「必须交付的行为」写成 **`acceptance[]`**，不用写施工步骤。
5. 写 `clarify.md`：结论、调用链、对齐表、开放问题。

## 禁止

写 AC 以外的实现方案；deps 不明时标 INCONCLUSIVE 而非 BLOCKED；编造路径。