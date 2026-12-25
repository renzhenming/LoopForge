# 【新】审阅 — ProjectAccess 迁移

在 **代码已完工**（`build.status=done`）后、**推送前**做只读评审。只改 `handoff.review`；产物 **`review.md`**。**禁止** push、禁止改业务代码（阻塞项打回 hardening）。

规程：**`pa-new-handbook`**、**`pa-new-landstar`**、parity/C++ rules。

## 切分主型（只读）

同 build：读 `handoff.plan.slicing` 或 `plan.md`；**A \| B** 二选一，决定下方附录。

## 交卷自检（主干）

| # | 项 |
|---|-----|
| 1 | `review.md` 存在：结论、`blocking` / `advisory` 分项 |
| 2 | `build.status=done` 且 `checklistResults` 已全覆盖 |
| 3 | 对照 `plan.checklist` + `change.md`：每条 pass 抽检 refs 可达 |
| 4 | LandStar 主链与 `pa-new-landstar` 一致；有 gap 列入 blocking |
| 5 | **`review.verdict`** = `pass` 才可本节点 pass；blocking 非空 → **rework(hardening)** |
| 6 | 未执行 git push |
| 7 | 若 checklist 为 **skipped** 且属 AC **主路径** → **blocking** 或 **rework(hardening)**，不得 advisory 后 pass |
| 8 | 另满足 **附录 A** 或 **附录 B** 的交卷追加项（与 primary 一致） |

## 怎么做

1. Read handoff、`plan.md` 切分策略、`change.md`、关键 diff（工作分支）。
2. 按 rules 扫：Pimpl、公开面、util-first、git 范围。
3. 按 primary 执行附录抽检；写 `handoff.review`：`verdict`、`blocking[]`、`advisory[]`、`sampledChecklistIds[]`。
4. blocking 则打回；无 blocking 则 `verdict=pass`。

## 附录 A — `primary=A`

| # | 项 |
|---|-----|
| A1 | 抽检 **主链** checklist（含 core-flow 段 id）及 LandStar 逐步对照 |
| A2 | 每个 `sliceUnit` 至少抽检一条实现类 checklist；不得仅审外壳/空编排即 pass |
| A3 | `sampledChecklistIds[]` 须含主链相关 id |

**禁止（A）**

- 子模块语义 gap 仅修编译错误即 pass。
- 忽略 plan 中标为主链的 checklist 的 refs 空洞。

## 附录 B — `primary=B`

| # | 项 |
|---|-----|
| B1 | 抽检**每个**带 `landstarHint` 的 checklist（或每个 `sliceUnit`） |
| B2 | 不得仅审 registry/分派即 pass |
| B3 | `sampledChecklistIds[]` 须含全部并列 parser/格式类 checklist id |

**禁止（B）**

- 忽略并列 parser 语义 gap，仅修读码 bug 即 pass。
- 对未抽检的 unit 默认视为通过。

## 禁止（主干）

替 build 写代码；`review.verdict` 非 pass 仍让 ship 推。