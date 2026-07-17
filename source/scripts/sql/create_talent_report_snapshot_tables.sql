-- Talent demand report snapshot storage.
-- Run this file with a migration account. The application account only needs
-- SELECT/INSERT/UPDATE/DELETE on these three tables.

CREATE TABLE IF NOT EXISTS lengjing.ylt_talent_report_tasks (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    report_id VARCHAR(64) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL DEFAULT 'default',
    owner_id VARCHAR(128) NOT NULL DEFAULT '',
    user_id VARCHAR(128) NOT NULL DEFAULT '' COMMENT 'legacy compatibility only',
    selection_key CHAR(64) NOT NULL,
    selection_json JSON NULL,
    title VARCHAR(255) NOT NULL DEFAULT '',
    major_label VARCHAR(255) NOT NULL DEFAULT '',
    grade_label VARCHAR(64) NOT NULL DEFAULT '',
    region_label VARCHAR(255) NOT NULL DEFAULT '',
    position_label VARCHAR(512) NOT NULL DEFAULT '',
    status VARCHAR(32) NOT NULL DEFAULT 'generating',
    progress INT NOT NULL DEFAULT 0,
    completed_steps INT NOT NULL DEFAULT 0,
    processed_steps INT NOT NULL DEFAULT 0,
    total_steps INT NOT NULL DEFAULT 0,
    current_step VARCHAR(255) NOT NULL DEFAULT '',
    error_message TEXT NULL,
    report_url TEXT NULL,
    run_token VARCHAR(64) NOT NULL DEFAULT '',
    run_lease_until DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    completed_at DATETIME NULL,
    UNIQUE KEY uk_report_id (report_id),
    KEY idx_tenant_updated (tenant_id, updated_at),
    KEY idx_tenant_selection (tenant_id, selection_key),
    KEY idx_tenant_owner_updated (tenant_id, owner_id, updated_at),
    KEY idx_status_run_lease (status, run_lease_until)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS lengjing.ylt_talent_report_task_items (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    report_id VARCHAR(64) NOT NULL,
    item_key VARCHAR(128) NOT NULL,
    label VARCHAR(255) NOT NULL DEFAULT '',
    method VARCHAR(12) NOT NULL DEFAULT 'GET',
    url TEXT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    attempt_count INT UNSIGNED NOT NULL DEFAULT 0,
    error_message TEXT NULL,
    started_at DATETIME NULL,
    finished_at DATETIME NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_report_item (report_id, item_key),
    KEY idx_report_status (report_id, status),
    CONSTRAINT fk_talent_report_item_task
        FOREIGN KEY (report_id) REFERENCES lengjing.ylt_talent_report_tasks (report_id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS lengjing.ylt_talent_report_task_payloads (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    report_id VARCHAR(64) NOT NULL,
    item_key VARCHAR(128) NOT NULL,
    payload_blob MEDIUMBLOB NOT NULL,
    content_encoding VARCHAR(32) NOT NULL DEFAULT 'zlib',
    content_type VARCHAR(128) NOT NULL DEFAULT 'application/json',
    payload_sha256 CHAR(64) NOT NULL,
    uncompressed_bytes BIGINT UNSIGNED NOT NULL,
    compressed_bytes BIGINT UNSIGNED NOT NULL,
    schema_version INT UNSIGNED NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_report_payload (report_id, item_key),
    KEY idx_report_payload_updated (report_id, updated_at),
    CONSTRAINT fk_talent_report_payload_item
        FOREIGN KEY (report_id, item_key)
        REFERENCES lengjing.ylt_talent_report_task_items (report_id, item_key)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tasks created by the earlier query-ledger implementation have no payloads.
-- They must be regenerated before the snapshot-only report page can open them.
UPDATE lengjing.ylt_talent_report_tasks t
LEFT JOIN (
    SELECT report_id, COUNT(*) AS snapshot_count
    FROM lengjing.ylt_talent_report_task_payloads
    GROUP BY report_id
) p ON p.report_id = t.report_id
SET t.status = 'failed',
    t.progress = LEAST(t.progress, 99),
    t.current_step = '历史任务缺少完整快照，请重新生成',
    t.error_message = 'snapshot migration requires regeneration',
    t.completed_at = NULL
WHERE t.status = 'completed'
  AND COALESCE(p.snapshot_count, 0) < t.total_steps;
