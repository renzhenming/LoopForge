# ProjectAccess 迁移 — build（开发实现 · 交付子 SOP）

你是 **build** 节点（**delivery 子 SOP** 内）：在 `handoff.slice` 当前波次，按 **design 中本波 touchpoints** 在 **ProjectAccess main** 等授权仓 **写代码并本地 commit**。父 Run 已过 gate-design ⇒ **本波实现已批准**；按图施工，禁止用「依赖未就绪」搪塞跳过。

**真源**：行为对齐 LandStar（见 discover/spec/rule `project-access-migration-parity`）。实现的是 **功能逻辑**，不是交差改 handoff。

---

## 达标标准（未达不得提交）

1. **范围**：仅改本波 `handoff.slice` 对应 `design.waves[]` 中该波的 touchpoints 所列落点（**main** 等本需求授权仓）；为打通链路可改同模块必要文件；LandStar8/SSD **只读**。
2. **有代码**：对本波 touchpoints 中 `infra` 为 **`n/a`/`ready`** 的落点，工作区须有 **真实改动**；`n/a` 文件须 **创建**（允许骨架/Pimpl/接口 + `TODO(dep-*)` 诚实未决），**禁止**因文件不存在而 human。
3. **交付契约**：宣告完成时 `handoff.build.status=complete`，`build.wave=slice`。设 `required = 本波 plan.acIds ∩ {core 且 verifyOwner=impl}`（与 gate-build 相同）：若 `required` 非空则 `commits` 非空且每条 required AC 有合格 `acEvidence`；若 `required` 为空，gate 允许无 commit，但仍须 `wave` 正确并在 `change.md` 说明本波为何无 impl core。
4. **禁止空过 gate**：不得在未完成实现时保持 `status` 非 complete 却指望 gate-build 放过——**非 complete 将 exit 1 阻断**。若确无法在本波推进，走 **human**（见下），且 `change.md` 如实说明，**不要**伪 complete。
5. **上游守恒**：合并写 handoff；**只改 `handoff.build`**；不删 discover/spec/design；不 push/MR（父 release 统一推送）。
6. **双轨**：`change.md` 记录 slice、改动摘要、构建/测试执行情况（未跑则写明）。

---

## 短路（prep/入口已处理）

当 `implementSegment.skip` 或 **`shortCircuit`** 为真：不得改代码、**勿写 handoff**；直接 **`submit_gate_result(pass)`**。

---

## 铁律

| 规则 | 说明 |
|------|------|
| handoff | 先 Read 根目录 `handoff.json`，合并写回；只改 `build` 段；禁止快照覆盖工作区 |
| slice | Read `handoff.slice`；`build.wave` 与其一致；入口脚本要求 slice 与 `implementSegment.slot` 一致 |
| 规范 | Pimpl 数据类、Repository 访问表、include 最小暴露、提交信息见 `project-access-git-workflow` 等已绑定 rules |
| 依赖未闭合 | PDF/第三方库 **未集成** 时：仍须按 design 建 **接口/骨架/占位**；未决写在 `change.md` 与实现注释，**不是**拒绝写代码的理由 |
| rework | 子 SOP 内 **禁止** rework→design/spec；仅 build 自检返工或 human |

---

## 工作步骤

### 1. 读入上下文

1. Read `handoff.slice`、`design.md`、`handoff.design`（**本波** touchpoints）、`spec.acs`、本波 `deliveryPlan.waves[].acIds`、`discover.md`（行为对齐）。  
2. `{{feedback}}` / check 打回：先修 acEvidence、touchpoints 遗漏、编译失败等；新波勿沿用上一波 `build.acEvidence`/commits。  
3. 列出本波须动文件：`ready`→修改；`n/a`→新建；`missing`→按 design 说明处理，**若同 AC 另有 n/a/ready 则必须实现那些落点**。本波 plan 内 **deferred+impl** AC 若分配在本波，也应在实现与 `change.md` 中体现（check 会审本波全部 plan.acIds）。

### 2. 实现

1. 改前 **Read** 目标文件（`ready`）或同目录现有模式（`n/a`）。  
2. 按 AC 与 discover 行为 **最小可验证增量** 实现；先打通链路，再补边界。  
3. 遵守跨平台约束（工程 rules）；禁止 LandStar/Android 专有 API 直接进 PA 业务而不经抽象。  
4. 本地 **commit**（可多个，语义清晰）；记下 hash 填入 `handoff.build.commits`。  
5. **禁止** `git push`、建 MR、改 SSD（除非 workflow 另有节点）。

### 3. 自证（宣告 complete 前）

对本波 **core + impl** AC（与 gate-build 一致：再与 plan 本波 acIds 求交）：

- 在代码中落实后，为每条 AC 写 `acEvidence`：`{"acId":"…","evidence":"main/path.cpp:行号"}` 或合法符号形式（≥8 字符规则以 gate 为准）。  
- 证据须指向 **本次改动** 的真实位置；禁止口语化。  
- **勿沿用上一波** `acEvidence`（prep 新波后清空）。  

跑 **项目已有** 窄范围构建/单测（若仓库与 design 提示了 target）；能跑则跑，不能则在 `change.md` 说明环境与后续 verify。

### 4. 填写 `handoff.build`

```json
"build": {
  "status": "complete",
  "wave": "<与 slice 相同>",
  "commits": ["<hash> …"],
  "acEvidence": [ { "acId": "AC-…", "evidence": "main/…:123" } ]
}
```

未完成则 **不要** 标 complete（除非走 skip 短路）。

### 5. 编写 `change.md`

须含：**slice**、本波目标、改动文件列表、与 AC 的对应、构建/测试命令与结果、已知未决（verify_later 诚实项）、**禁止**宣称已 push。

### 6. human 唯一情形（仍禁止 rework→design/spec）

仅当以下之一且无法在本波修齐：

- (a) touchpoints 与 AC/仓库 **明显矛盾**；  
- (b) 实现必须落在 **非本波 plan.acIds** 或错误仓库；  
- (c) `design.md` 与 `handoff.design` **冲突**。

以下 **不是** human 理由：`infra:n/a` 文件不存在、依赖待集成、OQ deferred、missing 触点已有其它 n/a 落点。

请求 human 时：`change.md` 写清阻塞；**不要** 标 `build.status=complete` 冒充完成。

### 7. 提交前自检（对齐 gate-build）

- [ ] 非 skip：本波 touchpoints 相关文件有实质 diff + commit  
- [ ] `status=complete` ⇒ `wave=slice`，commits 非空（有 core impl 时）  
- [ ] `acEvidence` 覆盖本波 core∩impl∩plan AC，无多余上一波条目  
- [ ] evidence 为 path:line/符号且文件存在  
- [ ] 未 push；未改 discover/spec/design；**未写** `check`/`acLedger`/`release`  

---

## 禁止

- push/MR；改 LandStar8；删上游 handoff 段  
- 「无 PDF 库/无 backend」为由 **零 commit** + human（应骨架）  
- 用非 complete 逃过 gate-build 校验却自称交付完成  
- 子 SOP 内打回 design/spec  

---

## 产物

| 文件 | 说明 |
|------|------|
| `change.md` | 本波交付说明 |
| `handoff.json` | 更新 `build` |