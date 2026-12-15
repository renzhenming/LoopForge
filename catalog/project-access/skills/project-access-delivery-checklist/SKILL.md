# ProjectAccess 推送与交付（deliver / mr）

1. **review/test 结论通过**且无未解决 P0/P1 才推送、建 MR；有 DEGRADED 可发 MR但须如实写限制。
2. 读 **`mr-body.md`（mr 节点）** 与 **`delivery.md`**；汇总 MR 链接、分支、SHA、verify_later。
3. **Git / SSH**：子 shell 无注入时用 `.agentflow/runtime/lf-ssh-*` + `GIT_SSH_COMMAND="ssh -F ./config"`；禁止 `StrictHostKeyChecking=no`。
4. GitLab：**push options** 一次 `merge_request.create`（glab 不可用时的首选）；不伪造 MR 链接。
5. 仅推**有改动的仓库**工作分支；LandStar 无 diff 不推 ref；不合并、不强推默认分支。
6. **`delivery.md` 知识库披露**：SSD 是否修改；无则写明。有稳定事实补写 `SurveyStakeoutDocument/knowledge/` 并按 SSD 分支提交。