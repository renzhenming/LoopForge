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
| 7 | 切分主型 **B**（`handoff.plan.slicing` 或 `plan.md` 切分策略）：须抽检**每个**带 `landstarHint` 的 checklist（或对应 `sliceUnit`）；不得仅审 registry/分派即 pass |
| 8 | 若某 checklist 在 `checklistResults` 为 **skipped** 且该项属 AC 主路径（往返、格式语义、CXL 回归等）：**blocking** 或 **rework(hardening)**，不得仅 advisory 后 pass |

## 怎么做

1. Read handoff、`plan.md` 切分策略、`change.md`、关键 diff（工作分支）。
2. 按 rules 扫：Pimpl、公开面、util-first、git 范围；B 型对照 LS path:line 与 PA 类/行为。
3. 写 `handoff.review`：`verdict`、`blocking[]`、`advisory[]`、`sampledChecklistIds[]`（B 型须含全部 parser 类 checklist id）。
4. blocking 则交卷前打回；无 blocking 则 `verdict=pass`。

## 禁止

替 build 写代码；未 review 通过仍让 ship 推（ship 须读 `review.verdict=pass`）；B 型下忽略并列 parser 语义 gap 仅修明显读码 bug 即 pass。