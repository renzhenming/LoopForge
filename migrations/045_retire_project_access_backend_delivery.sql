-- 下线 ProjectAccess 旧 SOP：project-access-backend-delivery
-- 前置：无该 workflow 上 running/waiting 的 run；catalog 已由 v2 接管。
-- 应用：python3 scripts/apply-project-access-migration-v2.py（推荐，含改绑 + 删 workflow）
-- 或仅执行本 SQL（改绑后可在 Studio 删除 workflow，或由脚本 DELETE）。

SET @wf_old = 'project-access-backend-delivery';
SET @wf_new = 'project-access-migration-v2-l';

UPDATE issues
SET workflow_id = @wf_new,
    payload = JSON_SET(COALESCE(payload, JSON_OBJECT()), '$.workflowId', @wf_new)
WHERE project_id = 'project-access'
  AND workflow_id = @wf_old;

UPDATE issues
SET payload = JSON_SET(COALESCE(payload, JSON_OBJECT()), '$.workflowId', @wf_new)
WHERE project_id = 'project-access'
  AND JSON_UNQUOTE(JSON_EXTRACT(payload, '$.workflowId')) = @wf_old;

DELETE FROM workflows WHERE id = @wf_old;