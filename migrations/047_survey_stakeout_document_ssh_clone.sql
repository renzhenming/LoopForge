-- 知识库仓 SurveyStakeoutDocument 改为 SSH clone，与 main/LandStar8 一致，
-- 以便 Run 内通过 lf-ssh + GIT_SSH_COMMAND 推送（不依赖 Agent shell 的 GitHub HTTPS Token）。
UPDATE repositories
SET payload = JSON_SET(
  JSON_SET(
    JSON_SET(payload, '$.cloneUrl', 'git@github.com:renzhenming/SurveyStakeoutDocument.git'),
    '$.provider', 'ssh'
  ),
  '$.updatedAt', DATE_FORMAT(NOW(3), '%Y-%m-%dT%H:%i:%s.000Z')
),
updated_at = NOW(3)
WHERE id = 'repo-1796199275685949336'
  AND JSON_UNQUOTE(JSON_EXTRACT(payload, '$.cloneUrl')) = 'https://github.com/renzhenming/SurveyStakeoutDocument.git';