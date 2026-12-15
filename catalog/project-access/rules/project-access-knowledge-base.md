# 项目知识库

**铁律：** 稳定知识写入独立仓 `SurveyStakeoutDocument`（路径 `./SurveyStakeoutDocument`），不写回 LandStar8/main。`main/.agents/docs/knowledge/` 已废弃。

1. 结构：`knowledge/INDEX.md` + `knowledge/domains/`；进入节点先同步远端（见下 **SSD Git**），失败则记「知识库不可用」继续，禁止假装已读。
2. **SSD Git（与 main GitLab 相同，禁止裸 `git pull`/`push`）**：
   - 在 `.agentflow/runtime/lf-ssh-*/` 取平台目录（含 `config`、`known_hosts`、`agent`）。无目录时须先经平台完成一次 **SSH 仓库**检出/推送（注入 lf-ssh），再手搓 git。
   - **须与引擎一致**（Docker 下仅 `ssh -F` 常会失败）：在子 shell 执行下列变量后再 `git -C ./SurveyStakeoutDocument pull --ff-only`（或 `push`）；勿改 `remote.origin.url`；勿 `StrictHostKeyChecking=no`。
   ```bash
   LFSSH=$(ls -d .agentflow/runtime/lf-ssh-* 2>/dev/null | head -1)
   KB='git@github.com:renzhenming/SurveyStakeoutDocument.git'
   GITHUB_ALIAS=$(awk '/Match originalhost/{h=$3} /HostName github.com/{if(h){print h; exit}}' "$LFSSH/config")
   export GIT_SSH_COMMAND="cd \"${LFSSH}\" && exec ssh -F ./config"
   export SSH_AUTH_SOCK="${LFSSH}/agent"
   export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
   export GIT_CONFIG_COUNT=1
   export GIT_CONFIG_KEY_0="url.git@${GITHUB_ALIAS}:renzhenming/SurveyStakeoutDocument.git.insteadOf"
   export GIT_CONFIG_VALUE_0="${KB}"
   git -C ./SurveyStakeoutDocument pull --ff-only
   ```
   - 知识库 `cloneUrl` 为 `git@github.com:…` 时走 **lf-ssh**（非 HTTPS）；须在「个人配置 → Git SSH 密钥」为该 **仓库 URL** 配部署密钥（见迁移 047）。内网 GitLab 主机从 `config` 里 `HostName` 非 `github.com` 的 `Match` 块取别名，同样写 `url.git@<alias>:<path>.insteadOf`。
   - 子 shell 若已继承平台注入的 `GIT_CONFIG_KEY_*`（`url.*.insteadOf`），可只设 `GIT_SSH_COMMAND`/`SSH_AUTH_SOCK`；否则用上式补全 `insteadOf`。
3. 先读索引与命中领域文档，复用须注明来源。
4. 只记已验证事实：路径、类/函数、调用链、配置、迁移映射与验证方式；不写需求编号、猜测与密钥。
5. 写法：结论 + 证据（文件:行）+ 适用范围；不确定标待核验及核验方法。单文件过长则拆分并更新索引。
6. 同一运行由最后写知识库的节点统一提交；冲突时 rebase/协调，禁止强推 main。