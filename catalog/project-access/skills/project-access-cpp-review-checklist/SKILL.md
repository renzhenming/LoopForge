# ProjectAccess 独立评审（review）

1. 读 **`requirement.md`、`architecture.md`、`implementation.md`** 与本轮 **git diff**；不以报告代替读代码。
2. 逐条核对 AC 与架构落点；LandStar 对齐项标偏离级别（P0/P1/P2）与证据。
3. 查：Pimpl、入参传递、最小暴露、表/Repository 边界、ABI/CMake 增量安全。
4. 结论非通过或存在 **未解决 P0/P1** 时：不得建议进入 test/MR；如实写阻塞项。
5. 产出 **`review.md`**：结论段（通过/需修改）+ 必要发现列表；不重复粘贴全文需求。