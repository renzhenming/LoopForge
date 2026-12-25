# 【新】PA 迁移手册

适用 workflow：**`project-access-migration-new`**（四节点，无 script 关卡）。

## 卷宗

1. 交卷前 Read 工作区根 **`handoff.json`**，**合并写回**；只改本节点段（`clarify` / `plan` / `build`）。
2. **`schemaVersion` 必须为 3**。禁止 `discover`/`spec`/`design` 等 v2 段名（除非只读历史 Run 迁移，新 Run 勿写）。
3. 禁止字段：`slice`、`deliveryPlan`、`waves`、`implementSegment`、`acLedger`、`check`、`workCard`（v2 工卡 DSL）。

## 仓库

- LandStar8、main、SSD：**只读**（ship 按需写 KB）。
- PA 改动只在 **`main/…`**；禁止本机绝对路径。

## 交卷

- 按绑定 **【新】skill 自检表** 通过后 `submit_gate_result(pass)`。
- **不要**运行 `run_pa_gate.py` / `gate_*.py`；不要因无脚本交 human。

## 澄清与方案（同级严格）

- **clarify** 与 **plan** 共用同一闭合标准：影响实现的口径须在澄清阶段 **`resolvedDecisions`** 闭合，或 **human**；不得把 INCONCLUSIVE 留给 plan 挡枪。
- **切分主型**仅 **A 深栈 / B 广栈**（见 `pa-new-plan`）；交卷时只启用与 `primary` 一致的附录自检，不得按 B 规则审 A 需求。
- **plan** → **clarify**（`rejectTo: clarify`）仅用于 clarify **违反**上述闭合或 evidence 不足（历史 Run / 漏项）；正常应 **clarify 一次闭合、plan 一次过**。
- **review** → **hardening**（`rejectTo: hardening`）：blocking 须回实现收尾修。
- 其他阻塞用 **human**。

## 审阅

- **`handoff.review`** 由 **review** 节点写入；**ship** 仅在 `review.verdict=pass` 时推送。

## 机读

仅 **ship** 的 **`mr-pushed`**。