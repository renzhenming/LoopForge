# ProjectAccess 迁移 v2.4 — 子 SOP 架构设计

> **现状（catalog）**：仅 **v2-L** + **`delivery-oneshot` 子流程**；已下线 **`project-access-migration-v2-s`**（原单 Run + `gate-wave-next`）。
>
> **目标**：在 **不修改 LoopForge 引擎** 的前提下，用平台一等能力（**`type: sop` 子流程**、成功边、`rejectTo`、产物契约）重做「多波交付」，避免父流程里 **design 与 implement 混在同一条 DAG**、且减少把 **续波伪装成 gate 失败** 的心智负担。

---

## 1. 问题与原则

| 现状 (v2.3 L) | 平台更擅长 |
|---------------|------------|
| 父 workflow 从 discover 一路连到 release，中间 `gate-wave-next` 用 **exit 1 → rejectTo build** 切波 | **父 DAG 线性成功边**；阶段边界用 **子 Run succeeded/failed** 表达 |
| design / build / check 在同一 Run 时间线里交织 | **澄清阶段**（考古/定型/设计）与 **交付阶段**（实现/验收）分 Run 记录 |
| 续波与真 rework 共用 build 返工预算 | 子 SOP 内返工仅消耗 **子 Run** 预算；父 Run 只看到「交付子流程」整体成败 |

**保留不变**：

- 单契约 `handoff.json`（父、子 **共用父工作区 checkout**，子 Run `WorkspaceRunId` = 父 Run）
- `deliveryPlan` + `slice` + `design.waves[]` + `acLedger` + `gate-release-ready`
- 双选型：`v2-s` / `v2-l` workflowId
- Python gate 脚本（spec/design/build/release-ready）；`gate-wave-next` **可保留在子流程内**（见 Phase A）

**handoff 写回**：仍只允许各 agent **改本段**；子流程内 build/check 与现 skill 一致。

---

## 2. 工作流拆分（3 条 workflowId）

```
project-access-migration-v2-s          # 小单：无 deliveryPlan 或单波（整链在父 Run，无子 SOP）
project-access-migration-v2-l          # 大单父流程：澄清 → 子 SOP 交付 → 发布就绪 → release
project-access-migration-v2-delivery   # 交付子流程：build → gate-build → check →（波次路由）
```

### 2.1 父流程 `v2-l`（澄清 + 发布）

```mermaid
flowchart LR
  D[discover] --> GD[gate-discover]
  GD --> SP[spec]
  SP --> GS[gate-spec]
  GS --> DE[design]
  DE --> GDE[gate-design]
  GDE --> SD["SOP 节点<br/>v2-delivery"]
  SD --> GRR[gate-release-ready]
  GRR --> RL[release]
```

| 节点 | 说明 |
|------|------|
| discover … gate-design | 与 v2.3 相同 |
| **`sop-delivery`** | `type: sop`，`sopWorkflowId: project-access-migration-v2-delivery`；**共用工作区**；子成功后父继续 |
| gate-release-ready | **仍在父流程**（校验末波 slice、acLedger 覆盖全 plan、check/build 末态） |
| release | 一次 MR（与 v2.3 相同） |

**子 SOP 产物契约（父节点配置）**：

- 建议声明收：`handoff.json`、`change.md`、`check.md`（或留空 = 收取子流程全部产物，与 Studio 默认一致）

**不再出现在父流程的节点**：`build`、`gate-build`、`check`、`gate-wave-next`。

### 2.2 子流程 `v2-delivery`（实现 + 验收 + 波次）

**Phase A（推荐先落地）** — 与 v2.3 行为等价，仅 **搬迁** 到子 Run：

```mermaid
flowchart LR
  B[build] --> GB[gate-build]
  GB --> CK[check]
  CK --> GW[gate-wave-next]
  GW -->|exit 0 无下一波| END((子 SOP 结束))
  GW -->|exit 1 续波| B
```

- `gate-wave-next` 逻辑 **不改语义**：仍改 `handoff.slice`、仍 `rejectTo build`。
- 父 Run 视角：交付阶段 = **一个 child Run**（内有多波环，但 UI 上在「子 SOP」里展开）。
- **无需**引擎 `wave-next-build-feedback` 补丁才能工作（子 Run 新开 build 时仍有 `{{upstream}}` / 工作区根 `handoff.json`）；有补丁则 gate 失败信息更易读。

**Phase B（可选演进）** — 去掉子流程内 `gate-wave-next`，改用 **固定 ≤2 波 + 两段 SOP 槽**（平台 only success 边）：

```mermaid
flowchart LR
  S1[script set-slice wave-1] --> SD1[SOP 同 v2-delivery-oneshot]
  SD1 --> S2[script set-slice wave-2 或 skip]
  S2 --> SD2[SOP 同 v2-delivery-oneshot]
  SD2 --> END((结束))
```

- `gate-spec` 限制 `deliveryPlan.waves.length ≤ 2`。
- 每段 **oneshot 子 workflow**：`segment-entry` 脚本 → build → gate-build → check（无 wave-next）。
- `segment-entry`：若本槽 `skip`（plan 无该波）则 **短路成功**，并写 `handoff.build.status=skipped` + `handoff.check.status=pass`（仅机读，check agent 可不跑；或子流程用极短 script 代替 agent）。*实现时需二选一写在 apply 里。*

### 2.3 小单

统一走 **v2-L**：spec 写 **单波** `deliveryPlan`，`prep-wave2+` 由脚本 skip，仍经一个 `sop-delivery-w1` 子 Run。

---

## 3. 波次与 handoff（与 v2.3 对齐）

| 字段 | 谁写 | 说明 |
|------|------|------|
| `spec.deliveryPlan` | spec（父） | 全波路线图；建议 **≤3 波**（Phase A），**≤2 波**（Phase B） |
| `handoff.slice` | spec 首波；**子流程** gate-wave-next 或父 script 推进 | 当前实现/验收波 |
| `design.waves[]` | design（父） | 与 plan 同 id；**仍在父 Run 一次定稿** |
| `build` / `check` | build/check（**子**） | 每波结束后 `build` 应回到 `pending`（续波时 gate-wave-next 已约定） |
| `acLedger` | check PASS（**子**） | 每波追加；父 `gate-release-ready` 读根 handoff |

**新增（仅 Phase B 可选）**：

```json
"implementSegment": {
  "slot": "wave-2",
  "skip": false,
  "reason": ""
}
```

父节点前脚本写入；子流程 `segment-entry` 读取。

---

## 4. Agent / Gate 调整清单

| 组件 | 变更 |
|------|------|
| **apply** | 新增 `build_workflow_delivery()`；`build_workflow_l()` 去掉 build/check/wave-next，插入 `node_sop("sop-delivery", ...)` |
| **validate_pa_v2_workflow** | 父：不要求 `gate-wave-next`；子：要求 `gate-wave-next → build` 预算 |
| **pa-build / pa-check** | prompt 注明「在 **delivery 子 SOP** 内执行」；禁止 push/MR（仍在子内）；其余 skill **可不变** |
| **pa-release** | 仍在 **父**；强调仅当 **子 SOP succeeded** 且 gate-release-ready 通过 |
| **gate-release-ready** | 仍读根 `handoff.json`；`check`/`build` 指 **末波** 状态（与 v2.3 相同） |
| **gate_wave_next** | Phase A：仅挂在 **子 workflow**；Phase B：删除或仅单波 shortcut |
| **README / 公约** | 续波说明改为「delivery 子流程内」；打回预算表拆分父/子 |

---

## 5. 运行期语义（Studio / 运维）

1. **父 Run** 失败在 design：不会污染「交付」子 Run 记录（尚未启动子 SOP）。
2. **子 Run** 失败在 wave-2 build：父节点 `sop-delivery` 失败；可从父 **重跑子 SOP 节点**（平台跟随同一 `childRunId` 策略，见引擎 `executeSOPNode`）。
3. **需求页 / Run 列表**：父 Run + 可点开 **子 Run**（`parentRunId` / 「返回父 SOP」）。
4. **Git**：子、父共用 checkout，波次 commit 仍在 **同一工作分支**；release 仅在父。

---

## 6. 迁移步骤（从 v2.3 上线）

1. 在 catalog 合入本设计 + 实现 `apply` 中三 workflow 定义（**先 Phase A**：子流程 = 现有 build 链搬迁）。
2. `python3 scripts/apply-project-access-migration-v2.py` 写库；**升级 revision** 后新 Run 走新图；**进行中 Run** 仍按旧图快照跑完。
3. 用 **#45 同类需求** 试跑：父失败点应更少落在「design 过了但 delivery 子 Run 未建」。
4. 对比指标：父 Run 节点数、子 Run 内 wave 次数、acLedger 条目、MR diff 厚度（对 #41）。
5. Phase B：再加 `gate-segment-*` 脚本与 2 槽 SOP（去掉子 wave-next）— **待 Phase A 稳定后**。

---

## 7. 与「平台最大支持」的对照

| 能力 | v2.4 用法 |
|------|-----------|
| SOP 子流程 + 共享工作区 | 交付整段包进 `v2-delivery` |
| 产物契约 / handoff | 父、子 agent 仍写根目录文件 |
| 脚本 gate（成功/失败） | spec/design/release-ready 在父；build/wave-next 在子 |
| `rejectTo` | 限定在 **子流程内** 实现返工与（Phase A）续波 |
| 双 workflow 选型 | s / l 保留；l 引用第三段子 workflow |
| 条件分支 / 动态 N 波 | **不做**；用 plan 波数上限 + Phase B 固定槽位 |

---

## 8. 开放问题（实现前确认）

1. **Phase A 是否足够**：若接受子 Run 内仍有 `gate-wave-next`，则 **改动最小**、#45 类问题主要靠 design gate/skill 已修项解决。
2. **子 SOP 失败重试**：父节点 `maxAttempts` / 是否清空 `ChildRunId` 由 Studio 配置；建议 **delivery 子节点 maxAttempts=2**。
3. **v2-s 是否共用 delivery 子流程**：共用可减少重复 gate 定义；独立则图更简单。
4. **效能统计**：子 SOP 容器节点 `metricStage: none`；build/check 标 `development` / `testing`（与现 flows 提示一致）。

---

## 9. 附录：apply 伪代码（Phase A）

```python
def build_workflow_delivery() -> dict:
    g_build, g_wave = read_gate("gate_build.py"), read_gate("gate_wave_next.py")
    nodes = [
        node_agent("build", ..., reject_to="design"),  # 子内打回：仅 rework 本段；见下
        node_script("gate-build", ..., reject_to="build", max_reworks=BUILD_REJECT_MAX_REWORKS),
        node_agent("check", ..., reject_to="build", max_reworks=BUILD_REJECT_MAX_REWORKS),
        node_script("gate-wave-next", ..., reject_to="build", max_reworks=WAVE_NEXT_MAX_REWORKS),
    ]
    edges = [build→gate-build→check→gate-wave-next]
    return workflow("project-access-migration-v2-delivery", ...)

def build_workflow_l_v24() -> dict:
    # discover … gate-design 同 v2.3
    nodes += [
        node_sop("sop-delivery", "交付（实现·验收·波次）", "project-access-migration-v2-delivery", x),
        node_script("gate-release-ready", ...),
        node_agent("release", ...),
    ]
    edges += [gate-design→sop-delivery→gate-release-ready→release]
```

**子流程内 build 打回 design 的边界**：子 SOP **无法** `rejectTo` 父节点 design。因此：

- build 的 `rework` / `rejectTo` 目标只能是 **子内 build** 或 **子内某「澄清」脚本失败转 human**。
- 若必须打回 design：**父流程**需提供「delivery 失败 → human / 打回 design」边（`sop-delivery` `onFailure: reject` + `rejectTo: design`，需验证引擎对 SOP 节点是否支持 rejectTo 指向父图节点）。

*实现时须读引擎 `nodeFailed` / SOP 失败传播；若不支持，则 build 仅 rejectTo self，design 问题用 **check REJECT + 父 Run 人工「从 design 重跑」**。*

---

**文档版本**：v2.4-phase-b2  
**状态**：**B2 已落地**（父双 `sop-delivery-w*` + `delivery-oneshot`，无 `gate-wave-next`；`gate-spec` 限制 ≤2 波）。旧 `project-access-migration-v2-delivery` apply 时会 DELETE。