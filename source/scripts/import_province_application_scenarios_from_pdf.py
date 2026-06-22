#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from policy_content_server import (
    PROJECT_ROOT,
    build_mysql_command,
    decode_mysql_output,
    mysql_string_literal,
    resolve_mysql_client,
    sample_db_query_timeout,
)
from region_projects_query import CHINA_PROVINCES


DEFAULT_SOURCE = Path(r"D:\person\Desktop\棱境-调研报告-各省应用场景.pdf")
DEFAULT_OUTPUT = PROJECT_ROOT / "source" / "scripts" / "data" / "province_application_scenarios_from_pdf.json"
DEFAULT_SQL_DIR = PROJECT_ROOT / "source" / "scripts" / "generated"
TABLE_NAME = "ylt_province_application_scenarios"


def clean_text(value: Any) -> str:
    text = str(value or "").replace("\u3000", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def mysql_client_path() -> Path | str:
    candidates = [
        PROJECT_ROOT / ".localdb" / "mariadb-10.11.16-winx64" / "bin" / "mysql.exe",
        PROJECT_ROOT / ".local-mysql" / "mysql-8.0.46-winx64" / "bin" / "mysql.exe",
    ]
    candidates.extend((PROJECT_ROOT / ".local-mysql").glob("mysql-*-winx64/bin/mysql.exe"))
    return resolve_mysql_client(candidates)


def extract_page_texts(pdf_path: Path) -> list[str]:
    reader = PdfReader(str(pdf_path))
    return [page.extract_text() or "" for page in reader.pages]


def parse_province_paragraphs(page_texts: list[str]) -> dict[str, dict[str, Any]]:
    full_text = "\n".join(page_texts)
    province_names = sorted(CHINA_PROVINCES, key=len, reverse=True)
    heading_re = re.compile(r"(?m)^(?P<index>\d{1,2})\.\s*(?P<province>" + "|".join(map(re.escape, province_names)) + r")\s*$")
    matches = list(heading_re.finditer(full_text))
    regions: dict[str, dict[str, Any]] = {}
    for index, match in enumerate(matches):
        province = match.group("province")
        sequence = int(match.group("index"))
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(full_text)
        section = full_text[start:end].strip()
        intro = re.split(r"\n序\s*\n?号\b|\n序号\b", section, maxsplit=1)[0]
        paragraph = clean_text(intro)
        if not paragraph:
            continue
        regions[province] = {
            "province": province,
            "sequence": sequence,
            "content": paragraph,
            "summary": paragraph,
            "text": paragraph,
            "paragraphs": [paragraph],
            "rows": [],
            "scenarios": [],
            "items": [],
            "itemCount": 0,
        }
    return regions


def collect_page_fragments(page: Any) -> list[tuple[float, float, str]]:
    fragments: list[tuple[float, float, str]] = []

    def visitor(text: str, cm: Any, tm: Any, font: Any, size: float) -> None:
        item = text.strip()
        if not item:
            return
        fragments.append((float(tm[4]), float(tm[5]), item))

    page.extract_text(visitor_text=visitor)
    return fragments


def group_lines(fragments: list[tuple[float, float, str]]) -> dict[float, list[tuple[float, str]]]:
    grouped: dict[float, list[tuple[float, str]]] = {}
    for x, y, text in fragments:
        key = round(y / 2) * 2
        grouped.setdefault(key, []).append((x, text))
    return grouped


def line_text(items: list[tuple[float, str]]) -> str:
    return clean_text("".join(text for _, text in sorted(items, key=lambda item: item[0])))


def detect_page_headings(fragments: list[tuple[float, float, str]]) -> list[tuple[float, str]]:
    province_names = sorted(CHINA_PROVINCES, key=len, reverse=True)
    province_re = re.compile(r"^(?P<province>" + "|".join(map(re.escape, province_names)) + r")")
    headings: list[tuple[float, str]] = []
    sorted_fragments = sorted(fragments, key=lambda item: (item[1], item[0]))
    for x, y, text in sorted_fragments:
        if not (70 <= x <= 115):
            continue
        if not re.fullmatch(r"\d{1,2}\.", text):
            continue
        heading_text = ""
        for next_x, next_y, next_text in sorted_fragments:
            if next_y < y - 4 or next_y > y + 55:
                continue
            if next_y == y and next_x <= x:
                continue
            heading_text += clean_text(next_text)
            match = province_re.match(heading_text)
            if match:
                headings.append((y, match.group("province")))
                break
    return sorted(dict(headings).items(), key=lambda item: item[0])


def column_for_x(x: float) -> str:
    if x < 120:
        return "sequence"
    if x < 215:
        return "localIndustry"
    if x < 385:
        return "enablement"
    return "demandJobs"


def parse_page_table_rows(page: Any, current_province: str) -> tuple[str, list[dict[str, Any]]]:
    fragments = collect_page_fragments(page)
    lines = group_lines(fragments)
    headings = detect_page_headings(fragments)
    row_marks: list[tuple[float, int]] = []
    for x, y, text in fragments:
        if 70 <= x <= 115 and re.fullmatch(r"\d{1,2}", clean_text(text)):
            row_marks.append((y, int(clean_text(text))))
    row_marks = sorted(row_marks, key=lambda item: -item[0])
    rows: list[dict[str, Any]] = []
    heading_above_cache: dict[float, str] = {}

    def province_for_y(y: float) -> str:
        if y in heading_above_cache:
            return heading_above_cache[y]
        province = current_province
        for heading_y, heading_province in headings:
            if heading_y < y:
                province = heading_province
        heading_above_cache[y] = province
        return province

    for index, (mark_y, sequence) in enumerate(row_marks):
        top = (row_marks[index - 1][0] + mark_y) / 2 if index > 0 else mark_y + 36
        bottom = (mark_y + row_marks[index + 1][0]) / 2 if index + 1 < len(row_marks) else mark_y - 42
        cells: dict[str, list[tuple[float, str]]] = {
            "localIndustry": [],
            "enablement": [],
            "demandJobs": [],
        }
        for y, items in lines.items():
            if not (bottom < y < top):
                continue
            for x, text in items:
                column = column_for_x(x)
                if column in cells:
                    cells[column].append((y, text))
        local_industry = merge_cell_lines(cells["localIndustry"])
        enablement = merge_cell_lines(cells["enablement"])
        demand_jobs = merge_cell_lines(cells["demandJobs"])
        if not (local_industry or enablement or demand_jobs):
            continue
        rows.append(
            {
                "province": province_for_y(mark_y),
                "sequence": sequence,
                "localIndustry": local_industry,
                "enablement": enablement,
                "demandJobs": demand_jobs,
            }
        )
    if headings:
        current_province = headings[-1][1]
    return current_province, rows


def merge_cell_lines(items: list[tuple[float, str]]) -> str:
    if not items:
        return ""
    by_y: dict[float, list[str]] = {}
    for y, text in items:
        by_y.setdefault(y, []).append(text)
    lines = []
    for y in sorted(by_y.keys()):
        lines.append(clean_text("".join(by_y[y])))
    return clean_text("".join(lines))


def build_payload(pdf_path: Path) -> dict[str, Any]:
    reader = PdfReader(str(pdf_path))
    page_texts = [page.extract_text() or "" for page in reader.pages]
    regions = parse_province_paragraphs(page_texts)
    current_province = ""
    for page in reader.pages:
        current_province, rows = parse_page_table_rows(page, current_province)
        for row in rows:
            province = row.pop("province", "")
            if not province or province not in regions:
                continue
            regions[province].setdefault("rows", []).append(row)
    for province, entry in regions.items():
        rows = sorted(entry.get("rows") or [], key=lambda item: int(item.get("sequence") or 0))
        entry["rows"] = rows
        entry["items"] = rows
        entry["scenarios"] = rows
        entry["itemCount"] = len(rows)
    return {
        "generatedAt": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "sourcePdfFile": str(pdf_path),
        "provinceCount": len(regions),
        "expectedProvinceCount": 31,
        "runtimeReadsDatabase": True,
        "runtimeCallsModel": False,
        "regions": regions,
        "provinces": list(regions.keys()),
    }


def build_sql(payload: dict[str, Any]) -> str:
    generated_at = str(payload.get("generatedAt") or "")
    source_pdf = str(payload.get("sourcePdfFile") or "")
    statements = [
        f"""
CREATE TABLE IF NOT EXISTS lengjing.{TABLE_NAME} (
  province VARCHAR(64) NOT NULL PRIMARY KEY,
  content LONGTEXT NOT NULL,
  paragraphs_json JSON NOT NULL,
  rows_json JSON NOT NULL,
  row_count INT NOT NULL DEFAULT 0,
  source_pdf VARCHAR(500) NOT NULL DEFAULT '',
  generated_at VARCHAR(64) NOT NULL DEFAULT '',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
""".strip()
    ]
    regions = payload.get("regions") if isinstance(payload.get("regions"), dict) else {}
    for province, entry in regions.items():
        if not isinstance(entry, dict):
            continue
        paragraphs = entry.get("paragraphs") if isinstance(entry.get("paragraphs"), list) else []
        rows = entry.get("rows") if isinstance(entry.get("rows"), list) else []
        statements.append(
            f"""
INSERT INTO lengjing.{TABLE_NAME}
  (province, content, paragraphs_json, rows_json, row_count, source_pdf, generated_at)
VALUES
  ({mysql_string_literal(str(province))},
   {mysql_string_literal(str(entry.get("content") or ""))},
   CAST({mysql_string_literal(json.dumps(paragraphs, ensure_ascii=False))} AS JSON),
   CAST({mysql_string_literal(json.dumps(rows, ensure_ascii=False))} AS JSON),
   {len(rows)},
   {mysql_string_literal(source_pdf)},
   {mysql_string_literal(generated_at)})
ON DUPLICATE KEY UPDATE
  content = VALUES(content),
  paragraphs_json = VALUES(paragraphs_json),
  rows_json = VALUES(rows_json),
  row_count = VALUES(row_count),
  source_pdf = VALUES(source_pdf),
  generated_at = VALUES(generated_at),
  updated_at = CURRENT_TIMESTAMP;
""".strip()
        )
    return "\n\n".join(statements) + "\n"


def run_sql(sql: str) -> None:
    command = build_mysql_command(mysql_client_path(), "SELECT 1;")[:-2]
    try:
        subprocess.run(
            command,
            input=sql.encode("utf-8"),
            capture_output=True,
            timeout=sample_db_query_timeout(),
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        detail = decode_mysql_output(exc.stderr or exc.stdout or b"").strip()
        raise RuntimeError(f"数据库写入失败：{detail}") from None


def main() -> int:
    parser = argparse.ArgumentParser(description="Import province low-altitude application scenarios from PDF into MySQL.")
    parser.add_argument("--source", default=str(DEFAULT_SOURCE), help="Source PDF path.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output JSON path.")
    parser.add_argument("--sql-dir", default=str(DEFAULT_SQL_DIR), help="Generated SQL directory.")
    parser.add_argument("--no-db", action="store_true", help="Only generate JSON/SQL, do not write MySQL.")
    args = parser.parse_args()

    source = Path(args.source)
    if not source.exists():
        matches = [item for item in Path(r"D:\person\Desktop").glob("*.pdf") if item.stat().st_size == 647463]
        if matches:
            source = matches[0]
        else:
            raise FileNotFoundError(source)
    payload = build_payload(source)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    sql_dir = Path(args.sql_dir)
    sql_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    sql_path = sql_dir / f"province_application_scenarios_upsert_{stamp}.sql"
    sql = build_sql(payload)
    sql_path.write_text(sql, encoding="utf-8")
    if not args.no_db:
        run_sql(sql)
    print(f"wrote {output}")
    print(f"wrote {sql_path}")
    print(f"province_count={payload['provinceCount']} row_count={sum(len((v.get('rows') or [])) for v in payload['regions'].values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
