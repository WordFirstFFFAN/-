#!/usr/bin/env python3
"""Import the UAV major construction comparison workbook into MariaDB."""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path
from typing import Any

import pymysql
from openpyxl import load_workbook


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WORKBOOK_DIR = Path(
    r"D:\person\Documents\xwechat_files\wxid_ybekn0uez8t722_6628\msg\file\2026-07"
)
DEFAULT_WORKBOOK_KEYWORD = "全国高职院校无人机应用技术专业建设情况对比表-0622"
DEFAULT_DATABASE = "uav_major_school_20260622"
DEFAULT_TABLE = "school_major_construction_compare"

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


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def find_workbook(explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit)
        if path.exists():
            return path
        raise FileNotFoundError(f"Workbook not found: {path}")
    matches = sorted(
        path
        for path in DEFAULT_WORKBOOK_DIR.glob("*.xlsx")
        if DEFAULT_WORKBOOK_KEYWORD in path.name
    )
    if not matches:
        raise FileNotFoundError(f"No workbook matching {DEFAULT_WORKBOOK_KEYWORD!r} in {DEFAULT_WORKBOOK_DIR}")
    return matches[0]


def normalize_cell(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).replace("\r\n", "\n").replace("\r", "\n").strip()
    return text or None


def read_rows(workbook_path: Path) -> list[dict[str, Any]]:
    workbook = load_workbook(workbook_path, data_only=True, read_only=True)
    sheet = workbook["Sheet1"] if "Sheet1" in workbook.sheetnames else workbook.worksheets[0]
    headers = [normalize_cell(sheet.cell(2, col).value) for col in range(1, sheet.max_column + 1)]
    expected = [label for _, label in FIELD_MAP]
    if headers[: len(expected)] != expected:
        raise ValueError(f"Unexpected headers: {headers[:len(expected)]}")

    rows: list[dict[str, Any]] = []
    for row_number, values in enumerate(sheet.iter_rows(min_row=3, values_only=True), start=3):
        payload = {
            field: normalize_cell(values[index]) if index < len(values) else None
            for index, (field, _) in enumerate(FIELD_MAP)
        }
        if not any(payload.values()):
            continue
        year_match = re.search(r"(19|20)\d{2}", payload.get("start_year_text") or "")
        payload["start_year"] = int(year_match.group(0)) if year_match else None
        payload["source_row_number"] = row_number
        rows.append(payload)
    return rows


def db_config(args: argparse.Namespace | None = None) -> dict[str, Any]:
    return {
        "host": getattr(args, "host", None) or os.getenv("SAMPLE_DB_HOST") or os.getenv("LENGJING_DB_HOST") or "127.0.0.1",
        "port": int(getattr(args, "port", None) or os.getenv("SAMPLE_DB_PORT") or os.getenv("LENGJING_DB_PORT") or "3307"),
        "user": getattr(args, "user", None) or os.getenv("SAMPLE_DB_USER") or os.getenv("LENGJING_DB_USER") or "root",
        "password": getattr(args, "password", None) if getattr(args, "password", None) is not None else os.getenv("SAMPLE_DB_PASSWORD") or os.getenv("LENGJING_DB_PASSWORD") or "",
        "charset": "utf8mb4",
        "autocommit": False,
    }


def create_table_sql(table: str) -> str:
    column_defs = [
        "`id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY",
        "`source_row_number` INT NOT NULL COMMENT '源工作表行号'",
    ]
    for field, label in FIELD_MAP:
        sql_type = "VARCHAR(255)" if field in {"school_name", "province", "city", "secondary_college", "start_year_text"} else "LONGTEXT"
        column_defs.append(f"`{field}` {sql_type} NULL COMMENT '{label}'")
    column_defs.extend(
        [
            "`start_year` SMALLINT NULL COMMENT '开办年份（从开办时间提取）'",
            "`source_file` VARCHAR(512) NOT NULL COMMENT '源文件名'",
            "`source_sheet` VARCHAR(128) NOT NULL COMMENT '源工作表'",
            "`imported_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '导入时间'",
            "KEY `idx_school_name` (`school_name`)",
            "KEY `idx_province_city` (`province`, `city`)",
            "KEY `idx_start_year` (`start_year`)",
        ]
    )
    return (
        f"CREATE TABLE IF NOT EXISTS `{table}` (\n  "
        + ",\n  ".join(column_defs)
        + "\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci "
        "COMMENT='全国高职院校无人机应用技术专业建设情况对比表';"
    )


def import_rows(args: argparse.Namespace, workbook_path: Path, rows: list[dict[str, Any]]) -> None:
    config = db_config(args)
    with pymysql.connect(**config) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{args.database}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(f"USE `{args.database}`")
            cursor.execute(create_table_sql(args.table))
            cursor.execute(f"TRUNCATE TABLE `{args.table}`")
            columns = ["source_row_number", *[field for field, _ in FIELD_MAP], "start_year", "source_file", "source_sheet"]
            placeholders = ", ".join(["%s"] * len(columns))
            column_sql = ", ".join(f"`{column}`" for column in columns)
            insert_sql = f"INSERT INTO `{args.table}` ({column_sql}) VALUES ({placeholders})"
            values = [
                [
                    row.get(column)
                    if column not in {"source_file", "source_sheet"}
                    else (workbook_path.name if column == "source_file" else "Sheet1")
                    for column in columns
                ]
                for row in rows
            ]
            cursor.executemany(insert_sql, values)
        conn.commit()


def verify(args: argparse.Namespace) -> dict[str, Any]:
    config = db_config(args)
    with pymysql.connect(**config) as conn:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute(f"SELECT COUNT(*) AS row_count FROM `{args.database}`.`{args.table}`")
            row_count = cursor.fetchone()["row_count"]
            cursor.execute(
                f"""
                SELECT province, COUNT(*) AS school_count
                FROM `{args.database}`.`{args.table}`
                GROUP BY province
                ORDER BY school_count DESC, province
                LIMIT 5
                """
            )
            top_provinces = cursor.fetchall()
    return {"row_count": row_count, "top_provinces": top_provinces}


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", help="Path to the source xlsx. Defaults to the WeChat file directory.")
    parser.add_argument("--database", default=DEFAULT_DATABASE)
    parser.add_argument("--table", default=DEFAULT_TABLE)
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--user")
    parser.add_argument("--password")
    args = parser.parse_args()

    workbook_path = find_workbook(args.workbook)
    rows = read_rows(workbook_path)
    import_rows(args, workbook_path, rows)
    stats = verify(args)
    print(f"workbook={workbook_path}")
    print(f"database={args.database}")
    print(f"table={args.table}")
    print(f"source_rows={len(rows)}")
    print(f"database_rows={stats['row_count']}")
    print("top_provinces=" + repr(stats["top_provinces"]))
    if stats["row_count"] != len(rows):
        raise RuntimeError("Imported row count does not match source row count.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
