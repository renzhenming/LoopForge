-- run_artifacts.content must store large patches and reports (see domain.RunArtifact).
-- Older installs used TEXT (~64KiB), which makes PutRun fail silently mid-run.

ALTER TABLE run_artifacts
  MODIFY COLUMN content LONGBLOB;