# ProjectAccess 迁移 SOP v2

简洁、单契约（`handoff.json`）、主流程 **v2-L** + 交付子 SOP。安装：

```bash
python3 scripts/apply-project-access-migration-v2.py
```

默认 **不会** 覆盖 Studio 里已改过的 **pa-* 角色模型**；若要强制写回脚本内 `AGENT_MODELS`：`PA_APPLY_RESET_AGENT_MODELS=1 python3 scripts/apply-project-access-migration-v2.py`。

`apply` 会将 `project-access` 项目默认 SOP 设为 **v2-L**，并删除已下线的 **`project-access-migration-v2-s`**（绑定该流程的需求改绑 v2-L）。

## 流程

| 流程 ID | 路径 |
|---------|------|
| `project-access-migration-v2-l` | discover → … → design → **prep→子 SOP×N**（plan 最多 N 波，见 `delivery_config.json`）→ **gate-release-ready** → release |
| `project-access-migration-v2-delivery-oneshot` | **子流程**：segment-entry → build → gate-build → check；每波一次子 Run |

产物：每阶段更新 `handoff.json` + 对应 `*.md`。已移除五份 `*-traceability.json` 与 `implement-gate`。

小单也用 v2-L：spec 写 **单波** `deliveryPlan`（`waves` 长度 1）即可；多余交付槽由 `prep-wave` 自动 skip。

`pa-release` 对齐旧链推送校验：仅门禁 **`mr-pushed`**（引擎注入 Git）；不挂 `mr-opened`，避免内网 GitLab 无工蜂 ID 时误停人工确认。MR 信息写入 `release.md`，skill 含 `lf-ssh` / GitLab push options。

**飞书通知（与旧 SOP 一致）**：非 workflow 节点，而是 SOP 设置里的 **通知 Bot**（`workflows.payload.notifications`）。`apply` 会为 v2-L 绑定本项目已启用的飞书 Bot（或环境变量 `PA_NOTIFICATION_BOT_ID`）：**Run 成功** → AI 完成汇报；**节点失败 / 待人工** → 标准提醒（引擎 `NodeReminderBindings`）。

知识库：`pa-discover`/`pa-design` 只读 `SurveyStakeoutDocument/knowledge/`；`pa-release` 写入并披露。规则 `project-access-knowledge-base` 已挂上述角色。**SSD 的 pull/push 与 main GitLab 相同**：`.agentflow/runtime/lf-ssh-*` + `GIT_SSH_COMMAND="ssh -F …/config"`。

**Rules 生效**：`catalog/project-access/rules/*.md` 写入 DB 时必须带 `projectId: project-access`，并由各 agent 的 `rules[]` 引用。

### handoff / complexity / infra

- **gate-spec**：M/L 必须 `deliveryPlan` + `slice`（至少 1 波）；禁止 `acs` 等在 JSON 根上。
- **complexity**：discover 按 skill 标 L/M；gate-discover 对「长链路 / 多 openQuestions / PDF·跨模块」等把 **M 误标** 会阻断。
- **infra: ready**：gate-design 要求 `files` 在磁盘上**已存在**；新建链用 `n/a`。

## 波次与子 SOP（v2.4 B2）

| 字段 / 产物 | 用途 |
|-------------|------|
| `handoff.slice` | 当前波次，如 `wave-1`；由 **prep-wave** 推进 |
| `handoff.spec.deliveryPlan.waves[]` | `id`、`acIds[]`、一句 `goal` |
| `handoff.design.waves[]` | 与 plan **同 id**；父 Run **一次定稿** |
| `handoff.implementSegment` | prep-wave 写入；子 **segment-entry** 读 skip/短路 |
| `handoff.build.acEvidence[]` | 本波 impl+core AC |
| `handoff.acLedger` | check 每波 PASS 追加；**gate-release-ready** 校验全单 |

详见 [`ARCHITECTURE-v2.4-child-sop.md`](ARCHITECTURE-v2.4-child-sop.md)。

### 扩展交付波次

1. 编辑 `catalog/project-access-migration-v2/delivery_config.json` → `maxDeliverySlots`。
2. `python3 scripts/apply-project-access-migration-v2.py`。

### 打回预算（子 SOP 内 gate-build / check → build）

| 发起节点 | rejectTo | maxReworks | 含义 |
|----------|----------|------------|------|
| gate-discover | discover | 3 | 考古关卡失败 |
| gate-spec | spec | 3 | 定型关卡失败 |
| gate-design | design | 3 | 设计关卡失败 |
| design | spec | 3 | 设计 agent 打回定型 |
| sop-delivery-w* | design | 2 | 子 SOP 整体失败（用尽 attempt 后） |
| **gate-build**（子） | **build** | **16** | acEvidence / 契约失败 |
| **check**（子） | **build** | **16** | 评审 REWORK |
| **gate-release-ready** | —（fail） | — | 末波/ledger 校验 |
| release | — | — | `mr-pushed` loop 最多 2 轮 |

`apply` 写入 DB 前会跑 `validate_pa_v2_workflow`。