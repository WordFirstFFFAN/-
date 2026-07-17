#!/usr/bin/env python3
"""Export the formal UAV major school construction comparison workbook."""

from __future__ import annotations

import argparse
import copy
import csv
import os
from pathlib import Path
from typing import Any

import pymysql
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WORKBOOK_DIR = Path(
    r"D:\person\Documents\xwechat_files\wxid_ybekn0uez8t722_6628\msg\file\2026-07"
)
DEFAULT_WORKBOOK_KEYWORD = "全国高职院校无人机应用技术专业建设情况对比表-0622"
DEFAULT_DATABASE = "uav_major_school_20260622"
DEFAULT_TABLE = "school_major_construction_compare"
DEFAULT_OUT_DIR = PROJECT_ROOT / "source" / "generated" / "schoolsrearch_final"
QUALITY_CSV = (
    PROJECT_ROOT
    / "source"
    / "generated"
    / "schoolsrearch_refined_second_pass"
    / "_merged_second_pass"
    / "quality_by_school.csv"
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


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def find_template(explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit)
        if not path.exists():
            raise FileNotFoundError(path)
        return path
    matches = sorted(
        path
        for path in DEFAULT_WORKBOOK_DIR.glob("*.xlsx")
        if DEFAULT_WORKBOOK_KEYWORD in path.name
    )
    if not matches:
        raise FileNotFoundError(f"No workbook matching {DEFAULT_WORKBOOK_KEYWORD!r}")
    return matches[0]


def db_config(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "host": args.host or "127.0.0.1",
        "port": int(args.port or 3307),
        "user": args.user or "root",
        "password": args.password if args.password is not None else "root",
        "charset": "utf8mb4",
        "autocommit": True,
    }


def fetch_rows(args: argparse.Namespace) -> list[dict[str, Any]]:
    columns = ["id", *[field for field, _ in FIELD_MAP], "primary_source_links", "pdf_source_links", "source_note", "verified_at"]
    sql = (
        "SELECT "
        + ", ".join(f"`{column}`" for column in columns)
        + f" FROM `{args.database}`.`{args.table}` WHERE `id` BETWEEN 1 AND 100 ORDER BY `id`"
    )
    with pymysql.connect(**db_config(args)) as conn:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute(sql)
            return list(cursor.fetchall())


def load_quality() -> dict[int, dict[str, str]]:
    if not QUALITY_CSV.exists():
        return {}
    with QUALITY_CSV.open(encoding="utf-8-sig", newline="") as handle:
        return {int(row["record_id"]): row for row in csv.DictReader(handle)}


def copy_row_style(ws, source_row: int, target_row: int, max_col: int) -> None:
    ws.row_dimensions[target_row].height = ws.row_dimensions[source_row].height
    for col in range(1, max_col + 1):
        src = ws.cell(source_row, col)
        dst = ws.cell(target_row, col)
        if src.has_style:
            dst._style = copy.copy(src._style)
        if src.number_format:
            dst.number_format = src.number_format
        if src.alignment:
            dst.alignment = copy.copy(src.alignment)


def prepare_main_sheet(ws, rows: list[dict[str, Any]]) -> None:
    headers = [label for _, label in FIELD_MAP]
    max_col = len(headers)
    for merged in list(ws.merged_cells.ranges):
        if str(merged).startswith("A1:"):
            continue
        if merged.min_row >= 3:
            ws.unmerge_cells(str(merged))
    if ws.max_row > 2:
        ws.delete_rows(3, ws.max_row - 2)
    ws.cell(1, 1).value = "院校无人机应用技术专业建设情况对比"
    for col, header in enumerate(headers, start=1):
        ws.cell(2, col).value = header
    for row_offset, record in enumerate(rows, start=3):
        copy_row_style(ws, 2, row_offset, max_col)
        ws.row_dimensions[row_offset].height = 78
        for col, (field, _) in enumerate(FIELD_MAP, start=1):
            cell = ws.cell(row_offset, col)
            cell.value = record.get(field)
            cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    ws.freeze_panes = "A3"
    ws.auto_filter.ref = f"A2:{get_column_letter(max_col)}{len(rows) + 2}"
    for col in range(1, max_col + 1):
        letter = get_column_letter(col)
        if col <= 3:
            ws.column_dimensions[letter].width = 16
        elif col <= 7:
            ws.column_dimensions[letter].width = 22
        else:
            ws.column_dimensions[letter].width = 34


def build_source_sheet(wb, rows: list[dict[str, Any]], quality: dict[int, dict[str, str]]) -> None:
    if "来源核验" in wb.sheetnames:
        del wb["来源核验"]
    ws = wb.create_sheet("来源核验")
    headers = ["序号", "院校名称", "有效核心字段数", "低质标记", "主要资料来源链接", "PDF来源链接", "来源备注", "核验日期"]
    ws.append(headers)
    for record in rows:
        q = quality.get(int(record["id"]), {})
        filled = q.get("filled_count", "")
        low_flag = "需人工定点核验" if filled and int(filled) < 5 else ""
        ws.append(
            [
                record["id"],
                record.get("school_name"),
                filled,
                low_flag,
                record.get("primary_source_links"),
                record.get("pdf_source_links"),
                record.get("source_note"),
                record.get("verified_at"),
            ]
        )
    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)
    thin = Side(style="thin", color="D9E2F3")
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row, max_col=len(headers)):
        for cell in row:
            cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if cell.row == 1:
                cell.fill = header_fill
                cell.font = header_font
    widths = [8, 24, 14, 18, 70, 45, 60, 14]
    for col, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:H{ws.max_row}"


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--database", default=DEFAULT_DATABASE)
    parser.add_argument("--table", default=DEFAULT_TABLE)
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--user")
    parser.add_argument("--password")
    args = parser.parse_args()

    template = find_template(args.template)
    rows = fetch_rows(args)
    if len(rows) != 100:
        raise RuntimeError(f"Expected 100 rows, got {len(rows)}")

    wb = load_workbook(template)
    ws = wb[wb.sheetnames[0]]
    prepare_main_sheet(ws, rows)
    build_source_sheet(wb, rows, load_quality())

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    output = out_dir / "全国高职院校无人机应用技术专业建设情况对比表-正式版-100所.xlsx"
    wb.save(output)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
