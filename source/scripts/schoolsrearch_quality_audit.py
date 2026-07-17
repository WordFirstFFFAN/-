#!/usr/bin/env python3
"""Audit schoolsrearch output quality beyond schema validation."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from urllib.parse import urlparse


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = (
    PROJECT_ROOT
    / "source"
    / "generated"
    / "schoolsrearch_subagents"
    / "_merged_100_final"
    / "schoolsrearch_merged.json"
)
DEFAULT_OUT_DIR = PROJECT_ROOT / "source" / "generated" / "schoolsrearch_quality"

MISSING_TOKENS = {"", "未获取", "无", "暂无", "不详", "-"}
NON_RESEARCH_FIELDS = {
    "院校名称",
    "所在省份",
    "所在城市",
    "主要资料来源",
    "主要资料来源链接",
    "PDF来源链接",
    "核验日期",
    "来源备注",
}

HOME_PATHS = {"", "/"}
WEAK_DOMAINS = {
    "dxsbb.com",
    "www.dxsbb.com",
    "gaokao.cn",
    "www.gaokao.cn",
    "m.gaokao.cn",
    "zjgktb.com",
    "www.zjgktb.com",
}


def clean(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def is_missing(value: object) -> bool:
    return clean(value) in MISSING_TOKENS


def split_links(value: object) -> list[str]:
    text = clean(value)
    if not text:
        return []
    for sep in ["；", "\n", ",", "，"]:
        text = text.replace(sep, ";")
    return [item.strip() for item in text.split(";") if item.strip()]


def is_homepage_link(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.path.rstrip("/") in HOME_PATHS


def is_weak_link(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.netloc.lower() in WEAK_DOMAINS or is_homepage_link(url)


def audit(records: list[dict[str, object]]) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    fields = [key for key in records[0].keys() if not key.startswith("_") and key not in NON_RESEARCH_FIELDS]
    field_rows: list[dict[str, object]] = []
    for field in fields:
        missing = sum(1 for record in records if is_missing(record.get(field)))
        field_rows.append(
            {
                "field": field,
                "missing_count": missing,
                "missing_rate": round(missing / len(records), 4),
            }
        )

    school_rows: list[dict[str, object]] = []
    for record in records:
        missing_fields = [field for field in fields if is_missing(record.get(field))]
        links = split_links(record.get("主要资料来源链接"))
        weak_links = [link for link in links if is_weak_link(link)]
        school_rows.append(
            {
                "school": clean(record.get("院校名称")),
                "filled_count": len(fields) - len(missing_fields),
                "missing_count": len(missing_fields),
                "missing_fields": "；".join(missing_fields),
                "source_link_count": len(links),
                "weak_source_link_count": len(weak_links),
                "weak_source_links": "；".join(weak_links),
                "primary_source_links": "；".join(links),
            }
        )
    return field_rows, school_rows


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_summary(path: Path, field_rows: list[dict[str, object]], school_rows: list[dict[str, object]]) -> None:
    worst_fields = sorted(field_rows, key=lambda row: (-int(row["missing_count"]), str(row["field"])))[:10]
    worst_schools = sorted(school_rows, key=lambda row: (-int(row["missing_count"]), str(row["school"])))[:20]
    weak_source_count = sum(1 for row in school_rows if int(row["weak_source_link_count"]) > 0)
    lines = [
        "# schoolsrearch quality audit",
        "",
        f"- records: {len(school_rows)}",
        f"- fields: {len(field_rows)}",
        f"- schools_with_weak_sources: {weak_source_count}",
        "",
        "## Worst Fields",
        "",
        "| field | missing_count | missing_rate |",
        "|---|---:|---:|",
    ]
    for row in worst_fields:
        lines.append(f"| {row['field']} | {row['missing_count']} | {row['missing_rate']} |")
    lines.extend(["", "## Worst Schools", "", "| school | missing_count | filled_count | weak_source_link_count |", "|---|---:|---:|---:|"])
    for row in worst_schools:
        lines.append(
            f"| {row['school']} | {row['missing_count']} | {row['filled_count']} | {row['weak_source_link_count']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default=str(DEFAULT_INPUT))
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    args = parser.parse_args()

    records = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if not records:
        raise RuntimeError("No records to audit.")
    field_rows, school_rows = audit(records)
    out_dir = Path(args.out_dir)
    write_csv(out_dir / "field_missing.csv", field_rows)
    write_csv(out_dir / "school_quality.csv", school_rows)
    write_summary(out_dir / "quality_summary.md", field_rows, school_rows)
    print(json.dumps({"records": len(records), "out_dir": str(out_dir)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
