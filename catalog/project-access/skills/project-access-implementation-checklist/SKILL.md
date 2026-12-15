# ProjectAccess 开发实现（implement）

1. 范围以 **`architecture.md`** 与 AC 为准；改每个文件前先 **Read**。
2. **仅本地 commit**；推送与 MR 在 **mr/deliver** 节点（勿 `git push`）。
3. 按模块/语义拆分 commit；信息格式见 `project-access-git-workflow` rule。
4. DEGRADED 按设计占位实现；禁止为通过 gate 伪造 AC 或隐藏 `verify_later`。
5. 产出 **`implementation.md`**（及 workflow 要求的 batch/traceability JSON）；`implemented` 与真实 diff 一致。
6. 容器内做不了 macOS 构建/测试：记入 `verify_later` 并给目标机命令，交给 test/review。
7. include 最小暴露、Pimpl、Repository 访问、Logger 等遵守已绑定的 project-access rules。