#!/usr/bin/env python3
"""Merge schoolsrearch subagent outputs and report validation gaps."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = PROJECT_ROOT / "source" / "generated" / "schoolsrearch_subagents"
DEFAULT_OUTPUT = PROJECT_ROOT / "source" / "generated" / "schoolsrearch_subagents" / "_merged"

FINAL_FIELDS = [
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
    "主要资料来源",
    "主要资料来源链接",
    "PDF来源链接",
    "核验日期",
    "来源备注",
]


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def iter_school_dirs(root: Path) -> list[Path]:
    dirs = []
    for final_path in root.glob("batch_*/*/final.json"):
        dirs.append(final_path.parent)
    return sorted(dirs)


def validate(final: dict[str, Any], audit: dict[str, Any] | None) -> list[str]:
    issues: list[str] = []
    for field in FINAL_FIELDS:
        if field not in final:
            issues.append(f"missing_final_field:{field}")
    source_link = str(final.get("主要资料来源链接") or "")
    pdf_link = str(final.get("PDF来源链接") or "")
    if source_link and not source_link.startswith(("http://", "https://")):
        issues.append("invalid_primary_source_link")
    if pdf_link and not pdf_link.startswith(("http://", "https://")):
        issues.append("invalid_pdf_link")
    if not source_link:
        non_empty = [
            field for field in FINAL_FIELDS[:19]
            if str(final.get(field) or "").strip() not in {"", "未获取"}
        ]
        if len(non_empty) > 4:
            issues.append("many_values_without_primary_source_link")
    if audit is None:
        issues.append("missing_audit_json")
        return issues
    evidence = audit.get("field_evidence") or {}
    if not isinstance(evidence, dict):
        issues.append("invalid_field_evidence")
        return issues
    for field, value in final.items():
        if field not in FINAL_FIELDS[:19]:
            continue
        if str(value or "").strip() in {"", "未获取"}:
            continue
        # Existing source Excel may contain values before audit. Flag only if no global source exists either.
        if field not in evidence and not source_link:
            issues.append(f"value_without_evidence:{field}")
    for field, ev in evidence.items():
        if not isinstance(ev, dict):
            issues.append(f"invalid_evidence:{field}")
            continue
        if not (ev.get("source_url") or ev.get("source_page_url") or ev.get("source_pdf_url")):
            issues.append(f"evidence_without_link:{field}")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    records = []
    issues_rows = []
    for school_dir in iter_school_dirs(args.input):
        final_path = school_dir / "final.json"
        audit_path = school_dir / "audit.json"
        final = read_json(final_path)
        audit = read_json(audit_path) if audit_path.exists() else None
        issues = validate(final, audit)
        record = {field: final.get(field, "") for field in FINAL_FIELDS}
        record["_dir"] = str(school_dir)
        record["_issue_count"] = len(issues)
        records.append(record)
        for issue in issues:
            issues_rows.append({"院校名称": final.get("院校名称", school_dir.name), "issue": issue, "dir": str(school_dir)})

    with (args.output / "schoolsrearch_merged.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[*FINAL_FIELDS, "_dir", "_issue_count"])
        writer.writeheader()
        writer.writerows(records)
    (args.output / "schoolsrearch_merged.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.output / "validation_issues.json").write_text(json.dumps(issues_rows, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# schoolsrearch merge summary",
        "",
        f"- generated_at: {dt.datetime.now().isoformat(timespec='seconds')}",
        f"- records: {len(records)}",
        f"- issue_rows: {len(issues_rows)}",
        "",
        "| school | issue_count | primary_source | dir |",
        "|---|---:|---|---|",
    ]
    for record in records:
        lines.append(
            f"| {record.get('院校名称','')} | {record['_issue_count']} | {record.get('主要资料来源链接','')} | {record['_dir']} |"
        )
    (args.output / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(args.output / "summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
