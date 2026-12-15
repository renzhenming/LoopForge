# ProjectAccess 测试与验收（test）

1. 读 AC 与 traceability（requirement/architecture/review）；每条 AC 状态：**passed | failed | blocked | deferred**。
2. **passed** 须有可对对付证据（命令输出、单测名、静态核对记录）；deferred/blocked 须写原因与后续命令，**不得计入通过率冒充全绿**。
3. 能执行的测试在本节点跑；仅 macOS/真机可做的列入环境限制并给命令。
4. 与 LandStar 行为对齐项：能静态验收的静态做；需双端对比的写进限制项，不默认 pass。
5. 产出 **`test-report.md`**：首行 **`结论：通过`** 或 **`结论：不通过`**；末行或与旧链一致的 PASS/FAIL 约定。