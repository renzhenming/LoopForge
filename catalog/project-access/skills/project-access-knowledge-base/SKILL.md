# SurveyStakeoutDocument 知识库（读写分工）

1. 稳定知识只进 **`./SurveyStakeoutDocument/knowledge/`**；不写回 LandStar8/main；不用 `main/.agents/docs/knowledge/`。
2. **读**（先同步，与 main GitLab 相同 **lf-ssh**，禁止裸 `git pull`）：
   - `LFSSH=$(ls -d .agentflow/runtime/lf-ssh-* 2>/dev/null | head -1)`（工作区根；容器内多为 `/workspace/.agentflow/...`）
   - `export SSH_AUTH_SOCK="$LFSSH/agent"`，`export GIT_SSH_COMMAND="ssh -F $LFSSH/config"`
   - `git -C ./SurveyStakeoutDocument pull --ff-only`
   - 再读 `knowledge/INDEX.md` 与命中领域文档；失败则记「知识库不可用」+ 一句 stderr，禁止假装已读。
3. **写**：结论 + 证据（路径/行号）+ 适用范围；不写需求编号、猜测、密钥；过长则拆分并更 INDEX。
4. **提交**：同一 Run 由**最后一个写知识的节点**统一 commit；禁止强推 `main`；与代码 MR 分仓推送。
5. legacy/probe 可读可写（写）；architect/implement 以读为主；**deliver** 做披露与补写遗漏的稳定事实。