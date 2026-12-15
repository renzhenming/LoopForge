# ProjectAccess 迁移 v2 公约

1. **handoff.json**（schemaVersion=2）：各节点**先 Read 再合并写回**，只改本段；禁止覆写整文件、禁止删上游段（含 `spec.deliveryPlan`、`design.waves`）。快照 `.agentflow/inputs/*/handoff.json` 不可当写回来源。
2. **仓库**：LandStar8 只读；约定分支开发；禁止本机绝对路径。
3. **诚实**：环境项可 `verify_later`；`priority=core` 且 `verifyOwner=impl` 的业务 AC 不得伪造成完成。
4. **Cpp**：数据类 Pimpl；表访问走 Repository（见项目 rules）。
5. **波次**：M/L 必有 `deliveryPlan` + `slice`；`design.waves` 在父 Run 一次写齐；交付为 `prep-wave → sop-delivery →` 子流程 build/check；多余交付槽 **skip**（prep 与入口脚本写机读态）。子 SOP 内不得 rework→design/spec。整单一次 MR（父 release）。
6. **acLedger**：check 每波 PASS 追加 `{wave, acId, status}`；**prep 波 1** 清空 ledger 后重交付；prep 波 2+ 校验上一波 `check.wave` 与 ledger；`gate-release-ready` 查全单。
7. **openQuestions**：spec 用等长 `openQuestionDisposition`（≥5 条时 gate-spec 校验）。