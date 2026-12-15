# ProjectAccess 架构设计（architecture）

1. 只读仓库；读 `requirement.md`、`legacy-analysis.md`、`dependency-check.md` 与 SSD 知识库引用。
2. 产出 **`architecture.md`**；每条 AC 有落点（文件/符号/层次）；`infra: missing` 须先 human 或 spike，不得带病下发。
3. **DEGRADED**：缺依赖时写清抽象接口、占位行为、`TODO(dep-*)` 替换点；不得把占位写成已完成能力。
4. 签名级设计即可：禁止粘贴长实现；改前 **Read** 落点文件确认符号存在。
5. 若 workflow 要求 **ARCH-TRACEABILITY / ARCH-SIGNATURE-CHECK** JSON，与 architecture.md 一致、可机读。
6. 不改业务代码。