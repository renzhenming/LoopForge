# ProjectAccess 迁移考古（LandStar → PA）

1. **LandStar8/main 只读**；禁止改 PA 业务代码（probe 节点可写 `dependency-check.md`）。
2. 弄清：入口、调用链、数据副作用、业务规则、能力差距；证据用 **file:line** 或可追溯引用。
3. **depsVerdict**：`PASS` | `INCONCLUSIVE` | `DEGRADED` | `BLOCKED`（仅无法抽象时 BLOCKED；可接口+占位则 DEGRADED）。
4. 给出 ProjectAccess **落点方向**（模块/层次），不写完整实现。
5. 产出按节点约定：`legacy-analysis.md` 和/或 `dependency-check.md`；旧链 JSON 追溯文件若 workflow 要求则一并维护。

## 知识库（读；probe 可写）

1. `./SurveyStakeoutDocument`：`git pull --ff-only`，读 `knowledge/INDEX.md` 与相关领域文档；在报告中列出引用。
2. probe：仅把**本轮实测**的稳定事实写入 `knowledge/domains/` 并更新 INDEX（见 `project-access-knowledge-base` skill）。