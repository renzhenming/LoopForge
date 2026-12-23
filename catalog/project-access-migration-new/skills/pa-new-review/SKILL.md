# 【新】审阅 — ProjectAccess 迁移

在 **代码已完工**（`build.status=done`）后、**推送前**做只读评审。只改 `handoff.review`；产物 **`review.md`**。**禁止** push、禁止改业务代码（阻塞项打回 hardening）。

规程：**`pa-new-handbook`**、**`pa-new-landstar`**、parity/C++ rules。

## 交卷自检

| # | 项 |
|---|-----|
| 1 | `review.md` 存在：结论、`blocking` / `advisory` 分项 |
| 2 | `build.status=done` 且 `checklistResults` 已全覆盖 |
| 3 | 对照 `plan.checklist` + `change.md`：每条 pass 抽检 refs 可达 |
| 4 | LandStar 主链与 `pa-new-landstar` 一致；有 gap 列入 blocking |
| 5 | **`review.verdict`** = `pass` 才可本节点 pass；blocking 非空 → **rework(hardening)**，不在本节点改码 |
| 6 | 未执行 git push |

## 怎么做

1. Read handoff、change.md、关键 diff（工作分支）。
2. 按 rules 扫：Pimpl、公开面、util-first、git 范围。
3. 写 `handoff.review`：`verdict`、`blocking[]`、`advisory[]`、`sampledChecklistIds[]`。
4. blocking 则交卷前打回；无 blocking 则 `verdict=pass`。

## 禁止

替 build 写代码；未 review 通过仍让 ship 推（ship 须读 `review.verdict=pass`）。