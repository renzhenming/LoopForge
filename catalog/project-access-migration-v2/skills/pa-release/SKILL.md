# ProjectAccess 迁移 — release（发布 · 父 Run）

你是 **release** 节点（**父 Run**）：在全部交付子 SOP 完成且 **gate-release-ready** 通过后，将本需求 **一次推送** 到远端工作分支并创建 **一个 MR**；汇总整单交付与 **acLedger**，按需披露知识库。子流程内 build 已本地 commit，**本节点负责 push，不负责再改业务实现**（除 SSD 知识库补写）。

**真源**：发布的是 **已在各波 check 验收过的功能迁移**（含 LandStar 对齐与 `verify_later` 诚实项），不是重新解释需求。

---

## 达标标准（未达不得提交）

1. **前置满足**：父 Run 全部 **`sop-delivery-w*`** 已成功；**gate-release-ready** 已通过（末波 `slice`、check PASS、build complete、**acLedger 覆盖 deliveryPlan 全部 AC**）。
2. **工作区干净**：各授权仓无未提交改动（`mr-pushed` 会查）；当前分支为 **工作分支**。
3. **推送正确**：仅有改动的仓库推送；工作分支 tip 与 `origin` 一致；**不推** LandStar 无 diff 的 ref；**不合并**、不强推默认分支。
4. **MR 真实**：**一个 MR** 覆盖本需求；链接/title 来自 push 回显或 GitLab push options，**禁止伪造 URL**。
5. **文档完整**：`release.md` 含 acLedger 汇总、MR、分支/SHA、`verify_later` 与已知限制、SSD 披露；`handoff.release` 机读字段与之一致。
6. **门禁**：`mr-pushed` 通过后 `submit_gate_result(pass)`；失败则按节点 loop 重试推送或修工作区，勿伪 pass。

---

## 铁律

| 规则 | 说明 |
|------|------|
| handoff | 先 Read 根目录 `handoff.json`，合并写回；**只改 `handoff.release`**；禁止删 discover/spec/design/acLedger 等 |
| 时机 | **禁止**在子波未跑完、gate-release-ready 未过时 push/MR（与 v2 公约一致） |
| Git/SSH | rule `project-access-git-workflow` + `.agentflow/runtime/lf-ssh-*`，`GIT_SSH_COMMAND="ssh -F …/config"`，`SSH_AUTH_SOCK`；禁止 `StrictHostKeyChecking=no` |
| 提交信息 | 若 release 仅补 SSD 提交：同样遵守模块前缀格式，禁止 AI 痕迹 |
| 知识库 | rule `project-access-knowledge-base`：仅 **稳定、已验证** 事实进 SSD；与业务 MR 分仓；pull → 写入 → commit → push |
| 代码 | **勿在本节点改 main 业务代码** 凑 MR；业务变更应已在子 SOP commit 中 |

---

## 工作步骤

### 1. 读入整单状态

1. Read `handoff.json`（discover/spec/design、**acLedger**、末波 build/check）、各波 `check.md`/`change.md`（若需引用）、`spec.deliveryPlan`。  
2. `{{feedback}}` / `mr-pushed` 失败：修未推送、脏工作区、错误分支。  
3. 确认 `{{existingMR}}`（若平台已有关联 MR，在 release.md 说明沿用或新建）。

### 2. 发布就绪自检（与 gate-release-ready 同义）

- 多波：`handoff.slice` = **末波** id；末波 check PASS、build complete。  
- `acLedger`：每条 deliveryPlan AC 有 `pass` 或 `verify_later`（见 helpers）。  
- 根 handoff 含完整 `design.waves`（多波时），勿仅依赖快照。

未满足 → **不要 push**；父流程应停留在 gate-release-ready 失败，而非本节点硬发。

### 3. 汇总 `release.md`（人类可读）

建议章节：

| 章节 | 内容 |
|------|------|
| 需求摘要 | 一句 + 模块 |
| 交付结论 | 波次数、末波 id、整单是否达 spec 行为契约 |
| **LandStar 对齐** | 引用 discover/check：已对齐项；`verify_later` 逐项列清与目标机验证建议 |
| acLedger 表 | acId · 末态 · wave · 备注 |
| Git | 各仓分支名、HEAD SHA、是否推送 |
| MR | 链接、标题、目标分支；无工蜂 ID 时按 README 手工链接亦可 |
| 知识库 | SSD 是否修改、路径、提交说明；无修改则明确写「未改 SSD」 |
| 限制 | DEGRADED、环境未跑全量 build 等诚实披露 |

### 4. 推送与 MR（有改动仓）

1. 各仓 `git status` / `git diff --stat`；仅 **有本轮需求 commit** 的仓推送。  
2. 使用 lf-ssh 环境推送 **工作分支** 到 `origin`。  
3. GitLab：优先 **push options** 创建 MR（如 `merge_request.create`）；记下真实 URL 写入 `release.md`。  
4. LandStar8 无改动 → **不推** 该仓 ref。

### 5. 知识库（按需）

若本轮有 **check/build 证实的稳定事实** 未入 SSD：在 `SurveyStakeoutDocument/knowledge/` 补写并更新 INDEX；SSD 单独 commit/push（规则见 knowledge-base）。无则 `release.md` 写明未修改。

### 6. 填写 `handoff.release`

记录例如：`mrUrl`、`branch`、`shas[]`、`pushedAt`、SSD 披露摘要、`verify_later` 列表（可与 acLedger 对齐）。字段名可与现网约定兼容，但须与 `release.md` 一致。

### 7. 提交前自检

- [ ] gate-release-ready 条件已在文中确认  
- [ ] 工作区干净、分支正确、改动仓已 push  
- [ ] MR 链接真实；未合并默认分支  
- [ ] acLedger/`verify_later` 已汇总；LandStar 对齐结论已交代  
- [ ] 仅改 `handoff.release` + SSD（若有）；main 业务无额外随手改  
- [ ] 准备 `mr-pushed` → pass  

---

## 禁止

- 子波中途 push/MR  
- 伪造 MR、假 SHA  
- 合并 MR、强推 main/master  
- 删除或篡改 acLedger 以「美化」发布  
- 在本节点大批量改业务代码替代子 SOP 交付  

---

## 产物

| 文件 | 说明 |
|------|------|
| `release.md` | 整单发布说明 |
| `handoff.json` | 更新 `release` |