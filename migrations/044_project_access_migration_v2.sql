-- ProjectAccess 迁移 SOP v2（双流程 + handoff.json 单契约）
-- 应用：python3 scripts/apply-project-access-migration-v2.py
-- 本 SQL 仅切换项目默认 SOP（catalog 由脚本写入 agents/workflows/skills/rules）。

UPDATE projects
SET payload = JSON_SET(payload, '$.workflowId', 'project-access-migration-v2-l')
WHERE id = 'project-access'
  AND JSON_UNQUOTE(JSON_EXTRACT(payload, '$.workflowId')) = 'project-access-backend-delivery';