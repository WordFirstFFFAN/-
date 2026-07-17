#!/usr/bin/env python3
"""Update local lengjing UAV school data from the comparison workbook."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import pymysql
from openpyxl import load_workbook


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "source" / "generated" / "uav_school_excel_updates"
DEFAULT_MYSQLDUMP = Path(r"C:\tdr-mariadb\mariadb-10.11.16-winx64\bin\mysqldump.exe")
DATABASE = "lengjing"
SCHOOL_TABLE = "ylt_claw_school"
SCHOOL_MAJOR_TABLE = "ylt_claw_school_major"
SOURCE_TABLE = "ylt_claw_school_field_sources"
UAV_MAJOR_ID = 1
UAV_MAJOR_NAME = "无人机应用技术"
UAV_MAJOR_CODE = "460609"
TEACHER_REMARK_START = "[Excel字段:教师团队建设]"
TEACHER_REMARK_END = "[/Excel字段:教师团队建设]"

# Confirmed school upgrades/renames. Keys are the current Excel names and
# values are the legacy names still present in lengjing.
SCHOOL_RENAME_ALIASES = {
    "昆明冶金职业大学": "昆明冶金高等专科学校",
    "日照职业技术大学": "日照职业技术学院",
    "广西职业技术大学": "广西职业技术学院",
    "河南工业职业技术大学": "河南工业职业技术学院",
    "重庆工程职业技术大学": "重庆工程职业技术学院",
}

SOURCE_HEADERS = [
    "院校名称",
    "所在省份",
    "所在城市",
    "所属二级学院",
    "开办时间",
    "是否为国家（省）级双高专业、重点专业、一流专业",
    "是否为定向军士培养专业、贯通培养专业",
    "专业培养目标",
    "开设课程情况",
    "实训环境建设情况",
    "学生就业方向",
    "职业技能培训开展情况",
    "精品课程建设情况",
    "规划教材建设情况",
    "专业教学资源库建设情况",
    "教学成果奖获奖情况",
    "产业学院建设情况",
    "学生技能大赛获奖情况",
    "教师团队建设情况",
]

SCHOOL_FIELD_MAP = {
    "所在省份": "province",
    "所在城市": "city",
}

SCHOOL_MAJOR_FIELD_MAP = {
    "所属二级学院": "college",
    "开办时间": "establish_date",
    "是否为国家（省）级双高专业、重点专业、一流专业": "is_double_high",
    "是否为定向军士培养专业、贯通培养专业": "is_military_oriented",
    "专业培养目标": "training_objective",
    "开设课程情况": "courses",
    "实训环境建设情况": "training_conditions",
    "学生就业方向": "employment_direction",
    "职业技能培训开展情况": "vocational_training",
    "精品课程建设情况": "premium_courses",
    "规划教材建设情况": "planning_textbooks",
    "专业教学资源库建设情况": "resource_database",
    "教学成果奖获奖情况": "teaching_achievement_awards",
    "产业学院建设情况": "has_industry_college",
    "学生技能大赛获奖情况": "skill_competition_awards",
}


def clean_cell(value: Any) -> str:
    if value is None:
        return ""
    return str(value).replace("\r\n", "\n").replace("\r", "\n").strip()


def is_effective_value(value: Any) -> bool:
    text = clean_cell(value)
    if not text:
        return False
    compact = re.sub(r"\s+", "", text)
    return not bool(re.fullmatch(r"未获取(?:到)?(?:相关)?(?:信息|数据)?", compact))


def normalize_school_name(value: Any) -> str:
    text = unicodedata.normalize("NFKC", clean_cell(value))
    text = text.replace("（", "(").replace("）", ")")
    text = re.sub(r"[\s\u3000]+", "", text)
    return text.casefold()


def normalize_location(value: Any) -> str:
    return re.sub(r"[\s\u3000]+", "", unicodedata.normalize("NFKC", clean_cell(value)))


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def upsert_teacher_remark(existing: Any, teacher_team: Any) -> str:
    existing_text = clean_cell(existing)
    teacher_text = clean_cell(teacher_team)
    block = f"{TEACHER_REMARK_START}\n{teacher_text}\n{TEACHER_REMARK_END}"
    pattern = re.compile(
        re.escape(TEACHER_REMARK_START) + r".*?" + re.escape(TEACHER_REMARK_END),
        re.DOTALL,
    )
    if pattern.search(existing_text):
        return pattern.sub(block, existing_text).strip()
    if not existing_text:
        return block
    return f"{existing_text}\n\n{block}"


def read_workbook(path: Path) -> tuple[str, list[dict[str, Any]]]:
    workbook = load_workbook(path, data_only=True, read_only=True)
    sheet = workbook["Sheet1"] if "Sheet1" in workbook.sheetnames else workbook.worksheets[0]
    headers = [clean_cell(sheet.cell(2, column).value) for column in range(1, sheet.max_column + 1)]
    if headers[: len(SOURCE_HEADERS)] != SOURCE_HEADERS:
        raise ValueError(f"Unexpected workbook headers: {headers[:len(SOURCE_HEADERS)]!r}")
    rows: list[dict[str, Any]] = []
    for row_number, values in enumerate(sheet.iter_rows(min_row=3, values_only=True), start=3):
        record = {
            header: clean_cell(values[index]) if index < len(values) else ""
            for index, header in enumerate(SOURCE_HEADERS)
        }
        if not any(record.values()):
            continue
        record["source_row_number"] = row_number
        record["normalized_school_name"] = normalize_school_name(record["院校名称"])
        rows.append(record)
    return sheet.title, rows


def source_table_sql() -> str:
    return f"""
    CREATE TABLE IF NOT EXISTS `{SOURCE_TABLE}` (
      `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
      `batch_id` VARCHAR(64) NOT NULL,
      `entity_type` VARCHAR(32) NOT NULL,
      `entity_id` BIGINT NOT NULL,
      `school_id` BIGINT NOT NULL,
      `major_id` BIGINT NULL,
      `field_name` VARCHAR(128) NOT NULL,
      `source_field_name` VARCHAR(255) NOT NULL,
      `source_file` VARCHAR(512) NOT NULL,
      `source_file_sha256` CHAR(64) NOT NULL,
      `source_sheet` VARCHAR(128) NOT NULL,
      `source_row_number` INT NOT NULL,
      `source_value` LONGTEXT NOT NULL,
      `source_value_sha256` CHAR(64) NOT NULL,
      `imported_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
      `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
      PRIMARY KEY (`id`),
      UNIQUE KEY `uk_field_source` (`entity_type`, `entity_id`, `field_name`, `source_file_sha256`, `source_row_number`),
      KEY `idx_school_field` (`school_id`, `field_name`),
      KEY `idx_major_field` (`major_id`, `field_name`),
      KEY `idx_batch` (`batch_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
      COMMENT='院校及院校专业字段级来源记录'
    """


def db_connect(args: argparse.Namespace, *, autocommit: bool = False):
    if args.host not in {"127.0.0.1", "localhost", "::1"} or args.port != 3307:
        raise RuntimeError("This importer is restricted to the local MariaDB at port 3307.")
    return pymysql.connect(
        host=args.host,
        port=args.port,
        user=args.user,
        password=args.password,
        database=DATABASE,
        charset="utf8mb4",
        autocommit=autocommit,
        cursorclass=pymysql.cursors.DictCursor,
    )


def verify_target_major(cursor) -> None:
    cursor.execute(
        "SELECT id, title, code, grade FROM ylt_claw_major WHERE id=%s LIMIT 1",
        (UAV_MAJOR_ID,),
    )
    row = cursor.fetchone()
    if not row or clean_cell(row.get("title")) != UAV_MAJOR_NAME or clean_cell(row.get("code")) != UAV_MAJOR_CODE:
        raise RuntimeError(f"Unexpected target major row: {row!r}")


def load_school_index(cursor) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    cursor.execute(
        f"SELECT id, title, province, city, grade, delete_time FROM `{SCHOOL_TABLE}` WHERE COALESCE(delete_time, 0)=0"
    )
    schools = list(cursor.fetchall())
    index: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for school in schools:
        normalized = normalize_school_name(school.get("title"))
        if normalized:
            index[normalized].append(school)
    return index, schools


def build_match_plan(
    source_rows: list[dict[str, Any]],
    school_index: dict[str, list[dict[str, Any]]],
) -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], list[dict[str, Any]]]:
    source_name_counts = Counter(row["normalized_school_name"] for row in source_rows if row["normalized_school_name"])
    matches: list[tuple[dict[str, Any], dict[str, Any]]] = []
    unmatched: list[dict[str, Any]] = []
    for row in source_rows:
        normalized = row["normalized_school_name"]
        reason = ""
        candidates = school_index.get(normalized, []) if normalized else []
        if not normalized:
            reason = "empty_school_name"
        elif source_name_counts[normalized] > 1:
            reason = "duplicate_school_in_workbook"
        elif not candidates:
            legacy_name = SCHOOL_RENAME_ALIASES.get(row["院校名称"], "")
            legacy_candidates = school_index.get(normalize_school_name(legacy_name), []) if legacy_name else []
            if len(legacy_candidates) == 1:
                candidate = legacy_candidates[0]
                source_province = normalize_location(row["所在省份"])
                source_city = normalize_location(row["所在城市"])
                database_province = normalize_location(candidate.get("province"))
                database_city = normalize_location(candidate.get("city"))
                if source_province and database_province and source_province != database_province:
                    reason = "rename_alias_province_conflict"
                    candidates = legacy_candidates
                elif source_city and database_city and source_city != database_city:
                    reason = "rename_alias_city_conflict"
                    candidates = legacy_candidates
                else:
                    row["matched_by_alias"] = legacy_name
                    candidates = legacy_candidates
            elif len(legacy_candidates) > 1:
                reason = "multiple_rename_alias_schools"
                candidates = legacy_candidates
            else:
                reason = "school_not_found"
        elif len(candidates) > 1:
            reason = "multiple_database_schools"
        if reason:
            unmatched.append(
                {
                    "source_row_number": row["source_row_number"],
                    "school_name": row["院校名称"],
                    "province": row["所在省份"],
                    "city": row["所在城市"],
                    "reason": reason,
                    "database_candidate_ids": [candidate["id"] for candidate in candidates],
                }
            )
            continue
        matches.append((row, candidates[0]))
    return matches, unmatched


def backup_local_tables(args: argparse.Namespace, output_dir: Path, batch_id: str) -> Path:
    if not args.mysqldump.exists():
        raise FileNotFoundError(f"mysqldump not found: {args.mysqldump}")
    backup_path = output_dir / f"{batch_id}-before.sql"
    command = [
        str(args.mysqldump),
        "--protocol=tcp",
        f"--host={args.host}",
        f"--port={args.port}",
        f"--user={args.user}",
        "--default-character-set=utf8mb4",
        "--single-transaction",
        "--skip-lock-tables",
        f"--result-file={backup_path}",
        DATABASE,
        SCHOOL_TABLE,
        SCHOOL_MAJOR_TABLE,
    ]
    env = dict(__import__("os").environ)
    env["MYSQL_PWD"] = args.password
    subprocess.run(command, check=True, env=env, capture_output=True)
    return backup_path


def fetch_school_major(cursor, school_id: int) -> dict[str, Any] | None:
    cursor.execute(
        f"SELECT * FROM `{SCHOOL_MAJOR_TABLE}` WHERE school_id=%s AND major_id=%s LIMIT 1",
        (school_id, UAV_MAJOR_ID),
    )
    return cursor.fetchone()


def provenance_values(
    *,
    batch_id: str,
    entity_type: str,
    entity_id: int,
    school_id: int,
    major_id: int | None,
    field_name: str,
    source_field_name: str,
    source_file: str,
    source_file_sha256: str,
    source_sheet: str,
    source_row_number: int,
    source_value: str,
) -> tuple[Any, ...]:
    return (
        batch_id,
        entity_type,
        entity_id,
        school_id,
        major_id,
        field_name,
        source_field_name,
        source_file,
        source_file_sha256,
        source_sheet,
        source_row_number,
        source_value,
        sha256_text(source_value),
    )


def upsert_provenance(cursor, values: tuple[Any, ...]) -> None:
    cursor.execute(
        f"""
        INSERT INTO `{SOURCE_TABLE}`
          (batch_id, entity_type, entity_id, school_id, major_id, field_name,
           source_field_name, source_file, source_file_sha256, source_sheet,
           source_row_number, source_value, source_value_sha256)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
          batch_id=VALUES(batch_id),
          school_id=VALUES(school_id),
          major_id=VALUES(major_id),
          source_field_name=VALUES(source_field_name),
          source_sheet=VALUES(source_sheet),
          source_value=VALUES(source_value),
          source_value_sha256=VALUES(source_value_sha256),
          imported_at=CURRENT_TIMESTAMP,
          updated_at=CURRENT_TIMESTAMP
        """,
        values,
    )


def apply_matches(
    cursor,
    matches: list[tuple[dict[str, Any], dict[str, Any]]],
    *,
    batch_id: str,
    workbook_path: Path,
    source_file_sha256: str,
    source_sheet: str,
    dry_run: bool,
) -> dict[str, int]:
    stats = Counter()
    now_epoch = int(datetime.now().timestamp())
    for source, school in matches:
        school_id = int(school["id"])
        school_updates: dict[str, str] = {}
        school_sources = [("title", "院校名称", source["院校名称"])]
        if clean_cell(school.get("title")) != source["院校名称"]:
            school_updates["title"] = source["院校名称"]
            stats["schools_renamed_from_alias"] += 1
        for source_field, target_field in SCHOOL_FIELD_MAP.items():
            value = source[source_field]
            if not is_effective_value(value):
                stats["skipped_ineffective_values"] += 1
                continue
            school_sources.append((target_field, source_field, value))
            if clean_cell(school.get(target_field)) != value:
                school_updates[target_field] = value
        if school_updates:
            stats["schools_updated"] += 1
            stats["school_fields_updated"] += len(school_updates)
            if not dry_run:
                assignments = ", ".join(f"`{field}`=%s" for field in school_updates)
                cursor.execute(
                    f"UPDATE `{SCHOOL_TABLE}` SET {assignments}, update_time=%s WHERE id=%s",
                    (*school_updates.values(), now_epoch, school_id),
                )

        relation = fetch_school_major(cursor, school_id)
        relation_id = int(relation["id"]) if relation else 0
        if not relation:
            stats["school_major_relations_inserted"] += 1
            if not dry_run:
                cursor.execute(
                    f"""
                    INSERT INTO `{SCHOOL_MAJOR_TABLE}`
                      (school_id, major_id, major_name, create_time, update_time, delete_time)
                    VALUES (%s, %s, %s, %s, %s, 0)
                    """,
                    (school_id, UAV_MAJOR_ID, UAV_MAJOR_NAME, now_epoch, now_epoch),
                )
                relation_id = int(cursor.lastrowid)
                relation = fetch_school_major(cursor, school_id) or {"id": relation_id}
            else:
                relation = {"id": -school_id}
                relation_id = -school_id
        else:
            stats["school_major_relations_existing"] += 1

        relation_updates: dict[str, str] = {}
        relation_sources: list[tuple[str, str, str]] = []
        for source_field, target_field in SCHOOL_MAJOR_FIELD_MAP.items():
            value = source[source_field]
            if not is_effective_value(value):
                stats["skipped_ineffective_values"] += 1
                continue
            relation_sources.append((target_field, source_field, value))
            if clean_cell(relation.get(target_field)) != value:
                relation_updates[target_field] = value

        teacher_value = source["教师团队建设情况"]
        if is_effective_value(teacher_value):
            relation_sources.append(("remark.teacher_team_construction", "教师团队建设情况", teacher_value))
            next_remark = upsert_teacher_remark(relation.get("remark"), teacher_value)
            if clean_cell(relation.get("remark")) != next_remark:
                relation_updates["remark"] = next_remark
        else:
            stats["skipped_ineffective_values"] += 1

        if relation_updates:
            stats["school_major_records_updated"] += 1
            stats["school_major_fields_updated"] += len(relation_updates)
            if not dry_run:
                assignments = ", ".join(f"`{field}`=%s" for field in relation_updates)
                cursor.execute(
                    f"UPDATE `{SCHOOL_MAJOR_TABLE}` SET {assignments}, major_name=%s, update_time=%s, delete_time=0 WHERE id=%s",
                    (*relation_updates.values(), UAV_MAJOR_NAME, now_epoch, relation_id),
                )

        stats["field_source_records_planned"] += len(school_sources) + len(relation_sources)
        if dry_run:
            continue
        for field_name, source_field_name, source_value in school_sources:
            upsert_provenance(
                cursor,
                provenance_values(
                    batch_id=batch_id,
                    entity_type="school",
                    entity_id=school_id,
                    school_id=school_id,
                    major_id=None,
                    field_name=field_name,
                    source_field_name=source_field_name,
                    source_file=workbook_path.name,
                    source_file_sha256=source_file_sha256,
                    source_sheet=source_sheet,
                    source_row_number=int(source["source_row_number"]),
                    source_value=source_value,
                ),
            )
            stats["field_source_records_upserted"] += 1
        for field_name, source_field_name, source_value in relation_sources:
            upsert_provenance(
                cursor,
                provenance_values(
                    batch_id=batch_id,
                    entity_type="school_major",
                    entity_id=relation_id,
                    school_id=school_id,
                    major_id=UAV_MAJOR_ID,
                    field_name=field_name,
                    source_field_name=source_field_name,
                    source_file=workbook_path.name,
                    source_file_sha256=source_file_sha256,
                    source_sheet=source_sheet,
                    source_row_number=int(source["source_row_number"]),
                    source_value=source_value,
                ),
            )
            stats["field_source_records_upserted"] += 1
    return dict(stats)


def write_audit_files(output_dir: Path, batch_id: str, audit: dict[str, Any]) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{batch_id}-audit.json"
    csv_path = output_dir / f"{batch_id}-unmatched.csv"
    json_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8-sig")
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "source_row_number",
                "school_name",
                "province",
                "city",
                "reason",
                "database_candidate_ids",
            ],
        )
        writer.writeheader()
        for row in audit["unmatched_schools"]:
            next_row = dict(row)
            next_row["database_candidate_ids"] = ",".join(str(item) for item in row["database_candidate_ids"])
            writer.writerow(next_row)
    return json_path, csv_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", required=True, type=Path)
    parser.add_argument("--apply", action="store_true", help="Write changes to the local database.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3307)
    parser.add_argument("--user", default="root")
    parser.add_argument("--password", default="root")
    parser.add_argument("--mysqldump", type=Path, default=DEFAULT_MYSQLDUMP)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    workbook_path = args.workbook.resolve()
    if not workbook_path.exists():
        raise FileNotFoundError(workbook_path)
    workbook_bytes = workbook_path.read_bytes()
    source_file_sha256 = hashlib.sha256(workbook_bytes).hexdigest()
    source_sheet, source_rows = read_workbook(workbook_path)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    mode = "apply" if args.apply else "dryrun"
    batch_id = f"uav-school-{stamp}-{source_file_sha256[:8]}-{mode}"
    args.output_dir.mkdir(parents=True, exist_ok=True)

    backup_path: Path | None = None
    if args.apply:
        backup_path = backup_local_tables(args, args.output_dir, batch_id)

    with db_connect(args, autocommit=False) as connection:
        with connection.cursor() as cursor:
            verify_target_major(cursor)
            school_index, all_schools = load_school_index(cursor)
            matches, unmatched = build_match_plan(source_rows, school_index)
            if args.apply:
                cursor.execute(source_table_sql())
                connection.begin()
            stats = apply_matches(
                cursor,
                matches,
                batch_id=batch_id,
                workbook_path=workbook_path,
                source_file_sha256=source_file_sha256,
                source_sheet=source_sheet,
                dry_run=not args.apply,
            )
            if args.apply:
                connection.commit()
            else:
                connection.rollback()

    reason_counts = Counter(item["reason"] for item in unmatched)
    audit = {
        "batch_id": batch_id,
        "mode": mode,
        "database": f"{args.host}:{args.port}/{DATABASE}",
        "workbook": str(workbook_path),
        "workbook_sha256": source_file_sha256,
        "source_sheet": source_sheet,
        "source_rows": len(source_rows),
        "database_school_rows": len(all_schools),
        "matched_rows": len(matches),
        "unmatched_rows": len(unmatched),
        "unmatched_reason_counts": dict(sorted(reason_counts.items())),
        "backup_path": str(backup_path) if backup_path else "",
        "stats": stats,
        "unmatched_schools": unmatched,
    }
    json_path, csv_path = write_audit_files(args.output_dir, batch_id, audit)
    print(json.dumps({key: value for key, value in audit.items() if key != "unmatched_schools"}, ensure_ascii=False, indent=2))
    print(f"audit_json={json_path}")
    print(f"unmatched_csv={csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
