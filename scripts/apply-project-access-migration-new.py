#!/usr/bin/env python3
"""Install ProjectAccess migration SOP (project-access-migration-new).

Sets project-access default workflow, retires v2 workflows/agents/skills/rules.
Run: python3 scripts/apply-project-access-migration-new.py
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAT = ROOT / "catalog" / "project-access-migration-new"
PA_RULES_DIR = ROOT / "catalog" / "project-access" / "rules"

NEW_WORKFLOW_ID = "project-access-migration-new"
NEW_AGENT_IDS = (
    "pa-new-clarify",
    "pa-new-plan",
    "pa-new-build",
    "pa-new-review",
    "pa-new-ship",
)
NEW_HANDBOOK = "pa-new-handbook"
NEW_LANDSTAR = "pa-new-landstar"
PA_PROJECT_ID = "project-access"
PA_EXECUTOR = "codex"

MYSQL_CONTAINER = "loopforge-mysql-1"
MYSQL_USER = "loopforge"
MYSQL_DB = "loopforge"
MYSQL_PASSWORD = os.environ.get(
    "LOOPFORGE_MYSQL_PASSWORD", "5641c554c05337dfe71f2777ed68b6b39ee9d0d2f99a6c40"
)

PUBLIC_RULE = "public-engineering-project-access"
PARITY_RULE = "project-access-migration-parity"
KB_RULE = "project-access-knowledge-base"

RULES_CPP_STRUCTURE = [
    "project-access-core-chain",
    "project-access-cpp-pimpl-data",
    "project-access-cpp-param-passing",
    "project-access-cpp-minimal-exposure",
    "project-access-cpp-include-minimal-exposure",
    "project-access-table-repository-access",
    "project-access-tool-class-migration",
]
RULES_IMPLEMENT = [
    PUBLIC_RULE,
    PARITY_RULE,
    *RULES_CPP_STRUCTURE,
    "project-access-util-first",
    "project-access-build-scope",
    "project-access-execution-logging",
    "project-access-code-readability",
    "project-access-git-workflow",
]
RULES_REVIEW = [
    NEW_HANDBOOK,
    NEW_LANDSTAR,
    PUBLIC_RULE,
    PARITY_RULE,
    *RULES_CPP_STRUCTURE,
    "project-access-util-first",
    "project-access-build-scope",
    "project-access-code-readability",
]

AGENT_RULES: dict[str, list[str]] = {
    "pa-new-clarify": [
        NEW_HANDBOOK,
        PUBLIC_RULE,
        PARITY_RULE,
        KB_RULE,
        "project-access-execution-logging",
    ],
    "pa-new-plan": [
        NEW_HANDBOOK,
        PUBLIC_RULE,
        PARITY_RULE,
        KB_RULE,
        "project-access-core-chain",
    ],
    "pa-new-build": [NEW_HANDBOOK, NEW_LANDSTAR, *RULES_IMPLEMENT],
    "pa-new-review": RULES_REVIEW,
    "pa-new-ship": [
        NEW_HANDBOOK,
        NEW_LANDSTAR,
        PUBLIC_RULE,
        KB_RULE,
        "project-access-git-workflow",
    ],
}

PA_PRIMARY_SKILL = {
    "pa-new-clarify": "pa-new-clarify",
    "pa-new-plan": "pa-new-plan",
    "pa-new-build": "pa-new-build",
    "pa-new-review": "pa-new-review",
    "pa-new-ship": "pa-new-ship",
}

# 澄清/方案阶段检索个人知识库（飞书等连接器）；与节点级「关联知识库」取并集。
AGENT_KNOWLEDGE_BASE = frozenset({"pa-new-clarify", "pa-new-plan"})

AGENT_MODELS = {
    "pa-new-clarify": "deepseek-v4.1-flash",
    "pa-new-plan": "gpt-6.1-terra",
    "pa-new-build": "qwen4-max",
    "pa-new-review": "gpt-6.1-terra",
    "pa-new-ship": "glm-5.3-flash",
}

PA_SHIP_LOOP = {
    "enabled": True,
    "maxIterations": 2,
    "exitCondition": "all_gates_pass",
    "onExhausted": "human",
}

NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
PLAN_REJECT_MAX = 3
REVIEW_REJECT_MAX = 2
BUILD_STAGE_IDS = ("scaffold", "core-flow", "implementation", "hardening")

# v2 / legacy agents removed after retiring old workflows (see purge_v2_catalog).
RETIRED_V2_AGENT_IDS = (
    "pa-discover",
    "pa-spec",
    "pa-design",
    "pa-build",
    "pa-release",
    "pa-check",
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

RETIRED_V2_SKILL_IDS = (
    "pa-discovery",
    "pa-spec",
    "pa-design",
    "pa-build",
    "pa-release",
    "pa-check",
    "project-access-migration-analysis",
    "project-access-knowledge-base",
    "project-access-architecture-design",
    "project-access-implementation-checklist",
    "project-access-cpp-review-checklist",
    "project-access-test-traceability",
    "project-access-delivery-checklist",
)

ACTIVE_PA_SKILL_IDS = frozenset(PA_PRIMARY_SKILL.values())

RETIRED_V2_RULE_IDS = (
    "pa-migration-v2-core",
    "pa-sop-runtime",
    "pa-landstar-alignment",
)

RETIRED_WORKFLOW_IDS = (
    "project-access-migration-v2-staged",
    "project-access-migration-v2-s",
    "project-access-migration-v2-l",
    "project-access-migration-v2-delivery-oneshot",
    "project-access-migration-v2-delivery",
    "project-access-backend-delivery",
)


def thin_prompt(label: str, skill_id: str, artifacts: str, *, tail: str = "") -> str:
    body = f"""# 节点
你是【新】ProjectAccess 迁移流水线的 **{label}**。

Read skill `{skill_id}` 全文；遵守 rule **`{NEW_HANDBOOK}`**（build/ship 另读 **`{NEW_LANDSTAR}`**）。未达标不得 `submit_gate_result`。

意见：
{{{{feedback}}}}

产物：{artifacts}。"""
    if tail:
        body += "\n\n" + tail
    return body + "\n"


PROMPTS = {
    "pa-new-clarify": thin_prompt(
        "【新】澄清",
        "pa-new-clarify",
        "`clarify.md`、`handoff.json`",
    ),
    "pa-new-plan": thin_prompt(
        "【新】方案",
        "pa-new-plan",
        "`plan.md`、`handoff.json`",
        tail="每个 acceptance.id 必须被 checklist 引用；路径闭不上 → rework(clarify)。",
    ),
    "pa-new-build": thin_prompt(
        "【新】实现（分段）",
        "pa-new-build",
        "`change.md`、`handoff.json`",
        tail="当前阶段 = 节点 id；仅 hardening 可 `build.status=done` 并写全单 checklistResults。",
    ),
    "pa-new-review": thin_prompt(
        "【新】审阅",
        "pa-new-review",
        "`review.md`、`handoff.json`",
        tail="只读评审；blocking → rework(hardening)。`review.verdict=pass` 才可 pass。禁止 push。",
    ),
    "pa-new-ship": thin_prompt(
        "【新】交付",
        "pa-new-ship",
        "`release.md`、`handoff.json`",
        tail="须 `review.verdict=pass`。已有 MR：{{existingMR}}。",
    ),
}


def read_mr_pushed_gate() -> str:
    path = CAT / "gates" / "mr_pushed_gate.sh"
    return path.read_text(encoding="utf-8").strip()


def ship_verification() -> list[dict]:
    return [
        {
            "id": "mr-pushed",
            "mode": "command",
            "name": "改动已提交并推送",
            "stage": "after_execution",
            "commands": [read_mr_pushed_gate()],
            "required": True,
            "onFailure": "loop",
            "executionScope": "run",
        },
    ]


def agent_spec(aid: str, name: str, prompt: str, skill_id: str, **extra) -> dict:
    body = {
        "id": aid,
        "name": name,
        "version": 1,
        "projectId": PA_PROJECT_ID,
        "executorId": PA_EXECUTOR,
        "model": AGENT_MODELS[aid],
        "rules": AGENT_RULES[aid],
        "skills": [skill_id],
        "prompt": prompt,
        "loop": {
            "enabled": False,
            "maxIterations": 3,
            "exitCondition": "all_gates_pass",
            "onExhausted": "fail",
        },
    }
    if aid in AGENT_KNOWLEDGE_BASE:
        body["knowledgeBase"] = True
    body.update(extra)
    return body


def node_agent(
    nid: str,
    name: str,
    agent_id: str,
    x: float,
    md: str,
    *,
    reject_to: str | None = None,
    max_reworks: int = 0,
    report_name: str | None = None,
    metric: str | None = None,
    node_prompt: str | None = None,
    stage: str | None = None,
) -> dict:
    rn = report_name or md.replace(".md", "")
    n = {
        "id": nid,
        "name": name,
        "type": "agent",
        "agentId": agent_id,
        "maxAttempts": 2,
        "maxReworks": max_reworks,
        "metricStage": metric
        or ("clarification" if nid in ("clarify", "plan") else "development"),
        "position": {"x": x, "y": 180},
        "artifactOutputs": [
            {
                "name": "handoff",
                "path": "handoff.json",
                "mediaType": "application/json",
                "required": True,
            },
            {
                "name": rn,
                "path": md,
                "mediaType": "text/markdown",
                "required": True,
            },
        ],
    }
    if reject_to:
        n["rejectTo"] = reject_to
        n["onFailure"] = "reject"
    if node_prompt:
        n["nodePrompt"] = node_prompt
    if stage:
        n["stage"] = stage
    return n


def edge(eid: str, src: str, dst: str) -> dict:
    return {"id": eid, "source": src, "target": dst, "when": "success"}


def build_workflow_new() -> dict:
    nodes = [
        node_agent("clarify", "【新】澄清", "pa-new-clarify", 120, "clarify.md"),
        node_agent(
            "plan",
            "【新】方案",
            "pa-new-plan",
            360,
            "plan.md",
            reject_to="clarify",
            max_reworks=PLAN_REJECT_MAX,
        ),
    ]
    edges = [edge("e1", "clarify", "plan")]
    stage_x = {
        "scaffold": 560,
        "core-flow": 760,
        "implementation": 960,
        "hardening": 1160,
    }
    previous = "plan"
    labels = {
        "scaffold": "【新】实现·骨架",
        "core-flow": "【新】实现·主链",
        "implementation": "【新】实现·补全",
        "hardening": "【新】实现·收尾",
    }
    for stage_id, x in stage_x.items():
        nodes.append(
            node_agent(
                stage_id,
                labels[stage_id],
                "pa-new-build",
                x,
                "change.md",
                report_name=f"change-{stage_id}",
                stage=stage_id,
                node_prompt=(
                    f"当前阶段：{stage_id}。只完成 plan.stages 中 stageId={stage_id} 的 checklistIds；"
                    "规程见 pa-new-build SKILL.md。更新 build.currentStage 与本段 stageResults；重生 change.md。"
                ),
            )
        )
        edges.append(edge(f"e-{stage_id}", previous, stage_id))
        previous = stage_id
    nodes.append(
        node_agent(
            "review",
            "【新】审阅",
            "pa-new-review",
            1360,
            "review.md",
            reject_to="hardening",
            max_reworks=REVIEW_REJECT_MAX,
            metric="review",
        )
    )
    edges.append(edge("e-review", previous, "review"))
    nodes.append(node_agent("ship", "【新】交付", "pa-new-ship", 1560, "release.md"))
    edges.append(edge("e-ship", "review", "ship"))
    return {
        "id": NEW_WORKFLOW_ID,
        "name": "ProjectAccess 迁移（澄清→交付）",
        "version": 1,
        "revision": next_workflow_revision(NEW_WORKFLOW_ID),
        "status": "published",
        "projectId": PA_PROJECT_ID,
        "description": "澄清 → 方案 → scaffold/core-flow/implementation/hardening → 交付。见 DESIGN.md",
        "sandboxProfileId": "project-access-sandbox-dev",
        "nodes": nodes,
        "edges": edges,
        "updatedAt": NOW,
    }


def validate_workflow(wf: dict) -> None:
    if wf["id"] != NEW_WORKFLOW_ID:
        raise SystemExit(f"unexpected workflow id {wf['id']!r}")
    nodes = {n["id"]: n for n in wf["nodes"]}
    for e in wf["edges"]:
        if e.get("when") != "success":
            raise SystemExit("only success edges supported")
    for nid, node in nodes.items():
        if node.get("type") == "script" or nid.startswith("gate-"):
            raise SystemExit(f"script/gate node not allowed: {nid}")
    expected = ["clarify", "plan", *BUILD_STAGE_IDS, "review", "ship"]
    if [n["id"] for n in wf["nodes"]] != expected:
        raise SystemExit(f"node order drift: {[n['id'] for n in wf['nodes']]}")
    if nodes["plan"].get("rejectTo") != "clarify":
        raise SystemExit("plan.rejectTo must be clarify")
    if nodes["review"].get("rejectTo") != "hardening":
        raise SystemExit("review.rejectTo must be hardening")
    for sid in BUILD_STAGE_IDS:
        if nodes[sid].get("agentId") != "pa-new-build":
            raise SystemExit(f"{sid} must use pa-new-build")
    catalog_rules = all_catalog_rule_ids()
    for aid in NEW_AGENT_IDS:
        for rid in AGENT_RULES[aid]:
            if rid not in catalog_rules:
                raise SystemExit(f"{aid} references unknown rule {rid!r}")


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


def next_workflow_revision(wf_id: str) -> int:
    esc = wf_id.replace("'", "''")
    cur = mysql_scalar(
        f"SELECT JSON_UNQUOTE(JSON_EXTRACT(payload, '$.revision')) FROM workflows WHERE id='{esc}';"
    )
    try:
        return max(1, int(cur or 0) + 1)
    except ValueError:
        return 1


def upsert_json(table: str, row_id: str, name: str | None, payload: dict) -> None:
    pl = json.dumps(payload, ensure_ascii=False)
    pl_esc = pl.replace("\\", "\\\\").replace("'", "''")
    name_sql = "NULL" if name is None else f"'{name.replace(chr(39), chr(39)+chr(39))}'"
    sql = f"""
REPLACE INTO {table} (id, name, payload, updated_at)
VALUES ('{row_id}', {name_sql}, CAST('{pl_esc}' AS JSON), NOW(3));
"""
    mysql_exec(sql)


def rule_title(content: str, rule_id: str) -> str:
    for line in content.splitlines():
        s = line.strip()
        if s.startswith("#"):
            return s.lstrip("#").strip() or rule_id
    return rule_id


def upsert_rule(rule_id: str, name: str, content: str) -> None:
    upsert_json(
        "rules",
        rule_id,
        name,
        {
            "id": rule_id,
            "name": name,
            "projectId": PA_PROJECT_ID,
            "global": False,
            "content": content,
        },
    )


def upsert_skill(skill_id: str, name: str, description: str, skill_md: str) -> None:
    """Match v2 apply + CatalogRepo: payload.fileRefs + skill_files binary rows."""
    body = skill_md.encode("utf-8")
    digest = hashlib.sha256(body).hexdigest()
    file_refs = [
        {
            "path": "SKILL.md",
            "size": len(body),
            "sha256": digest,
            "mode": 420,
            "updatedAt": NOW,
        }
    ]
    payload = {
        "id": skill_id,
        "name": name,
        "description": description,
        "projectId": PA_PROJECT_ID,
        "updatedAt": NOW,
        "fileRefs": file_refs,
    }
    upsert_json("skills", skill_id, name, payload)
    sid = skill_id.replace("'", "''")
    mysql_exec(
        f"DELETE FROM skill_files WHERE skill_id='{sid}';"
        "INSERT INTO skill_files (skill_id, path, content, size, sha256, unix_mode, updated_at) "
        f"VALUES ('{sid}', 'SKILL.md', UNHEX('{body.hex()}'), {len(body)}, '{digest}', 420, NOW(3));"
    )


def upsert_project_access_rules() -> None:
    for path in sorted(PA_RULES_DIR.glob("*.md")):
        rid = path.stem
        content = path.read_text(encoding="utf-8").strip() + "\n"
        upsert_rule(rid, rule_title(content, rid), content)


def upsert_new_rules() -> None:
    for path in sorted((CAT / "rules").glob("*.md")):
        rid = path.stem
        content = path.read_text(encoding="utf-8").strip() + "\n"
        upsert_rule(rid, rule_title(content, rid), content)


def all_catalog_rule_ids() -> set[str]:
    ids = {p.stem for p in PA_RULES_DIR.glob("*.md")} if PA_RULES_DIR.is_dir() else set()
    ids |= {p.stem for p in (CAT / "rules").glob("*.md")}
    return ids


def agent_row_exists(agent_id: str) -> bool:
    esc = agent_id.replace("'", "''")
    return mysql_scalar(f"SELECT COUNT(*) FROM agents WHERE id='{esc}';") != "0"


def load_agent_field(agent_id: str, field: str) -> str | None:
    esc = agent_id.replace("'", "''")
    raw = mysql_scalar(
        f"SELECT JSON_UNQUOTE(JSON_EXTRACT(payload, '$.{field}')) FROM agents WHERE id='{esc}';"
    )
    if not raw or raw.upper() == "NULL":
        return None
    t = raw.strip()
    return t or None


def apply_resets_models() -> bool:
    return os.environ.get("PA_APPLY_RESET_AGENT_MODELS", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def upsert_agent(spec: dict) -> None:
    payload = dict(spec)
    aid = spec["id"]
    if aid in NEW_AGENT_IDS and not apply_resets_models() and agent_row_exists(aid):
        for key in ("model", "effort"):
            kept = load_agent_field(aid, key)
            if kept:
                payload[key] = kept
            else:
                payload.pop(key, None)
    upsert_json("agents", aid, spec["name"], payload)


def workflow_references_agent(agent_id: str) -> list[str]:
    aid = agent_id.replace("'", "''")
    raw = mysql_scalar(
        f"SELECT GROUP_CONCAT(id) FROM workflows WHERE "
        f"JSON_SEARCH(payload, 'one', '{aid}', NULL, '$.nodes[*].agentId') IS NOT NULL;"
    ).strip()
    if not raw or raw.upper() == "NULL":
        return []
    return [w.strip() for w in raw.split(",") if w.strip()]


def retire_obsolete_workflow(workflow_id: str) -> None:
    """Rebind project-access issues off a retired SOP, then remove its workflow row."""
    if workflow_id == NEW_WORKFLOW_ID:
        return
    old = workflow_id.replace("'", "''")
    new = NEW_WORKFLOW_ID.replace("'", "''")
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
        print(f"Retired workflow {workflow_id} (rebound {n_before} issue(s) → {NEW_WORKFLOW_ID}).")
    elif int(n_before or "0") > 0:
        print(
            f"Rebound {n_before} issue(s) from {workflow_id} → {NEW_WORKFLOW_ID} "
            "(workflow row already gone)."
        )


def purge_v2_catalog() -> None:
    """Drop v2/legacy agents, skills, and v2-only rules not used by the new SOP."""
    deleted_agents: list[str] = []
    for aid in RETIRED_V2_AGENT_IDS:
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
    for sid in RETIRED_V2_SKILL_IDS:
        esc = sid.replace("'", "''")
        if mysql_scalar(f"SELECT COUNT(*) FROM skills WHERE id='{esc}';") == "0":
            continue
        mysql_exec(f"DELETE FROM skill_files WHERE skill_id='{esc}';")
        mysql_exec(f"DELETE FROM skills WHERE id='{esc}';")
        deleted_skills.append(sid)

    deleted_rules: list[str] = []
    for rid in RETIRED_V2_RULE_IDS:
        esc = rid.replace("'", "''")
        if mysql_scalar(f"SELECT COUNT(*) FROM rules WHERE id='{esc}';") == "0":
            continue
        mysql_exec(f"DELETE FROM rules WHERE id='{esc}';")
        deleted_rules.append(rid)

    if deleted_agents:
        print(f"Removed retired agents ({len(deleted_agents)}): {', '.join(deleted_agents)}")
    if deleted_skills:
        print(f"Removed retired skills ({len(deleted_skills)}): {', '.join(deleted_skills)}")
    if deleted_rules:
        print(f"Removed v2 rules ({len(deleted_rules)}): {', '.join(deleted_rules)}")
    orphan_skills = purge_orphan_project_access_skills()

    if (
        not deleted_agents
        and not deleted_skills
        and not deleted_rules
        and not orphan_skills
    ):
        print("Retired v2 catalog: nothing to delete (already clean).")


def purge_orphan_project_access_skills() -> list[str]:
    """Remove project-access skills not bound to the new SOP (safety net after renames)."""
    esc_proj = PA_PROJECT_ID.replace("'", "''")
    raw = mysql_scalar(
        f"SELECT GROUP_CONCAT(id) FROM skills WHERE "
        f"JSON_UNQUOTE(JSON_EXTRACT(payload, '$.projectId')) = '{esc_proj}';"
    )
    if not raw or raw.upper() == "NULL":
        return []
    removed: list[str] = []
    for sid in [s.strip() for s in raw.split(",") if s.strip()]:
        if sid in ACTIVE_PA_SKILL_IDS:
            continue
        esc = sid.replace("'", "''")
        mysql_exec(f"DELETE FROM skill_files WHERE skill_id='{esc}';")
        mysql_exec(f"DELETE FROM skills WHERE id='{esc}';")
        removed.append(sid)
    if removed:
        print(f"Removed orphan project-access skills ({len(removed)}): {', '.join(removed)}")
    return removed


def resolve_notifications() -> list[dict]:
    bot = os.environ.get("PA_NOTIFICATION_BOT_ID", "").strip()
    if not bot:
        bot = mysql_scalar(
            "SELECT id FROM notification_bots "
            f"WHERE project_id='{PA_PROJECT_ID}' AND enabled=1 AND channel='feishu' "
            "LIMIT 1;"
        )
    if not bot:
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


def main() -> None:
    upsert_project_access_rules()
    upsert_new_rules()
    validate_workflow(build_workflow_new())

    agents = [
        agent_spec(
            "pa-new-clarify",
            "【新】澄清",
            PROMPTS["pa-new-clarify"],
            "pa-new-clarify",
        ),
        agent_spec("pa-new-plan", "【新】方案", PROMPTS["pa-new-plan"], "pa-new-plan"),
        agent_spec("pa-new-build", "【新】实现", PROMPTS["pa-new-build"], "pa-new-build"),
        agent_spec(
            "pa-new-review",
            "【新】审阅",
            PROMPTS["pa-new-review"],
            "pa-new-review",
        ),
        agent_spec(
            "pa-new-ship",
            "【新】交付",
            PROMPTS["pa-new-ship"],
            "pa-new-ship",
            loop=PA_SHIP_LOOP,
            verification=ship_verification(),
        ),
    ]
    for spec in agents:
        upsert_agent(spec)

    skills = [
        ("pa-new-clarify", "【新】澄清", "clarify 节点", "pa-new-clarify/SKILL.md"),
        ("pa-new-plan", "【新】方案", "plan 节点", "pa-new-plan/SKILL.md"),
        ("pa-new-build", "【新】实现", "build 节点", "pa-new-build/SKILL.md"),
        ("pa-new-review", "【新】审阅", "review 节点", "pa-new-review/SKILL.md"),
        ("pa-new-ship", "【新】交付", "ship 节点", "pa-new-ship/SKILL.md"),
    ]
    for sid, name, desc, rel in skills:
        upsert_skill(sid, name, desc, (CAT / "skills" / rel).read_text(encoding="utf-8"))

    wf = build_workflow_new()
    notes = resolve_notifications()
    if notes:
        wf["notifications"] = notes
    upsert_json("workflows", wf["id"], wf["name"], wf)

    mysql_exec(
        f"UPDATE projects SET payload = JSON_SET(payload, '$.workflowId', '{NEW_WORKFLOW_ID}') "
        f"WHERE id = '{PA_PROJECT_ID}';"
    )
    for retired_wf in RETIRED_WORKFLOW_IDS:
        retire_obsolete_workflow(retired_wf)
    purge_v2_catalog()

    print(
        f"Installed workflow {NEW_WORKFLOW_ID} (revision {wf['revision']}), "
        f"agents {', '.join(NEW_AGENT_IDS)}."
    )
    print(f"Default project-access workflowId → {NEW_WORKFLOW_ID}")


if __name__ == "__main__":
    main()