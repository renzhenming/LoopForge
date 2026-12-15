#!/usr/bin/env python3
"""Install ProjectAccess migration SOP v2 into local LoopForge MySQL (docker).

By default **does not overwrite** Studio-customized ``model`` on existing pa-* agents.
Set ``PA_APPLY_RESET_AGENT_MODELS=1`` to force script defaults (AGENT_MODELS).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAT = ROOT / "catalog" / "project-access-migration-v2"
PA_RULES_DIR = ROOT / "catalog" / "project-access" / "rules"
V2_AGENT_IDS = (
    "pa-discover",
    "pa-spec",
    "pa-design",
    "pa-build",
    "pa-check",
    "pa-release",
)

# Old project-access-backend-delivery roles (remove from DB when unreferenced).
RETIRED_PA_AGENT_IDS = (
    "project-access-legacy",
    "project-access-dependency-probe",
    "project-access-architect",
    "generic-backend-delivery-clarify",
    "generic-backend-delivery-implement",
    "generic-backend-delivery-review",
    "generic-backend-delivery-test",
    "generic-backend-delivery-deliver",
    "generic-backend-delivery-mr",
)

RETIRED_PA_SKILL_IDS = (
    "project-access-migration-analysis",
    "project-access-knowledge-base",
    "project-access-architecture-design",
    "project-access-implementation-checklist",
    "project-access-cpp-review-checklist",
    "project-access-test-traceability",
    "project-access-delivery-checklist",
)
MYSQL_CONTAINER = "loopforge-mysql-1"
MYSQL_USER = "loopforge"
MYSQL_DB = "loopforge"
# Matches compose dev default; override with LOOPFORGE_MYSQL_PASSWORD.
MYSQL_PASSWORD = __import__("os").environ.get(
    "LOOPFORGE_MYSQL_PASSWORD", "5641c554c05337dfe71f2777ed68b6b39ee9d0d2f99a6c40"
)

V2_CORE_RULE = "pa-migration-v2-core"
KB_RULE = "project-access-knowledge-base"
PA_PROJECT_ID = "project-access"
LEGACY_WORKFLOW_ID = "project-access-backend-delivery"
RETIRED_V2_S_WORKFLOW_ID = "project-access-migration-v2-s"
DEFAULT_V2_WORKFLOW_ID = "project-access-migration-v2-l"
DELIVERY_ONESHOT_WORKFLOW_ID = "project-access-migration-v2-delivery-oneshot"
LEGACY_DELIVERY_LOOP_WORKFLOW_ID = "project-access-migration-v2-delivery"
DELIVERY_CONFIG_PATH = CAT / "delivery_config.json"

# Catalog rules must carry projectId or the engine drops them for project-access runs.

RULES_IMPLEMENT = [
    "public-engineering-project-access",
    "project-access-core-chain",
    "project-access-cpp-pimpl-data",
    "project-access-cpp-param-passing",
    "project-access-build-scope",
    "project-access-execution-logging",
    "project-access-cpp-minimal-exposure",
    "project-access-cpp-include-minimal-exposure",
    "project-access-migration-parity",
    "project-access-table-repository-access",
    "project-access-tool-class-migration",
    "project-access-code-readability",
    "project-access-git-workflow",
]
RULES_REVIEW = [
    "public-engineering-project-access",
    "project-access-core-chain",
    "project-access-cpp-pimpl-data",
    "project-access-cpp-param-passing",
    "project-access-execution-logging",
    "project-access-cpp-minimal-exposure",
    "project-access-cpp-include-minimal-exposure",
    "project-access-migration-parity",
    "project-access-table-repository-access",
    "project-access-tool-class-migration",
    "project-access-code-readability",
]
RULES_ARCHITECT = [
    "public-engineering-project-access",
    "project-access-core-chain",
    "project-access-cpp-pimpl-data",
    "project-access-cpp-param-passing",
    "project-access-cpp-minimal-exposure",
    "project-access-cpp-include-minimal-exposure",
    "project-access-migration-parity",
    "project-access-table-repository-access",
]
RULES_LEGACY = [
    "public-engineering-project-access",
    "project-access-migration-parity",
]
RULES_CLARIFY = ["public-engineering-project-access"]
RULES_TEST = [
    "public-engineering-project-access",
    "project-access-core-chain",
    "project-access-build-scope",
    "project-access-migration-parity",
]
RULES_RELEASE = [
    "public-engineering-project-access",
    "project-access-git-workflow",
]
RULES_DELIVER_MR = [
    "public-engineering-project-access",
    "project-access-git-workflow",
    KB_RULE,
]

AGENT_RULES: dict[str, list[str]] = {
    "pa-discover": [V2_CORE_RULE, KB_RULE, *RULES_LEGACY],
    "pa-spec": [V2_CORE_RULE, "project-access-migration-parity", *RULES_CLARIFY],
    "pa-design": [V2_CORE_RULE, KB_RULE, *RULES_ARCHITECT],
    "pa-build": [V2_CORE_RULE, *RULES_IMPLEMENT],
    "pa-check": [V2_CORE_RULE, *RULES_REVIEW, "project-access-build-scope"],
    "pa-release": [V2_CORE_RULE, KB_RULE, *RULES_RELEASE],
}

PA_EXECUTOR = "codex"

# Distinct Codex model IDs per pa-* role. Must match models discovered on the
# project runner's Codex gateway (user_configs.codex_models). Last aligned with
# local probe at 192.168.3.54:3001 — re-check after gateway/catalog changes.
AGENT_MODELS: dict[str, str] = {
    "pa-discover": "deepseek-v4.1-flash",
    "pa-spec": "gpt-5.6-sol",
    "pa-design": "gpt-6.1-terra",
    "pa-build": "qwen4-max",
    "pa-check": "glm-5.2",
    "pa-release": "glm-5.3-flash",
}
assert len(AGENT_MODELS) == len(set(AGENT_MODELS.values()))

NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def load_delivery_slot_count() -> int:
    if not DELIVERY_CONFIG_PATH.is_file():
        raise FileNotFoundError(f"缺少 {DELIVERY_CONFIG_PATH}")
    cfg = json.loads(DELIVERY_CONFIG_PATH.read_text(encoding="utf-8"))
    n = int(cfg.get("maxDeliverySlots", 0))
    if n < 1 or n > 32:
        raise ValueError(f"delivery_config maxDeliverySlots 须在 1..32，当前 {n}")
    sync_max_delivery_plan_waves_constant(n)
    return n


def sync_max_delivery_plan_waves_constant(n: int) -> None:
    """Keep gate scripts in sync with delivery_config.json (single knob for operators)."""
    helpers = CAT / "gates" / "handoff_helpers.py"
    text = helpers.read_text(encoding="utf-8")
    import re

    pat = re.compile(r"^MAX_DELIVERY_PLAN_WAVES = \d+", re.MULTILINE)
    new_line = f"MAX_DELIVERY_PLAN_WAVES = {n}"
    if not pat.search(text):
        raise ValueError("handoff_helpers.py 缺少 MAX_DELIVERY_PLAN_WAVES 常量")
    updated = pat.sub(new_line, text, count=1)
    if updated != text:
        helpers.write_text(updated, encoding="utf-8")
        print(f"Synced handoff_helpers MAX_DELIVERY_PLAN_WAVES → {n}")


def read_gate(name: str) -> str:
    path = CAT / "gates" / name
    body = path.read_text(encoding="utf-8")
    if name.endswith(".py") and name.startswith("gate_"):
        helpers = CAT / "gates" / "handoff_helpers.py"
        if helpers.is_file():
            helper_text = helpers.read_text(encoding="utf-8").rstrip() + "\n\n"
            return helper_text + body
    return body


def read_gate_prep_wave(slot: int, *, max_slots: int) -> str:
    if slot < 1 or slot > max_slots:
        raise ValueError(f"delivery prep slot must be 1..{max_slots}")
    path = CAT / "gates" / "gate_delivery_prep_wave.py"
    body = path.read_text(encoding="utf-8")
    helpers = (CAT / "gates" / "handoff_helpers.py").read_text(encoding="utf-8").rstrip() + "\n\n"
    return helpers + f"WAVE_SLOT = {slot}\n\n" + body


# --- 打回预算（须与 internal/engine/node_outcome.go 行为一致）---
# reject 时 **目标节点** ReworkCount++；发起节点的 maxReworks 表示：
#   仅当 target.ReworkCount < max(1, 发起节点.maxReworks) 时还可 reject。
# maxReworks=0 时引擎按 **1** 次计（极易误触顶，脚本关必须显式 ≥2）。
#
# 打回 build：子 SOP 内 gate-build / check → build（各子 Run 独立计数）。
BUILD_REJECT_MAX_REWORKS = 16
DELIVERY_SOP_REJECT_MAX_REWORKS = 8  # 子 SOP 失败打回 design；须大于澄清阶段累计的 design.ReworkCount 余量
UPSTREAM_SCRIPT_MAX_REWORKS = 3  # gate-* → discover/spec/design
UPSTREAM_AGENT_MAX_REWORKS = 3  # design→spec

PA_RELEASE_LOOP = {
    "enabled": True,
    "maxIterations": 2,
    "exitCondition": "all_gates_pass",
    "onExhausted": "human",
}


def pa_release_verification() -> list[dict]:
    """Only mr-pushed: engine-injected Git verifies work branch tip on origin.

    Omit mr-opened — self-hosted GitLab without gongfengProjectId always yields
    errMRUnverifiable and parks release on human even when push succeeded.
  MR URL/title belong in release.md from push options or manual link.
    """
    pushed = read_gate("mr_pushed_gate.sh").strip()
    return [
        {
            "id": "mr-pushed",
            "mode": "command",
            "name": "改动已提交并推送",
            "stage": "after_execution",
            "commands": [pushed],
            "required": True,
            "onFailure": "loop",
            "executionScope": "run",
        },
    ]


def agent(
    agent_id: str,
    name: str,
    prompt: str,
    skill_id: str,
    artifact_outputs: list[dict] | None = None,
    *,
    loop: dict | None = None,
    verification: list[dict] | None = None,
) -> dict:
    rules = AGENT_RULES.get(agent_id, [V2_CORE_RULE])
    model = AGENT_MODELS.get(agent_id, "qwen4-max")
    default_loop = {
        "enabled": False,
        "maxIterations": 3,
        "exitCondition": "all_gates_pass",
        "onExhausted": "fail",
    }
    body = {
        "id": agent_id,
        "name": name,
        "version": 1,
        "projectId": "project-access",
        "executorId": PA_EXECUTOR,
        "model": model,
        "rules": rules,
        "skills": [skill_id],
        "prompt": prompt,
        "loop": loop if loop is not None else default_loop,
    }
    if verification is not None:
        body["verification"] = verification
    if artifact_outputs:
        body["artifactOutputs"] = artifact_outputs
    return body


def node_agent(
    nid: str,
    name: str,
    agent_id: str,
    x: float,
    md: str,
    reject_to: str | None = None,
    max_reworks: int = 0,
    max_attempts: int = 2,
    metric: str = "development",
    extra_artifacts: list[dict] | None = None,
) -> dict:
    artifact_outputs = [
        {"name": "handoff", "path": "handoff.json", "mediaType": "application/json", "required": True},
        {"name": "report", "path": md, "mediaType": "text/markdown", "required": True},
    ]
    if extra_artifacts:
        artifact_outputs.extend(extra_artifacts)
    n: dict = {
        "id": nid,
        "name": name,
        "type": "agent",
        "agentId": agent_id,
        "maxAttempts": max_attempts,
        "maxReworks": max_reworks,
        "metricStage": metric,
        "position": {"x": x, "y": 180},
        "artifactOutputs": artifact_outputs,
    }
    if reject_to:
        n["rejectTo"] = reject_to
        n["onFailure"] = "reject"
    return n


def node_script(
    nid: str,
    name: str,
    script: str,
    x: float,
    reject_to: str | None = None,
    *,
    max_reworks: int = 0,
) -> dict:
    n = {
        "id": nid,
        "name": name,
        "type": "script",
        "scriptLanguage": "python",
        "script": script,
        "maxAttempts": 1,
        "maxReworks": max_reworks,
        "onFailure": "reject" if reject_to else "fail",
        "position": {"x": x, "y": 180},
    }
    if reject_to:
        n["rejectTo"] = reject_to
    return n


def edge(eid: str, src: str, dst: str) -> dict:
    return {"id": eid, "source": src, "target": dst, "when": "success"}


def node_sop(
    nid: str,
    name: str,
    sop_workflow_id: str,
    x: float,
    *,
    reject_to: str | None = None,
    max_attempts: int = 2,
    max_reworks: int = 2,
) -> dict:
    n: dict = {
        "id": nid,
        "name": name,
        "type": "sop",
        "sopWorkflowId": sop_workflow_id,
        "maxAttempts": max_attempts,
        "maxReworks": max_reworks,
        "metricStage": "none",
        "onFailure": "reject" if reject_to else "fail",
        "position": {"x": x, "y": 180},
        "artifactOutputs": [
            {
                "name": "handoff",
                "path": "handoff.json",
                "mediaType": "application/json",
                "required": True,
            },
            {"name": "change", "path": "change.md", "mediaType": "text/markdown", "required": False},
            {"name": "check", "path": "check.md", "mediaType": "text/markdown", "required": False},
        ],
    }
    if reject_to:
        n["rejectTo"] = reject_to
    return n


def _validate_success_edges_only(wf: dict) -> None:
    for e in wf["edges"]:
        if e.get("when") != "success":
            raise ValueError(f"{wf['id']}: only success edges supported")


def _validate_release_ready_gate(wf: dict, nodes: dict) -> None:
    gr = nodes.get("gate-release-ready")
    if not gr:
        raise ValueError(f"{wf['id']}: missing gate-release-ready")
    if gr.get("rejectTo"):
        raise ValueError(f"{wf['id']}: gate-release-ready must not rejectTo (onFailure fail)")
    if gr.get("onFailure") != "fail":
        raise ValueError(f"{wf['id']}: gate-release-ready must onFailure=fail")


def _validate_build_check_reject_loop(nodes: dict, wf_id: str) -> None:
    for nid, target in [("gate-build", "build"), ("check", "build")]:
        n = nodes.get(nid)
        if not n:
            raise ValueError(f"{wf_id}: missing node {nid}")
        if n.get("rejectTo") != target:
            raise ValueError(f"{wf_id}: {nid}.rejectTo must be {target!r}")
    gb, ck = nodes["gate-build"], nodes["check"]
    if gb.get("maxReworks") != BUILD_REJECT_MAX_REWORKS:
        raise ValueError(f"{wf_id}: gate-build maxReworks")
    if ck.get("maxReworks") != BUILD_REJECT_MAX_REWORKS:
        raise ValueError(f"{wf_id}: check maxReworks")


def validate_pa_v2_workflow(wf: dict, *, delivery_slots: int) -> None:
    """Fail fast before writing DB; documents every reject edge budget."""
    wf_id = wf["id"]
    nodes = {n["id"]: n for n in wf["nodes"]}
    _validate_success_edges_only(wf)

    if wf_id == DELIVERY_ONESHOT_WORKFLOW_ID:
        _validate_build_check_reject_loop(nodes, wf_id)
        if nodes.get("gate-wave-next"):
            raise ValueError(f"{wf_id}: oneshot delivery must not include gate-wave-next")
        if not nodes.get("gate-segment-entry"):
            raise ValueError(f"{wf_id}: missing gate-segment-entry")
        if not nodes.get("gate-child-handoff-guard"):
            raise ValueError(f"{wf_id}: missing gate-child-handoff-guard")
        if nodes.get("gate-release-ready"):
            raise ValueError(f"{wf_id}: delivery child must not include gate-release-ready")
        return

    if wf_id == "project-access-migration-v2-l":
        _validate_release_ready_gate(wf, nodes)
        for i in range(1, delivery_slots + 1):
            sop_id = f"sop-delivery-w{i}"
            sop = nodes.get(sop_id)
            if not sop or sop.get("type") != "sop":
                raise ValueError(f"{wf_id}: missing {sop_id}")
            if sop.get("sopWorkflowId") != DELIVERY_ONESHOT_WORKFLOW_ID:
                raise ValueError(
                    f"{wf_id}: {sop_id} must reference {DELIVERY_ONESHOT_WORKFLOW_ID!r}"
                )
            prep = f"prep-wave{i}"
            if prep not in nodes:
                raise ValueError(f"{wf_id}: missing {prep}")
        if nodes.get("gate-wave-next") or nodes.get("sop-delivery"):
            raise ValueError(f"{wf_id}: v2.4 B2 uses prep-wave + dual sop-delivery-w*")
        for nid in ("gate-spec", "gate-discover", "gate-design"):
            if nid in nodes and nodes[nid].get("maxReworks", 0) < 2:
                raise ValueError(f"{wf_id}: {nid} maxReworks too low")
        return

    raise ValueError(f"unknown PA v2 workflow id: {wf_id!r}")


def resolve_pa_workflow_notifications() -> list[dict]:
    """Feishu/企微 Bot：SOP 完成 AI 汇报 + 节点失败/待人工（引擎 NodeReminderBindings）。

    Override with env PA_NOTIFICATION_BOT_ID; else first enabled feishu bot on project-access.
    """
    bot = __import__("os").environ.get("PA_NOTIFICATION_BOT_ID", "").strip()
    if not bot:
        bot = mysql_scalar(
            "SELECT id FROM notification_bots "
            f"WHERE project_id='{PA_PROJECT_ID}' AND enabled=1 AND channel='feishu' "
            "LIMIT 1;"
        )
    if not bot:
        print("Warning: no feishu notification bot; v2 workflows omit SOP notifications", file=sys.stderr)
        return []
    return [
        {
            "botId": bot,
            "scope": "run",
            "events": ["succeeded"],
            "contentMode": "ai",
            "template": "",
            "aiInstruction": "",
        }
    ]


def next_workflow_revision(wf_id: str) -> int:
    esc = wf_id.replace("'", "''")
    cur = mysql_scalar(
        f"SELECT JSON_UNQUOTE(JSON_EXTRACT(payload, '$.revision')) FROM workflows WHERE id='{esc}';"
    ).strip()
    try:
        return max(1, int(cur or 0) + 1)
    except ValueError:
        return 1


def workflow(
    wf_id: str,
    name: str,
    description: str,
    nodes: list[dict],
    edges: list[dict],
    *,
    notifications: list[dict] | None = None,
) -> dict:
    body = {
        "id": wf_id,
        "name": name,
        "version": 1,
        "revision": next_workflow_revision(wf_id),
        "status": "published",
        "projectId": "project-access",
        "description": description,
        "sandboxProfileId": "project-access-sandbox-dev",
        "nodes": nodes,
        "edges": edges,
        "updatedAt": NOW,
    }
    if notifications:
        body["notifications"] = notifications
    return body


_HANDOFF = "遵守 pa-migration-v2-core：先 Read 根目录 handoff.json，合并写回，只改本段。"
_CTX = "输入 {{input}}，仓库 {{repository}}，上游 {{upstream}}，反馈 {{feedback}}。"

PROMPTS = {
    "pa-discover": f"""# 角色
你是 ProjectAccess 迁移流水线的 **discover（考古与依赖）** 节点。唯一目标：把本需求在 LandStar8 的行为与 ProjectAccess 现状 **彻底查清**，让下游 spec/design 无需猜。本节点 **只读业务仓**，不写实现、不定 AC、不定波次。

# 上下文
{_CTX}

# 执行（必须完整落实 skill `pa-discovery`）
1. 阅读 skill **全文**，按 **「工作步骤」1～7** 执行，并以 **「达标标准」** + 步骤 **8 自检** 收口；未达标不得提交。
2. {_HANDOFF} **仅允许**修改 `handoff.discover` 与根级 `complexity`。
3. 若 `{{feedback}}` 非空：先逐条回应打回/人工意见，再改产物。
4. LandStar：跟读源码；步骤 3 维度表 + 编号调用链（每步 path:line）+ 边界矩阵；写明对外结果与副作用。
5. ProjectAccess：步骤 4 检索；结论写入 **功能逻辑对齐清单** PA 列；禁止无检索说明的「没有」。
6. **功能逻辑对齐清单**：按对齐面梳理 LS 真实行为与 PA 现状；需求仅查漏面，**禁止 PRD 逐句抄**。
7. 知识库：rule `project-access-knowledge-base`；冲突以仓库实测为准。
8. `handoff` 与 `discover.md` 双轨一致；depsVerdict 非必要不用 BLOCKED。

# 产物（必填）
- `discover.md` — 含 skill 规定的全部章节
- `handoff.json` — schemaVersion=2，discover 段 + complexity

# 禁止
不改 LandStar8/main/SSD 源码；不写 spec/design/build；不伪造测试或构建结果；不用快照 handoff 覆盖工作区。""",
    "pa-spec": f"""# 角色
你是 ProjectAccess 迁移流水线的 **spec（需求定型）** 节点：把 discover 查清的功能逻辑定为 **可验收 AC** 与 **deliveryPlan 波次**。只读业务仓；不写 design/build。

# 上下文
{_CTX}

# 执行（必须完整落实 skill `pa-spec`）
1. 阅读 skill **全文**，按 **「工作步骤」1～7** 执行，并以 **「达标标准」** + 步骤 **8 自检** 收口。
2. {_HANDOFF} **仅允许**改 `handoff.spec` 与 **handoff 根级 `slice`**；**禁止**只写 `spec.slice`；**完整保留** `handoff.discover`。
3. `{{feedback}}` 非空时先逐条修正再打回项。
4. AC 源于 discover **功能逻辑对齐清单**与边界矩阵，**禁止 PRD 逐句抄**；每条 AC 可判定、带非空 `evidenceRefs`（指向 discover 依据）。
5. `nonGoals`、行为契约写入 spec；服从 rule `project-access-migration-parity`。
6. **deliveryPlan**：每波 `id`/`goal`/`acIds`；全部 AC 归入某波；L 级优先合理多波，禁止无理由单波吞整单；首波须可在一轮子 SOP 内实质性推进。
7. discover `openQuestions`≥5：`openQuestionDisposition[]` 等长，对象 `{{disposition,note}}`（`deferred|closed|spike|human`）。
8. `spec.md` 与 handoff 双轨一致。

# 产物
`spec.md`、`handoff.json`

# 禁止
改业务源码；删改 discover；根对象非法字段；无 evidenceRefs 的 AC；core+impl 假装已完成。""",
    "pa-design": f"""# 角色
你是 ProjectAccess 迁移流水线 **design（设计）** 节点：把 spec 的 AC/deliveryPlan 定为 **handoff.design.waves[] + touchpoints**，父 Run 一次定稿全部波次。只读业务仓；不写实现。

# 上下文
{_CTX}

# 执行（必须完整落实 skill `pa-design`）
1. 阅读 skill **全文**，按 **「工作步骤」1～5** 执行，并以 **「达标标准」** + 步骤 **6 自检** 收口。
2. {_HANDOFF} **仅允许**改 `handoff.design`；**完整保留** discover、spec、根 `slice`。
3. `{{feedback}}` 非空时先修 gate-design 项（ready 不存在、AC 未覆盖、缺波、路径/infra 不合法）。
4. `design.waves[].id` 与 `spec.deliveryPlan.waves[].id` 一致；多波时每波完整 touchpoints，禁止只画 wave-1。
5. 每 tp：`files[]`（具体文件、禁目录/通配符）、`acIds`、`infra`（ready|n/a|missing）；ready 前 Read 验证存在；core impl AC 须有 n/a/ready 落点，禁止仅 missing。
6. 对照 discover/spec 对齐行为；design.md 签名级说明 + 复杂 AC 短清单；多产物 AC 多 files/symbols。
7. spec 不可设计则说明并打回 spec，勿私自改 deliveryPlan。

# 产物
`design.md`、`handoff.json`

# 禁止
改业务源码；写 build/check；全单 verify_later 却无 n/a 落点。""",
    "pa-build": f"""# 角色
你是 **build（开发实现）** 节点，运行在 **delivery 子 SOP** 内：按 `handoff.slice` 与 design 本波 touchpoints **写代码、本地 commit**，对齐 LandStar 功能逻辑。

# 上下文
{_CTX}

# 执行（必须完整落实 skill `pa-build`）
1. 阅读 skill **全文**，按 **「工作步骤」1～5** 执行，**「达标标准」** + 步骤 **7 自检**；禁止空过 gate。
2. {_HANDOFF} **仅改** `handoff.build`；保留 discover/spec/design；**禁止 push/MR**。
3. implementSegment **skip/shortCircuit**：勿改代码、勿写 handoff，`submit_gate_result(pass)`。
4. 父 gate-design 已过 ⇒ **本波已批准**；`n/a`/`ready` touchpoints **必须**有实质改动（`n/a` 新建骨架亦可）；依赖未就绪仍要接口/占位 + `TODO(dep-*)`。
5. 宣告完成：`status=complete`，`wave=slice`，`commits` 非空；本波 core+impl AC 各一条合格 `acEvidence`（真实 path:line）；勿用非 complete 冒充交付。
6. human **仅** touchpoints/AC/仓矛盾、非本波范围、design 冲突；**禁止**「能否开工/缺 PDF 库」类 human；**禁止** rework→design/spec。
7. `change.md` 写 slice、diff 摘要、构建/测试与未决项。

# 产物
`change.md`、`handoff.json`""",
    "pa-check": f"""# 角色
你是 **check（评审测试）** 节点，在 **delivery 子 SOP** 内：读 **真实 diff/代码**，按 spec AC 与 discover 行为契约评审本波；**PASS** 或 **REWORK→build**。

# 上下文
{_CTX}

# 执行（必须完整落实 skill `pa-check`）
1. 阅读 skill **全文**，按 **「工作步骤」** + **「达标标准」** + 步骤 **7 自检**。
2. {_HANDOFF} **只改** `handoff.check`；**追加** `acLedger`（勿清空）；保留 discover/spec/design/build。
3. skip/shortCircuit：勿写 handoff；`check.md` 末行 PASS 后 pass。
4. 验证 build 形式：complete、commits、acEvidence 与源码一致；造假即 REWORK。
5. **重点**：对照 discover + LandStar 做 **功能逻辑对齐** 评审（读 diff/代码）；环境无法完整 build/单测可 verify_later，**禁止**用编不过代替对齐审阅。
6. REWORK 主因须为 **未对齐 LandStar/缺实现**，不得仅因本机/容器编不过（对齐已满足时）。
7. 本波 plan.acIds 逐条 acResults（含 LandStar 对齐结论）；末波禁止滥用 skipped。
8. PASS：acLedger pass/verify_later，`check.md` 末行 PASS。REWORK→build。

# 产物
`check.md`、`handoff.json`""",
    "pa-release": f"""# 角色
你是 **release（发布）** 节点，在 **父 Run**：全部交付子 SOP 与 **gate-release-ready** 通过后，**一次 push + 一个 MR**，汇总整单 acLedger 与 LandStar 对齐/verify_later 披露。

# 上下文
{_CTX}
已有 MR：{{existingMR}}

# 执行（必须完整落实 skill `pa-release`）
1. 阅读 skill **全文**，按 **工作步骤 1～6** + **达标标准** + 步骤 **7 自检**。
2. {_HANDOFF} **仅改** `handoff.release`；保留 discover/spec/design/**acLedger**。
3. 前置：全部 `sop-delivery-w*` 成功；末波 slice/check/build/acLedger 满足 gate-release-ready；**禁止**子波中途 push。
4. `release.md`：acLedger 表、MR/分支/SHA、**LandStar 对齐与 verify_later**、SSD 披露、限制项。
5. Git：lf-ssh + rule `project-access-git-workflow`；仅推有改动仓的工作分支；工作区干净；不合并默认分支。
6. SSD 稳定事实按需补写（knowledge-base rule）；无则写明未改。
7. `mr-pushed` 通过后 `submit_gate_result(pass)`；勿伪造 MR 链接。

# 产物
`release.md`、`handoff.json`

# 禁止
本节点改 main 业务凑数；假 MR；删 acLedger；强推/合并默认分支。""",
}


def build_workflow_delivery_oneshot() -> dict:
    """Child SOP (v2.4 B2): one wave per parent sop-delivery-w* invocation."""
    g_entry = read_gate("gate_segment_entry.py")
    g_build = read_gate("gate_build.py")
    g_child_guard = read_gate("gate_child_handoff_guard.py")
    nodes = [
        node_script("gate-segment-entry", "交付入口", g_entry, 80),
        node_agent(
            "build",
            "开发实现",
            "pa-build",
            200,
            "change.md",
            reject_to="build",
            max_reworks=BUILD_REJECT_MAX_REWORKS,
            max_attempts=3,
        ),
        node_script(
            "gate-build",
            "实现关卡",
            g_build,
            360,
            "build",
            max_reworks=BUILD_REJECT_MAX_REWORKS,
        ),
        node_agent(
            "check",
            "评审测试",
            "pa-check",
            520,
            "check.md",
            reject_to="build",
            max_reworks=BUILD_REJECT_MAX_REWORKS,
            max_attempts=2,
            metric="testing",
        ),
        node_script("gate-child-handoff-guard", "子流程收尾", g_child_guard, 680),
    ]
    edges = [
        edge("d0", "gate-segment-entry", "build"),
        edge("d1", "build", "gate-build"),
        edge("d2", "gate-build", "check"),
        edge("d3", "check", "gate-child-handoff-guard"),
    ]
    return workflow(
        DELIVERY_ONESHOT_WORKFLOW_ID,
        "ProjectAccess 迁移 v2（交付子流程）",
        "prep 后每波一子 Run：入口 → build → gate-build → check。",
        nodes,
        edges,
    )


def build_workflow_l(delivery_slots: int) -> dict:
    g_discover = read_gate("gate_discover.py")
    g_spec = read_gate("gate_spec.py")
    g_design = read_gate("gate_design.py")
    g_release_ready = read_gate("gate_release_ready.py")
    nodes = [
        node_agent("discover", "考古与依赖", "pa-discover", 80, "discover.md", max_attempts=2, metric="clarification"),
        node_script(
            "gate-discover",
            "考古关卡",
            g_discover,
            220,
            "discover",
            max_reworks=UPSTREAM_SCRIPT_MAX_REWORKS,
        ),
        node_agent("spec", "需求定型", "pa-spec", 360, "spec.md", max_attempts=2, metric="clarification"),
        node_script(
            "gate-spec",
            "定型关卡",
            g_spec,
            440,
            "spec",
            max_reworks=UPSTREAM_SCRIPT_MAX_REWORKS,
        ),
        node_agent(
            "design",
            "设计",
            "pa-design",
            560,
            "design.md",
            "spec",
            UPSTREAM_AGENT_MAX_REWORKS,
            2,
        ),
        node_script(
            "gate-design",
            "设计关卡",
            g_design,
            720,
            "design",
            max_reworks=UPSTREAM_SCRIPT_MAX_REWORKS,
        ),
    ]
    delivery_nodes: list[dict] = []
    delivery_edges: list[dict] = []
    x_base = 840.0
    x_step = 160.0
    for i in range(1, delivery_slots + 1):
        prep_id = f"prep-wave{i}"
        sop_id = f"sop-delivery-w{i}"
        x_prep = x_base + (i - 1) * 2 * x_step
        x_sop = x_prep + x_step
        delivery_nodes.append(
            node_script(
                prep_id,
                f"prep 波{i}",
                read_gate_prep_wave(i, max_slots=delivery_slots),
                x_prep,
            )
        )
        delivery_nodes.append(
            node_sop(
                sop_id,
                f"交付波{i}",
                DELIVERY_ONESHOT_WORKFLOW_ID,
                x_sop,
                reject_to="design",
                max_attempts=2,
                max_reworks=DELIVERY_SOP_REJECT_MAX_REWORKS,
            )
        )
        if i == 1:
            delivery_edges.append(edge("e6", "gate-design", prep_id))
        else:
            prev_sop = f"sop-delivery-w{i - 1}"
            delivery_edges.append(edge(f"e-prep-{i}", prev_sop, prep_id))
        delivery_edges.append(edge(f"e-sop-{i}", prep_id, sop_id))
    last_sop = f"sop-delivery-w{delivery_slots}"
    x_release = x_base + delivery_slots * 2 * x_step
    nodes.extend(delivery_nodes)
    nodes.append(
        node_script("gate-release-ready", "发布就绪关卡", g_release_ready, x_release)
    )
    nodes.append(
        node_agent("release", "发布", "pa-release", x_release + 120, "release.md", max_attempts=2)
    )
    delivery_edges.append(edge("e-rr", last_sop, "gate-release-ready"))
    edges = [
        edge("e1", "discover", "gate-discover"),
        edge("e2", "gate-discover", "spec"),
        edge("e3", "spec", "gate-spec"),
        edge("e4", "gate-spec", "design"),
        edge("e5", "design", "gate-design"),
        *delivery_edges,
        edge("e-rel", "gate-release-ready", "release"),
    ]
    return workflow(
        "project-access-migration-v2-l",
        "ProjectAccess 迁移 v2",
        f"澄清 → 设计 → prep×{delivery_slots} + 交付子 SOP → release。",
        nodes,
        edges,
    )


def mysql_cmd(*extra: str) -> list[str]:
    return [
        "docker",
        "exec",
        "-i",
        MYSQL_CONTAINER,
        "mysql",
        f"-u{MYSQL_USER}",
        f"-p{MYSQL_PASSWORD}",
        MYSQL_DB,
        "--default-character-set=utf8mb4",
        *extra,
    ]


def mysql_exec(sql: str) -> None:
    proc = subprocess.run(mysql_cmd(), input=sql.encode("utf-8"), capture_output=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr.decode("utf-8", errors="replace"))
        raise SystemExit(f"mysql failed: {proc.returncode}")


def mysql_scalar(sql: str) -> str:
    proc = subprocess.run(mysql_cmd("-N", "-e", sql), capture_output=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr.decode("utf-8", errors="replace"))
        raise SystemExit(f"mysql failed: {proc.returncode}")
    return proc.stdout.decode("utf-8", errors="replace").strip()


def apply_resets_agent_models() -> bool:
    v = os.environ.get("PA_APPLY_RESET_AGENT_MODELS", "").strip().lower()
    return v in ("1", "true", "yes")


def load_agent_payload(agent_id: str) -> dict | None:
    aid = agent_id.replace("'", "''")
    raw = mysql_scalar(f"SELECT payload FROM agents WHERE id='{aid}';")
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def resolve_agent_payload(spec: dict) -> dict:
    """Merge catalog agent defaults; preserve DB model unless reset env is set."""
    payload = dict(spec)
    aid = str(spec.get("id", "")).strip()
    if not apply_resets_agent_models() and aid in V2_AGENT_IDS:
        existing = load_agent_payload(aid)
        prior = str((existing or {}).get("model", "")).strip()
        if prior:
            payload["model"] = prior
    return payload


def validate_agent_models_against_codex_catalog(models_by_agent: dict[str, str]) -> None:
    raw = mysql_scalar(
        "SELECT codex_models FROM user_configs "
        "WHERE codex_models IS NOT NULL AND codex_models != '' LIMIT 1;"
    )
    if not raw:
        print("Warning: no codex_models in DB; skipping catalog check", file=sys.stderr)
        return
    catalog = {
        str(item.get("id", "")).strip()
        for item in json.loads(raw)
        if str(item.get("id", "")).strip()
    }
    missing = {aid: mid for aid, mid in models_by_agent.items() if mid not in catalog}
    if missing:
        sys.stderr.write(
            "Agent models not in discovered Codex catalog:\n"
            + json.dumps(missing, ensure_ascii=False, indent=2)
            + "\nAvailable:\n"
            + json.dumps(sorted(catalog), ensure_ascii=False, indent=2)
            + "\n"
        )
        raise SystemExit(1)


def upsert_agent(spec: dict) -> None:
    payload = resolve_agent_payload(spec)
    default_model = AGENT_MODELS.get(spec["id"], "")
    if (
        not apply_resets_agent_models()
        and payload.get("model") != spec.get("model")
        and payload.get("model") != default_model
    ):
        print(
            f"Keeping pa-* model for {spec['id']}: {payload['model']} "
            f"(catalog default {default_model or spec.get('model')})"
        )
    upsert_json("agents", spec["id"], spec["name"], payload)


def upsert_json(table: str, row_id: str, name: str | None, payload: dict) -> None:
    pl = json.dumps(payload, ensure_ascii=False)
    pl_esc = pl.replace("\\", "\\\\").replace("'", "''")
    name_sql = "NULL" if name is None else f"'{name.replace(chr(39), chr(39)+chr(39))}'"
    sql = f"""
REPLACE INTO {table} (id, name, payload, updated_at)
VALUES ('{row_id}', {name_sql}, CAST('{pl_esc}' AS JSON), NOW(3));
"""
    mysql_exec(sql)


def upsert_skill(skill_id: str, name: str, description: str, skill_md: str) -> None:
    body = skill_md.encode("utf-8")
    digest = hashlib.sha256(body).hexdigest()
    payload = {
        "id": skill_id,
        "name": name,
        "description": description,
        "projectId": "project-access",
        "updatedAt": NOW,
        "fileRefs": [
            {
                "path": "SKILL.md",
                "size": len(body),
                "sha256": digest,
                "mode": 420,
                "updatedAt": NOW,
            }
        ],
    }
    upsert_json("skills", skill_id, name, payload)
    hex_body = body.hex()
    mysql_exec(
        f"DELETE FROM skill_files WHERE skill_id='{skill_id}';"
        f"INSERT INTO skill_files (skill_id, path, content, size, sha256, unix_mode, updated_at) "
        f"VALUES ('{skill_id}', 'SKILL.md', UNHEX('{hex_body}'), {len(body)}, '{digest}', 420, NOW(3));"
    )


def upsert_rule(rule_id: str, name: str, content: str) -> None:
    payload = {
        "id": rule_id,
        "name": name,
        "projectId": PA_PROJECT_ID,
        "global": False,
        "content": content,
    }
    upsert_json("rules", rule_id, name, payload)


def workflow_references_agent(agent_id: str) -> list[str]:
    aid = agent_id.replace("'", "''")
    raw = mysql_scalar(
        f"SELECT GROUP_CONCAT(id) FROM workflows WHERE "
        f"JSON_SEARCH(payload, 'one', '{aid}', NULL, '$.nodes[*].agentId') IS NOT NULL;"
    ).strip()
    # mysql -N prints the literal "NULL" when the aggregate is SQL NULL.
    if not raw or raw.upper() == "NULL":
        return []
    return [w.strip() for w in raw.split(",") if w.strip()]


def purge_retired_pa_catalog() -> None:
    """Drop old-chain agents/skills not referenced by any workflow node."""
    deleted_agents: list[str] = []
    for aid in RETIRED_PA_AGENT_IDS:
        refs = workflow_references_agent(aid)
        if refs:
            print(f"Skip agent {aid}: still referenced by workflow(s) {refs}", file=sys.stderr)
            continue
        esc = aid.replace("'", "''")
        if mysql_scalar(f"SELECT COUNT(*) FROM agents WHERE id='{esc}';") == "0":
            continue
        mysql_exec(f"DELETE FROM agents WHERE id='{esc}';")
        deleted_agents.append(aid)

    deleted_skills: list[str] = []
    for sid in RETIRED_PA_SKILL_IDS:
        esc = sid.replace("'", "''")
        if mysql_scalar(f"SELECT COUNT(*) FROM skills WHERE id='{esc}';") == "0":
            continue
        mysql_exec(f"DELETE FROM skill_files WHERE skill_id='{esc}';")
        mysql_exec(f"DELETE FROM skills WHERE id='{esc}';")
        deleted_skills.append(sid)

    if deleted_agents:
        print(f"Removed retired agents ({len(deleted_agents)}): {', '.join(deleted_agents)}")
    if deleted_skills:
        print(f"Removed retired skills ({len(deleted_skills)}): {', '.join(deleted_skills)}")
    if not deleted_agents and not deleted_skills:
        print("Retired PA agents/skills: nothing to delete (already clean).")


def rule_title_from_markdown(content: str, rule_id: str) -> str:
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip() or rule_id
    return rule_id


def retire_obsolete_pa_workflow(workflow_id: str) -> None:
    """Rebind project-access issues off a retired SOP, then remove its workflow row."""
    old = workflow_id.replace("'", "''")
    new = DEFAULT_V2_WORKFLOW_ID.replace("'", "''")
    active = mysql_scalar(
        f"SELECT COUNT(*) FROM runs WHERE workflow_id='{old}' "
        f"AND status IN ('running','waiting');"
    )
    if active != "0":
        print(
            f"Skip retiring {workflow_id}: {active} run(s) still running/waiting",
            file=sys.stderr,
        )
        return
    n_before = mysql_scalar(
        f"SELECT COUNT(*) FROM issues WHERE project_id='{PA_PROJECT_ID}' "
        f"AND workflow_id='{old}';"
    )
    mysql_exec(
        f"UPDATE issues SET workflow_id='{new}', "
        f"payload=JSON_SET(COALESCE(payload, JSON_OBJECT()), '$.workflowId', '{new}') "
        f"WHERE project_id='{PA_PROJECT_ID}' AND workflow_id='{old}';"
    )
    mysql_exec(
        f"UPDATE issues SET payload=JSON_SET(COALESCE(payload, JSON_OBJECT()), "
        f"'$.workflowId', '{new}') WHERE project_id='{PA_PROJECT_ID}' "
        f"AND JSON_UNQUOTE(JSON_EXTRACT(payload, '$.workflowId')) = '{old}';"
    )
    exists = mysql_scalar(f"SELECT COUNT(*) FROM workflows WHERE id='{old}';")
    if exists != "0":
        mysql_exec(f"DELETE FROM workflows WHERE id='{old}';")
        print(f"Retired workflow {workflow_id} (rebound {n_before} issue(s) → {new}).")
    elif int(n_before or "0") > 0:
        print(f"Rebound {n_before} issue(s) from {workflow_id} → {new} (workflow row already gone).")


def retire_legacy_pa_workflow() -> None:
    retire_obsolete_pa_workflow(LEGACY_WORKFLOW_ID)
    retire_obsolete_pa_workflow(RETIRED_V2_S_WORKFLOW_ID)


def upsert_project_access_rules() -> None:
    if not PA_RULES_DIR.is_dir():
        return
    for path in sorted(PA_RULES_DIR.glob("*.md")):
        rule_id = path.stem
        content = path.read_text(encoding="utf-8").strip() + "\n"
        upsert_rule(rule_id, rule_title_from_markdown(content, rule_id), content)


def main() -> None:
    upsert_project_access_rules()
    agents = [
        agent("pa-discover", "考古与依赖", PROMPTS["pa-discover"], "pa-discovery"),
        agent("pa-spec", "需求定型", PROMPTS["pa-spec"], "pa-spec"),
        agent("pa-design", "设计", PROMPTS["pa-design"], "pa-design"),
        agent("pa-build", "开发实现", PROMPTS["pa-build"], "pa-build"),
        agent("pa-check", "评审测试", PROMPTS["pa-check"], "pa-check"),
        agent(
            "pa-release",
            "发布",
            PROMPTS["pa-release"],
            "pa-release",
            loop=PA_RELEASE_LOOP,
            verification=pa_release_verification(),
        ),
    ]
    resolved = {spec["id"]: resolve_agent_payload(spec)["model"] for spec in agents}
    validate_agent_models_against_codex_catalog(resolved)
    if apply_resets_agent_models():
        print("PA_APPLY_RESET_AGENT_MODELS: overwriting pa-* models from AGENT_MODELS.")
    for spec in agents:
        upsert_agent(spec)

    skills = [
        ("pa-discovery", "PA 考古", "discover 节点", "pa-discovery/SKILL.md"),
        ("pa-spec", "PA 定型", "spec 节点", "pa-spec/SKILL.md"),
        ("pa-design", "PA 设计", "design 节点", "pa-design/SKILL.md"),
        ("pa-build", "PA 实现", "build 节点", "pa-build/SKILL.md"),
        ("pa-check", "PA 评审测试", "check 节点", "pa-check/SKILL.md"),
        ("pa-release", "PA 发布", "release 节点", "pa-release/SKILL.md"),
    ]
    for sid, name, desc, rel in skills:
        upsert_skill(sid, name, desc, (CAT / "skills" / rel).read_text(encoding="utf-8"))

    purge_retired_pa_catalog()

    rule_body = (CAT / "rules" / "pa-migration-v2-core.md").read_text(encoding="utf-8")
    upsert_rule("pa-migration-v2-core", "PA 迁移 v2 公约", rule_body.strip() + "\n")

    delivery_slots = load_delivery_slot_count()
    print(f"Delivery slots (v2-l): {delivery_slots} ← delivery_config.json")

    sop_notifications = resolve_pa_workflow_notifications()
    workflows = (
        build_workflow_delivery_oneshot(),
        build_workflow_l(delivery_slots),
    )
    for wf in workflows:
        validate_pa_v2_workflow(wf, delivery_slots=delivery_slots)
        if sop_notifications and wf["id"] != DELIVERY_ONESHOT_WORKFLOW_ID:
            wf["notifications"] = list(sop_notifications)
        upsert_json("workflows", wf["id"], wf["name"], wf)
    esc = LEGACY_DELIVERY_LOOP_WORKFLOW_ID.replace("'", "''")
    mysql_exec(f"DELETE FROM workflows WHERE id='{esc}';")
    if sop_notifications:
        print(
            f"SOP notifications → feishu bot {sop_notifications[0]['botId']} "
            f"(v2-l; delivery child has no run notifications)"
        )

    mysql_exec(
        f"UPDATE projects SET payload = JSON_SET(payload, '$.workflowId', '{DEFAULT_V2_WORKFLOW_ID}') "
        f"WHERE id = '{PA_PROJECT_ID}';"
    )
    retire_legacy_pa_workflow()
    n_rules = len(list(PA_RULES_DIR.glob("*.md"))) if PA_RULES_DIR.is_dir() else 0
    print(
        f"Installed: workflow v2-l + {DELIVERY_ONESHOT_WORKFLOW_ID}, agents {', '.join(V2_AGENT_IDS)}, "
        f"v2 skills, pa-migration-v2-core, project-access rules ({n_rules}, "
        f"projectId={PA_PROJECT_ID})."
    )
    print("Default project-access workflowId → project-access-migration-v2-l")


if __name__ == "__main__":
    main()