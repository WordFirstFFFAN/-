-- Idempotent database lease and retry-attempt upgrade for report tasks.
-- Run with a migration account after the three snapshot tables exist.

SET @run_token_column_exists = (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'lengjing'
      AND TABLE_NAME = 'ylt_talent_report_tasks'
      AND COLUMN_NAME = 'run_token'
);
SET @run_token_column_sql = IF(
    @run_token_column_exists = 0,
    'ALTER TABLE lengjing.ylt_talent_report_tasks ADD COLUMN run_token VARCHAR(64) NOT NULL DEFAULT '''' AFTER report_url',
    'SELECT 1'
);
PREPARE run_token_column_stmt FROM @run_token_column_sql;
EXECUTE run_token_column_stmt;
DEALLOCATE PREPARE run_token_column_stmt;

SET @run_lease_column_exists = (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'lengjing'
      AND TABLE_NAME = 'ylt_talent_report_tasks'
      AND COLUMN_NAME = 'run_lease_until'
);
SET @run_lease_column_sql = IF(
    @run_lease_column_exists = 0,
    'ALTER TABLE lengjing.ylt_talent_report_tasks ADD COLUMN run_lease_until DATETIME NULL AFTER run_token',
    'SELECT 1'
);
PREPARE run_lease_column_stmt FROM @run_lease_column_sql;
EXECUTE run_lease_column_stmt;
DEALLOCATE PREPARE run_lease_column_stmt;

SET @attempt_count_column_exists = (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'lengjing'
      AND TABLE_NAME = 'ylt_talent_report_task_items'
      AND COLUMN_NAME = 'attempt_count'
);
SET @attempt_count_column_sql = IF(
    @attempt_count_column_exists = 0,
    'ALTER TABLE lengjing.ylt_talent_report_task_items ADD COLUMN attempt_count INT UNSIGNED NOT NULL DEFAULT 0 AFTER status',
    'SELECT 1'
);
PREPARE attempt_count_column_stmt FROM @attempt_count_column_sql;
EXECUTE attempt_count_column_stmt;
DEALLOCATE PREPARE attempt_count_column_stmt;

SET @run_lease_index_exists = (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'lengjing'
      AND TABLE_NAME = 'ylt_talent_report_tasks'
      AND INDEX_NAME = 'idx_status_run_lease'
);
SET @run_lease_index_sql = IF(
    @run_lease_index_exists = 0,
    'ALTER TABLE lengjing.ylt_talent_report_tasks ADD INDEX idx_status_run_lease (status, run_lease_until)',
    'SELECT 1'
);
PREPARE run_lease_index_stmt FROM @run_lease_index_sql;
EXECUTE run_lease_index_stmt;
DEALLOCATE PREPARE run_lease_index_stmt;
