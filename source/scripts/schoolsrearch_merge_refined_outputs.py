#!/usr/bin/env python3
"""Merge refined schoolsrearch batch outputs and run quality checks."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASE_DIR = PROJECT_ROOT / "source" / "generated" / "schoolsrearch_refined"
DEFAULT_ORIGINAL_JSON = (
    PROJECT_ROOT
    / "source"
    / "generated"
    / "schoolsrearch_subagents"
    / "_merged_100_final"
    / "schoolsrearch_merged.json"
)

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


def count_filled(record: dict[str, object]) -> int:
    return sum(1 for field in core_fields(record) if not is_missing(record.get(field)))


def load_refined(base_dir: Path) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for batch_final in sorted(base_dir.glob("batch_*/batch_final.json")):
        batch_records = json.loads(batch_final.read_text(encoding="utf-8"))
        if not isinstance(batch_records, list):
            raise RuntimeError(f"{batch_final} must contain a list")
        for record in batch_records:
            record["_batch_final"] = str(batch_final.relative_to(PROJECT_ROOT))
        records.extend(batch_records)
    return records


def merge_with_original(original: list[dict[str, object]], refined: list[dict[str, object]]) -> list[dict[str, object]]:
    by_school = {clean(record.get("院校名称")): record for record in refined}
    merged: list[dict[str, object]] = []
    for source in original:
        school = clean(source.get("院校名称"))
        incoming = by_school.get(school)
        if not incoming:
            merged.append(source)
            continue
        combined = dict(source)
        for key, value in incoming.items():
            if key == "evidence" or key.startswith("_"):
                combined[key] = value
            elif not is_missing(value):
                combined[key] = value
            elif is_missing(combined.get(key)):
                combined[key] = value
        combined["_refined_filled_count"] = count_filled(combined)
        combined["_original_filled_count"] = count_filled(source)
        merged.append(combined)
    return merged


def write_csv(path: Path, records: list[dict[str, object]]) -> None:
    keys: list[str] = []
    for record in records:
        for key in record:
            if key == "evidence":
                continue
            if key not in keys:
                keys.append(key)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        for record in records:
            row = {key: record.get(key) for key in keys}
            writer.writerow(row)


def quality_rows(records: list[dict[str, object]]) -> list[dict[str, object]]:
    rows = []
    for record in records:
        fields = core_fields(record)
        missing_fields = [field for field in fields if is_missing(record.get(field))]
        evidence = record.get("evidence") if isinstance(record.get("evidence"), dict) else {}
        evidence_fields = [field for field, items in evidence.items() if items]
        rows.append(
            {
                "院校名称": clean(record.get("院校名称")),
                "filled_count": len(fields) - len(missing_fields),
                "missing_count": len(missing_fields),
                "missing_fields": "；".join(missing_fields),
                "evidence_field_count": len(evidence_fields),
                "主要资料来源链接": clean(record.get("主要资料来源链接")),
            }
        )
    return rows


def write_quality_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_summary(path: Path, records: list[dict[str, object]], quality: list[dict[str, object]]) -> None:
    completed = sum(1 for record in records if record.get("_batch_final"))
    avg_filled = sum(int(row["filled_count"]) for row in quality) / len(quality)
    under_5 = [row for row in quality if int(row["filled_count"]) < 5]
    lines = [
        "# schoolsrearch refined merge summary",
        "",
        f"- records: {len(records)}",
        f"- refined_records: {completed}",
        f"- average_filled_core_fields: {avg_filled:.2f}",
        f"- schools_under_5_filled_fields: {len(under_5)}",
        "",
        "## Schools Under 5 Filled Fields",
        "",
        "| school | filled_count | missing_count |",
        "|---|---:|---:|",
    ]
    for row in sorted(under_5, key=lambda item: (int(item["filled_count"]), item["院校名称"])):
        lines.append(f"| {row['院校名称']} | {row['filled_count']} | {row['missing_count']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", default=str(DEFAULT_BASE_DIR))
    parser.add_argument("--original-json", default=str(DEFAULT_ORIGINAL_JSON))
    args = parser.parse_args()

    base_dir = Path(args.base_dir)
    out_dir = base_dir / "_merged_refined"
    out_dir.mkdir(parents=True, exist_ok=True)
    original = json.loads(Path(args.original_json).read_text(encoding="utf-8"))
    refined = load_refined(base_dir)
    merged = merge_with_original(original, refined)
    quality = quality_rows(merged)

    (out_dir / "schoolsrearch_refined_merged.json").write_text(
        json.dumps(merged, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_csv(out_dir / "schoolsrearch_refined_merged.csv", merged)
    write_quality_csv(out_dir / "quality_by_school.csv", quality)
    write_summary(out_dir / "summary.md", merged, quality)
    print(json.dumps({"original": len(original), "refined": len(refined), "merged": len(merged), "out_dir": str(out_dir)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
