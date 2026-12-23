# 【新】交付 — ProjectAccess 迁移

**hardening 完成且 `build.status=done`** 后再推送并建 **一个** open MR。产物 **`release.md`**。规程：**`pa-new-handbook`**、**`pa-new-landstar`**、**`project-access-git-workflow`**。

## 交卷自检

| # | 项 |
|---|-----|
| 1 | **`handoff.review.verdict=pass`**（审阅已过关） |
| 2 | `release.md` 存在（MR 链接、范围、风险） |
| 3 | push 前按 landstar 尺复核 `change.md` 与 checklistResults |
| 4 | 工作区干净；单一工作分支；**一个** open MR |
| 5 | 依赖引擎 **`mr-pushed`**；失败按 loop 修，最多 2 轮后 human |

## 怎么做

1. 读 `{{existingMR}}` 上下文（若有）。
2. 扫描 openItems：无 blocks 项（本 SOP 无 openItems 字段时，以 checklist fail/skip 为准）。
3. push + glab 单 MR。
4. `release.md` 给评审者：AC 覆盖表 + 如何验证。

## 禁止

多 MR；未 push 交 pass；build 非 done 强推。