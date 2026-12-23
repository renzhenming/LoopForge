-- 下线旧链 ProjectAccess 角色与 skill（v2 仅保留 pa-*）
-- 应用：python3 scripts/apply-project-access-migration-new.py（含引用检查）
-- 手动执行前请确认无 workflow.nodes 仍引用下列 agent id。

DELETE FROM skill_files WHERE skill_id IN (
  'project-access-migration-analysis',
  'project-access-knowledge-base',
  'project-access-architecture-design',
  'project-access-implementation-checklist',
  'project-access-cpp-review-checklist',
  'project-access-test-traceability',
  'project-access-delivery-checklist'
);

DELETE FROM skills WHERE id IN (
  'project-access-migration-analysis',
  'project-access-knowledge-base',
  'project-access-architecture-design',
  'project-access-implementation-checklist',
  'project-access-cpp-review-checklist',
  'project-access-test-traceability',
  'project-access-delivery-checklist'
);

DELETE FROM agents WHERE id IN (
  'project-access-legacy',
  'project-access-dependency-probe',
  'project-access-architect',
  'generic-backend-delivery-clarify',
  'generic-backend-delivery-implement',
  'generic-backend-delivery-review',
  'generic-backend-delivery-test',
  'generic-backend-delivery-deliver',
  'generic-backend-delivery-mr'
);