# Git 分支、提交与推送

**铁律：** 工作分支 `rzm/<需求号>-<时间戳>-<功能短语>`，从基线创建；不推默认分支。一 commit 一事；提交信息按格式，禁止 AI 痕迹。

**单节点交付：** 整单只用 **一条** 平台工作分支（通常带 `release` 或功能短语），build 在该分支 HEAD 上追加 commit；**禁止** `checkout -b …-wave1` / `gpx-wave2` 等波次/平行分支。build 不 push，release 一次推 MR。

1. 仅对 `git diff` 非空仓库建分支、推送、开 MR；LandStar 只读无改动则不推 ref。
2. 拆分：不同模块/测试/文档分 commit；单 commit 宜 ≤8 文件、≤400 行净改动。
3. 信息格式：`feat|fix|doc|refactor|test|chore:【模块】【功能】一句话描述`（≤50 字）。
4. 禁止描述中出现 AI/Agent/Codex 等字样及 Co-Authored-By 类尾注。
5. 实现节点只本地提交；推送与 MR 在 release 节点。SSH 用平台注入的 `lf-ssh-*` 与 `GIT_CONFIG_SYSTEM`，勿 `StrictHostKeyChecking=no`。
6. 推送前 `git status` 与 `git diff --stat` 自检。