# 【新】LandStar 对照尺

供 **【新】实现**、**【新】交付** 使用（与 v2 `pa-landstar-alignment` 同精神，更短）。

## 对照顺序

1. `plan.checklist` 中带 `landstarHint` 的项：先 Read LandStar **path:line**，再改 PA。
2. `change.md` 每条核对结果写：**LS 行为摘要** → **PA 实现位置** → **证据 refs**。
3. ship push 前：无未解决的「未对齐」；`build.checklistResults` 无 `fail`（`skipped` 须在 `release.md` 说明且非 blocks）。

## 路径

- LandStar 只写磁盘存在的 **`LandStar8/…`**。
- PA 只写 **`main/…`** 源文件路径。

## 禁止

无 path 声称「已对齐」；未读 LS 就编行为。