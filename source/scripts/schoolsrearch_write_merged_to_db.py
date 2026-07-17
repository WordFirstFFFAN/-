#!/usr/bin/env python3
"""Write schoolsrearch merged results into the local MariaDB tables."""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any

import pymysql


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE = "uav_major_school_20260622"
DEFAULT_COMPARE_TABLE = "school_major_construction_compare"
DEFAULT_AUDIT_TABLE = "school_major_construction_audit"
DEFAULT_MERGED_JSON = (
    PROJECT_ROOT
    / "source"
    / "generated"
    / "schoolsrearch_subagents"
    / "_merged_100_final"
    / "schoolsrearch_merged.json"
)

FIELD_MAP = [
    ("school_name", "院校名称"),
    ("province", "所在省份"),
    ("city", "所在城市"),
    ("secondary_college", "所属二级学院"),
    ("start_year_text", "开办时间"),
    ("key_major_status", "是否为国家（省）级双高专业、重点专业、一流专业"),
    ("special_training_status", "是否为定向军士培养专业、贯通培养专业"),
    ("training_objective", "专业培养目标"),
    ("courses", "开设课程情况"),
    ("training_environment", "实训环境建设情况"),
    ("employment_direction", "学生就业方向"),
    ("vocational_skill_training", "职业技能培训开展情况"),
    ("quality_course_construction", "精品课程建设情况"),
    ("planned_textbook_construction", "规划教材建设情况"),
    ("teaching_resource_library", "专业教学资源库建设情况"),
    ("teaching_awards", "教学成果奖获奖情况"),
    ("industry_college_construction", "产业学院建设情况"),
    ("student_skill_competition_awards", "学生技能大赛获奖情况"),
    ("teacher_team_construction", "教师团队建设情况"),
]

SOURCE_COLUMNS = {
    "primary_source_name": "主要资料来源",
    "primary_source_links": "主要资料来源链接",
    "pdf_source_links": "PDF来源链接",
    "verified_at": "核验日期",
    "source_note": "来源备注",
}


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def db_config(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "host": args.host or os.getenv("SAMPLE_DB_HOST") or os.getenv("LENGJING_DB_HOST") or "127.0.0.1",
        "port": int(args.port or os.getenv("SAMPLE_DB_PORT") or os.getenv("LENGJING_DB_PORT") or "3307"),
        "user": args.user or os.getenv("SAMPLE_DB_USER") or os.getenv("LENGJING_DB_USER") or "root",
        "password": args.password
        if args.password is not None
        else os.getenv("SAMPLE_DB_PASSWORD") or os.getenv("LENGJING_DB_PASSWORD") or "root",
        "charset": "utf8mb4",
        "autocommit": False,
    }


def clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).replace("\r\n", "\n").replace("\r", "\n").strip()
    return text or None


def is_blankish(value: Any) -> bool:
    text = clean(value)
    return text is None or text in {"未获取", "无", "暂无", "不详", "-"}


def parse_start_year(value: Any) -> int | None:
    match = re.search(r"(19|20)\d{2}", clean(value) or "")
    return int(match.group(0)) if match else None


def read_audit_for_record(record: dict[str, Any]) -> dict[str, Any]:
    if isinstance(record.get("evidence"), dict):
        return {
            "school": record.get("院校名称"),
            "record_id": record.get("_record_id"),
            "status": "refined_with_field_evidence",
            "evidence": record.get("evidence"),
            "source_note": record.get("来源备注"),
            "source_links": record.get("主要资料来源链接"),
            "pdf_source_links": record.get("PDF来源链接"),
            "batch_final": record.get("_batch_final"),
            "second_pass_file": record.get("_second_pass_file"),
        }
    audit_path = PROJECT_ROOT / record["_dir"] / "audit.json"
    return json.loads(audit_path.read_text(encoding="utf-8"))


def ensure_columns(cursor: pymysql.cursors.Cursor, compare_table: str) -> None:
    cursor.execute(f"SHOW COLUMNS FROM `{compare_table}`")
    existing = {row[0] for row in cursor.fetchall()}
    additions = {
        "primary_source_name": "`primary_source_name` VARCHAR(512) NULL COMMENT 'schoolsrearch主要资料来源'",
        "primary_source_links": "`primary_source_links` LONGTEXT NULL COMMENT 'schoolsrearch主要资料来源链接'",
        "pdf_source_links": "`pdf_source_links` LONGTEXT NULL COMMENT 'schoolsrearch PDF来源链接'",
        "verified_at": "`verified_at` VARCHAR(32) NULL COMMENT 'schoolsrearch核验日期'",
        "source_note": "`source_note` LONGTEXT NULL COMMENT 'schoolsrearch来源备注'",
        "schoolsrearch_updated_at": "`schoolsrearch_updated_at` TIMESTAMP NULL DEFAULT NULL COMMENT 'schoolsrearch写入时间'",
    }
    for column, definition in additions.items():
        if column not in existing:
            cursor.execute(f"ALTER TABLE `{compare_table}` ADD COLUMN {definition}")


def ensure_audit_table(cursor: pymysql.cursors.Cursor, audit_table: str) -> None:
    cursor.execute(
        f"""
        CREATE TABLE IF NOT EXISTS `{audit_table}` (
          `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
          `school_record_id` BIGINT UNSIGNED NOT NULL,
          `school_name` VARCHAR(255) NOT NULL,
          `final_json` LONGTEXT NOT NULL,
          `audit_json` LONGTEXT NOT NULL,
          `status` VARCHAR(64) NOT NULL,
          `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
          PRIMARY KEY (`id`),
          UNIQUE KEY `uniq_school_record_id` (`school_record_id`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )


def fetch_target_rows(cursor: pymysql.cursors.DictCursor, compare_table: str) -> dict[int, dict[str, Any]]:
    cursor.execute(f"SELECT * FROM `{compare_table}` WHERE `id` BETWEEN 1 AND 100")
    return {int(row["id"]): row for row in cursor.fetchall()}


def record_id_from_audit(record: dict[str, Any], audit: dict[str, Any], fallback_index: int) -> int:
    record_id = audit.get("record_id")
    if record_id is not None:
        return int(record_id)
    dir_name = Path(str(record.get("_dir") or "")).name
    match = re.match(r"^(\d{1,3})", dir_name)
    if match:
        return int(match.group(1))
    return fallback_index


def update_compare_row(
    cursor: pymysql.cursors.Cursor,
    compare_table: str,
    target: dict[str, Any],
    record: dict[str, Any],
) -> int:
    updates: dict[str, Any] = {}
    for column, label in FIELD_MAP:
        incoming = clean(record.get(label))
        if incoming is not None and (column == "school_name" or is_blankish(target.get(column))):
            updates[column] = incoming

    if "start_year_text" in updates or is_blankish(target.get("start_year")):
        year = parse_start_year(updates.get("start_year_text") or target.get("start_year_text"))
        if year is not None:
            updates["start_year"] = year

    for column, label in SOURCE_COLUMNS.items():
        updates[column] = clean(record.get(label))
    updates["schoolsrearch_updated_at"] = "CURRENT_TIMESTAMP"

    if not updates:
        return 0

    assignments: list[str] = []
    values: list[Any] = []
    for column, value in updates.items():
        if value == "CURRENT_TIMESTAMP":
            assignments.append(f"`{column}` = CURRENT_TIMESTAMP")
        else:
            assignments.append(f"`{column}` = %s")
            values.append(value)
    values.append(target["id"])
    cursor.execute(
        f"UPDATE `{compare_table}` SET {', '.join(assignments)} WHERE `id` = %s",
        values,
    )
    return len(updates)


def upsert_audit(
    cursor: pymysql.cursors.Cursor,
    audit_table: str,
    record_id: int,
    record: dict[str, Any],
    audit: dict[str, Any],
) -> None:
    school_name = clean(record.get("院校名称")) or clean(audit.get("school")) or ""
    status = "validated" if int(record.get("_issue_count") or 0) == 0 else "has_issues"
    final_json = json.dumps(record, ensure_ascii=False, sort_keys=True)
    audit_json = json.dumps(audit, ensure_ascii=False, sort_keys=True)
    cursor.execute(
        f"""
        INSERT INTO `{audit_table}`
          (`school_record_id`, `school_name`, `final_json`, `audit_json`, `status`)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
          `school_name` = VALUES(`school_name`),
          `final_json` = VALUES(`final_json`),
          `audit_json` = VALUES(`audit_json`),
          `status` = VALUES(`status`)
        """,
        (record_id, school_name, final_json, audit_json, status),
    )


def verify(cursor: pymysql.cursors.DictCursor, compare_table: str, audit_table: str) -> dict[str, Any]:
    cursor.execute(f"SELECT COUNT(*) AS count FROM `{audit_table}` WHERE `school_record_id` BETWEEN 1 AND 100")
    audit_count = cursor.fetchone()["count"]
    cursor.execute(
        f"""
        SELECT COUNT(*) AS count
        FROM `{compare_table}`
        WHERE `id` BETWEEN 1 AND 100
          AND `primary_source_links` IS NOT NULL
          AND TRIM(`primary_source_links`) <> ''
        """
    )
    linked_count = cursor.fetchone()["count"]
    cursor.execute(
        f"""
        SELECT COUNT(*) AS count
        FROM `{compare_table}`
        WHERE `id` BETWEEN 1 AND 100
          AND `schoolsrearch_updated_at` IS NOT NULL
        """
    )
    updated_count = cursor.fetchone()["count"]
    return {"audit_count": audit_count, "linked_count": linked_count, "updated_count": updated_count}


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--merged-json", default=str(DEFAULT_MERGED_JSON))
    parser.add_argument("--database", default=DEFAULT_DATABASE)
    parser.add_argument("--compare-table", default=DEFAULT_COMPARE_TABLE)
    parser.add_argument("--audit-table", default=DEFAULT_AUDIT_TABLE)
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--user")
    parser.add_argument("--password")
    args = parser.parse_args()

    records = json.loads(Path(args.merged_json).read_text(encoding="utf-8"))
    if len(records) != 100:
        raise RuntimeError(f"Expected 100 merged records, got {len(records)}")
    for index, record in enumerate(records, start=1):
        record.setdefault("_record_id", index)

    updated_rows = 0
    updated_fields = 0
    with pymysql.connect(**db_config(args)) as conn:
        with conn.cursor() as cursor:
            cursor.execute(f"USE `{args.database}`")
            ensure_columns(cursor, args.compare_table)
            ensure_audit_table(cursor, args.audit_table)

        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            targets = fetch_target_rows(cursor, args.compare_table)

        with conn.cursor() as cursor:
            for fallback_index, record in enumerate(records, start=1):
                audit = read_audit_for_record(record)
                record_id = record_id_from_audit(record, audit, fallback_index)
                target = targets.get(record_id)
                if not target:
                    raise RuntimeError(f"No compare row id={record_id} for {record.get('院校名称')}")
                if clean(target.get("school_name")) != clean(record.get("院校名称")):
                    raise RuntimeError(
                        f"School mismatch id={record_id}: db={target.get('school_name')} merged={record.get('院校名称')}"
                    )
                field_count = update_compare_row(cursor, args.compare_table, target, record)
                updated_fields += field_count
                updated_rows += 1 if field_count else 0
                upsert_audit(cursor, args.audit_table, record_id, record, audit)
            conn.commit()

        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            stats = verify(cursor, args.compare_table, args.audit_table)

    print(json.dumps({"records": len(records), "updated_rows": updated_rows, "updated_fields": updated_fields, **stats}, ensure_ascii=False, indent=2))
    if stats["audit_count"] != 100 or stats["linked_count"] != 100 or stats["updated_count"] != 100:
        raise RuntimeError(f"Verification failed: {stats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
