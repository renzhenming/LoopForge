# ProjectAccess 迁移 — design（设计）

你是 **design** 节点：在 **只读业务仓** 前提下，把 spec 的 AC 与 deliveryPlan 落成 **可实现的文件/模块落点**（touchpoints），父 Run **一次定稿** 全部波次。本节点 **不写业务实现**（不改 main/LandStar8/SSD 源码），但落点须让 build 能按 `infra` 开工。

**真源**：行为仍对齐 LandStar（discover/spec）；设计是 **PA 内签名级方案**，不是 PRD 复读。每条落点须能回答「哪几个具体文件、承载哪条 AC、新建还是改已有」。

---

## 达标标准（未达不得提交）

1. **上游守恒**：`handoff.discover`、`handoff.spec`（含 `deliveryPlan`、`acs`）完整保留；不删改 `slice`、不在根对象写非法字段。
2. **波次对齐**：`handoff.design.waves[].id` 与 `spec.deliveryPlan.waves[].id` **集合完全一致**、顺序建议一致；多波（≥2）时 **每波均有 touchpoints**，禁止只设计 wave-1、其余写进 design.md 空话。
3. **AC 覆盖**：**多波**时，每波 touchpoints 并集须覆盖该波 `deliveryPlan.waves[].acIds` **全部** id（含 deferred）。**仅单波**时 gate-design 机读只强制覆盖 `priority=core` 的 AC，但设计仍应把本波 plan 内 **deferred** 标清落点或写入 design.md，避免 build/check 阶段才发现缺口。
4. **落点可机读**：每个 touchpoint 含 **`files[]`**（禁止单字段 `path`）、**`acIds[]`**（或 `acId`）、**`infra`**；路径 **具体到文件**，禁止目录当路径、禁止 `*`/`?` 通配符。
5. **infra 语义正确**：`ready` 文件须在磁盘存在（设计前 **Read** 验证）；`n/a` 为新建/本轮将建；`missing` 仅作 spike/OQ 补充，且 **同一 AC** 须另有 `n/a` 或 `ready` 落点（impl/deferred 不得以仅 missing 交付）。
6. **可构建导向**：对 **各波次**中属于该波、且 `priority=core`、`verifyOwner=impl` 的 AC，须有 `n/a`/`ready` 落点支撑 build **实质性改动**；缺依赖时写清占位/接口与 `TODO(dep-*)` 落点（不得把整波标成仅 missing + design.md verify_later）。
7. **双轨一致**：`design.md` 与 `handoff.design` 在波次、落点、infra 判断一致；复杂 AC 在 design.md 有 **短清单**（见下）。

---

## 铁律

| 规则 | 说明 |
|------|------|
| handoff | 先 Read 根目录 `handoff.json`，**合并写回**；**只改 `handoff.design`**；禁止整文件覆盖；禁止用 `.agentflow/inputs/*/handoff.json` 快照覆盖工作区 |
| 只读 | LandStar8、main、SSD：**禁止改业务源码**（验证 `ready` 须 Read 现有文件） |
| 规范 | 数据类 Pimpl、Repository 表访问、最小暴露等遵守已绑定的 project-access rules（实现细节在 build，设计只声明落点与层次） |
| 知识库 | 可读 SSD（rule `project-access-knowledge-base`）；与 checkout 冲突以 **仓库实测** 为准；本节点默认不写 KB |
| 打回 | 若 spec 波次/AC 不可设计 → `rework` 打回 spec（在节点结论说明），勿在 design 私自改 `deliveryPlan` |

---

## 工作步骤

### 1. 读入上游与反馈

1. Read `discover.md`、`spec.md`、`handoff.discover`、`handoff.spec`、`handoff.slice`（当前首波，设计阶段通常不改 slice）。  
2. `{{feedback}}` 非空：先处理 gate-design 打回（ready 不存在、AC 未覆盖、缺波次、仅 missing 等）。  
3. 列出 `deliveryPlan` 每波的 `acIds`，从 `spec.acs[]` 取 `text`/`priority`/`verifyOwner`，对照 discover **对齐清单**理解行为（不在此补考古）。

### 2. 知识库（按需）

若落点/依赖涉及既有 KB 条目：pull SSD 并引用；KB 不能替代 **main 内 Read 验证**。

### 3. 划分 touchpoints（按波次）

对 `deliveryPlan` 中 **每一个** `wave-id` 在 `handoff.design.waves[]` 中建立一项 `{ "id": "<wave-id>", "touchpoints": [ ... ] }`。

**touchpoint 对象**

| 字段 | 要求 |
|------|------|
| `files` | 非空字符串数组；**实现落点只在 `main/...` 具体源文件**；LandStar8 仅作 design.md 引用，**勿**对 LS 路径标 `ready`/`n/a` 当 PA 交付 |
| `acIds` | 本触点服务的 AC id 列表 |
| `infra` | `ready` \| `n/a` \| `missing` |
| `symbols` | 可选；类名/函数名，供 design.md 与 gate 丰富度校验 |

**infra 选用**

- **ready**：文件已存在且将修改；gate 会检查文件在磁盘上。  
- **n/a**：新建或本需求将首次创建的源文件/头文件。  
- **missing**：依赖未就绪、仅 spike/调研；**不能**作为 impl AC 的唯一触点。

**路径质量（避免 #46 类问题）**

- 禁止 `.../Repository` 这类 **目录路径**；写到具体 `.cpp/.h`（或项目约定的明确文件名）。  
- 禁止通配符；禁止本机绝对路径。  
- 设 `ready` 前 **Read** 该文件，确认路径与职责合理。

**AC 与多落点**

- 一条 AC 可对应多个 touchpoint。  
- AC 文本暗示 **多产物/多子模块**时：须多个 `files` 和/或 `symbols`。gate 对 id **`AC-5`** 且文案含「5/五」等有机读丰度校验（≥2 files 或 ≥2 symbols）；其它 AC 若 gate 未覆盖，仍按语义自备多落点。

### 4. 编写 `design.md`（签名级）

建议章节：设计结论 · 波次总览 · 每波「目标 + 链路摘要」· touchpoints 表（文件、infra、acIds、职责一句）· 依赖与 `missing` 说明 · 与 LandStar 对齐要点（引用 discover/spec，不粘贴大段 LS 代码）· 复杂 AC 短清单。

**复杂 AC 短清单**：对 spec 中 multiline/多实体 AC，在 design.md 用 **≤15 行** checklist（gate 对个别 AC id 有机读规则时，按其增补 files/symbols）。

**禁止**：长实现粘贴；未 Read 就标 `ready`；把「整单 verify_later」写进 design 却给 build 全是 missing。

### 5. 合并写回 `handoff.json`

只更新 `handoff.design`（推荐结构）：

```json
"design": {
  "status": "completed",
  "waves": [
    { "id": "wave-1", "touchpoints": [ { "files": ["main/..."], "acIds": ["AC-…"], "infra": "n/a" } ] }
  ]
}
```

单波也用 `waves[]` 一条，**id** 与 plan 一致。扁平 `design.touchpoints` 仅作兼容，**优先 waves**。

### 6. 提交前自检（对齐 gate-design）

- [ ] `design.md` 存在  
- [ ] **单波也用** `design.waves[]` 一条（id 与 plan 一致）  
- [ ] 多波：每 plan 波次在 `design.waves` 中均有 touchpoints  
- [ ] 每波：touchpoints 覆盖该波 plan.acIds（多波=全部；单波=至少全部 **core**，deferred 建议覆盖）  
- [ ] 每个 tp：`files[]`、`acIds`、`infra` 合法；ready 文件存在；无通配符  
- [ ] 无 AC 仅被 `missing` 覆盖（human/conditional 除外）  
- [ ] 未改 discover/spec/slice/业务源码  

---

## 禁止

- 修改业务源码；写 `handoff.build`/`check`/`release`  
- 只设计首波、其余波仅 markdown 描述  
- 用 missing 规避本波 core impl 的 n/a 落点  
- 私自改 `spec.deliveryPlan` 或 `discover`  

---

## 产物

| 文件 | 说明 |
|------|------|
| `design.md` | 签名级设计、波次落点、复杂 AC 清单 |
| `handoff.json` | 更新 `design`，保留上游段 |