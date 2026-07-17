-- Destructive rollback for the report snapshot subsystem only.
-- Back up report snapshots before running this file.

DROP TABLE IF EXISTS lengjing.ylt_talent_report_task_payloads;
DROP TABLE IF EXISTS lengjing.ylt_talent_report_task_items;
DROP TABLE IF EXISTS lengjing.ylt_talent_report_tasks;
