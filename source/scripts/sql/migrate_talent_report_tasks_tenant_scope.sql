-- Idempotent tenant-scope upgrade for an existing report task table.
-- Compatible with MySQL and MariaDB versions that do not support
-- ALTER TABLE ... ADD COLUMN/INDEX IF NOT EXISTS.

SET @tenant_column_exists = (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'lengjing'
      AND TABLE_NAME = 'ylt_talent_report_tasks'
      AND COLUMN_NAME = 'tenant_id'
);
SET @tenant_column_sql = IF(
    @tenant_column_exists = 0,
    'ALTER TABLE lengjing.ylt_talent_report_tasks ADD COLUMN tenant_id VARCHAR(128) NOT NULL DEFAULT ''default'' AFTER report_id',
    'SELECT 1'
);
PREPARE tenant_column_stmt FROM @tenant_column_sql;
EXECUTE tenant_column_stmt;
DEALLOCATE PREPARE tenant_column_stmt;

SET @owner_column_exists = (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'lengjing'
      AND TABLE_NAME = 'ylt_talent_report_tasks'
      AND COLUMN_NAME = 'owner_id'
);
SET @owner_column_sql = IF(
    @owner_column_exists = 0,
    'ALTER TABLE lengjing.ylt_talent_report_tasks ADD COLUMN owner_id VARCHAR(128) NOT NULL DEFAULT '''' AFTER tenant_id',
    'SELECT 1'
);
PREPARE owner_column_stmt FROM @owner_column_sql;
EXECUTE owner_column_stmt;
DEALLOCATE PREPARE owner_column_stmt;

UPDATE lengjing.ylt_talent_report_tasks
SET tenant_id = 'default'
WHERE tenant_id = '';

SET @tenant_updated_index_exists = (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'lengjing'
      AND TABLE_NAME = 'ylt_talent_report_tasks'
      AND INDEX_NAME = 'idx_tenant_updated'
);
SET @tenant_updated_index_sql = IF(
    @tenant_updated_index_exists = 0,
    'ALTER TABLE lengjing.ylt_talent_report_tasks ADD INDEX idx_tenant_updated (tenant_id, updated_at)',
    'SELECT 1'
);
PREPARE tenant_updated_index_stmt FROM @tenant_updated_index_sql;
EXECUTE tenant_updated_index_stmt;
DEALLOCATE PREPARE tenant_updated_index_stmt;

SET @tenant_selection_index_exists = (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'lengjing'
      AND TABLE_NAME = 'ylt_talent_report_tasks'
      AND INDEX_NAME = 'idx_tenant_selection'
);
SET @tenant_selection_index_sql = IF(
    @tenant_selection_index_exists = 0,
    'ALTER TABLE lengjing.ylt_talent_report_tasks ADD INDEX idx_tenant_selection (tenant_id, selection_key)',
    'SELECT 1'
);
PREPARE tenant_selection_index_stmt FROM @tenant_selection_index_sql;
EXECUTE tenant_selection_index_stmt;
DEALLOCATE PREPARE tenant_selection_index_stmt;

SET @tenant_owner_index_exists = (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'lengjing'
      AND TABLE_NAME = 'ylt_talent_report_tasks'
      AND INDEX_NAME = 'idx_tenant_owner_updated'
);
SET @tenant_owner_index_sql = IF(
    @tenant_owner_index_exists = 0,
    'ALTER TABLE lengjing.ylt_talent_report_tasks ADD INDEX idx_tenant_owner_updated (tenant_id, owner_id, updated_at)',
    'SELECT 1'
);
PREPARE tenant_owner_index_stmt FROM @tenant_owner_index_sql;
EXECUTE tenant_owner_index_stmt;
DEALLOCATE PREPARE tenant_owner_index_stmt;
