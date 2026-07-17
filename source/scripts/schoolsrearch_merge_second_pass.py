#!/usr/bin/env python3
"""Merge second-pass schoolsrearch fixes into refined output."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASE_JSON = (
    PROJECT_ROOT
    / "source"
    / "generated"
    / "schoolsrearch_refined"
    / "_merged_refined"
    / "schoolsrearch_refined_merged.json"
)
DEFAULT_SECOND_DIR = PROJECT_ROOT / "source" / "generated" / "schoolsrearch_refined_second_pass"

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
    "主要资料来源明细",
    "evidence",
}


def clean(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def is_missing(value: object) -> bool:
    return clean(value) in MISSING_TOKENS


def core_fields(record: dict[str, object]) -> list[str]:
    return [key for key in record if not key.startswith("_") and key not in NON_RESEARCH_FIELDS]


def merge_evidence(old: object, new: object) -> dict[str, object]:
    merged = old if isinstance(old, dict) else {}
    merged = dict(merged)
    if isinstance(new, dict):
        for field, items in new.items():
            if items:
                merged[field] = items
    return merged


def load_second(second_dir: Path) -> dict[str, dict[str, object]]:
    by_school: dict[str, dict[str, object]] = {}
    for path in sorted(second_dir.glob("pass_*/batch_final.json")):
        records = json.loads(path.read_text(encoding="utf-8"))
        for record in records:
            school = clean(record.get("院校名称"))
            if not school:
                raise RuntimeError(f"Missing school name in {path}")
            record["_second_pass_file"] = str(path.relative_to(PROJECT_ROOT))
            by_school[school] = record
    return by_school


def merge_records(base_records: list[dict[str, object]], second_by_school: dict[str, dict[str, object]]) -> list[dict[str, object]]:
    merged_records = []
    for record in base_records:
        school = clean(record.get("院校名称"))
        incoming = second_by_school.get(school)
        if not incoming:
            merged_records.append(record)
            continue
        merged = dict(record)
        for key, value in incoming.items():
            if key == "evidence":
                merged["evidence"] = merge_evidence(merged.get("evidence"), value)
            elif key.startswith("_"):
                merged[key] = value
            elif key in {"主要资料来源", "主要资料来源链接", "PDF来源链接", "核验日期", "来源备注"}:
                if not is_missing(value):
                    merged[key] = value
            elif not is_missing(value):
                merged[key] = value
        merged_records.append(merged)
    return merged_records


def quality_rows(records: list[dict[str, object]]) -> list[dict[str, object]]:
    rows = []
    for idx, record in enumerate(records, start=1):
        fields = core_fields(record)
        missing_fields = [field for field in fields if is_missing(record.get(field))]
        rows.append(
            {
                "record_id": idx,
                "院校名称": clean(record.get("院校名称")),
                "filled_count": len(fields) - len(missing_fields),
                "missing_count": len(missing_fields),
                "missing_fields": "；".join(missing_fields),
                "主要资料来源链接": clean(record.get("主要资料来源链接")),
                "second_pass_file": clean(record.get("_second_pass_file")),
            }
        )
    return rows


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_summary(path: Path, rows: list[dict[str, object]], second_count: int) -> None:
    avg = sum(int(row["filled_count"]) for row in rows) / len(rows)
    under5 = [row for row in rows if int(row["filled_count"]) < 5]
    lines = [
        "# schoolsrearch second pass summary",
        "",
        f"- records: {len(rows)}",
        f"- second_pass_records: {second_count}",
        f"- average_filled_core_fields: {avg:.2f}",
        f"- schools_under_5_filled_fields: {len(under5)}",
        "",
        "## Under 5",
        "",
        "| id | school | filled_count | missing_count |",
        "|---:|---|---:|---:|",
    ]
    for row in sorted(under5, key=lambda item: (int(item["filled_count"]), int(item["record_id"]))):
        lines.append(f"| {row['record_id']} | {row['院校名称']} | {row['filled_count']} | {row['missing_count']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-json", default=str(DEFAULT_BASE_JSON))
    parser.add_argument("--second-dir", default=str(DEFAULT_SECOND_DIR))
    args = parser.parse_args()

    second_dir = Path(args.second_dir)
    out_dir = second_dir / "_merged_second_pass"
    out_dir.mkdir(parents=True, exist_ok=True)
    base_records = json.loads(Path(args.base_json).read_text(encoding="utf-8"))
    second_by_school = load_second(second_dir)
    merged = merge_records(base_records, second_by_school)
    quality = quality_rows(merged)

    (out_dir / "schoolsrearch_second_pass_merged.json").write_text(
        json.dumps(merged, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_csv(out_dir / "quality_by_school.csv", quality)
    write_summary(out_dir / "summary.md", quality, len(second_by_school))
    print(json.dumps({"base": len(base_records), "second_pass": len(second_by_school), "merged": len(merged), "out_dir": str(out_dir)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
