#!/usr/bin/env python3
"""Analyze urgent talent types from BOSS job records.

Reads lengjing.ylt_claw_jobs and upserts aggregated metrics into
lengjing.ylt_urgent_talent_types. Source job rows are read-only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from policy_content_server import (  # noqa: E402
    build_mysql_command,
    decode_mysql_output,
    resolve_mysql_client,
    sample_db_query_timeout,
    unescape_mysql_batch_value,
)

SOURCE_FILTER = "status = 1 AND delete_time = 0 AND source = 'boss'"
TARGET_TABLE = "lengjing.ylt_urgent_talent_types"

CERTIFICATE_KEYWORDS = (
    "CAAC",
    "AOPA",
    "UTC",
    "ASFC",
    "执照",
    "驾驶员执照",
    "无人机驾驶证",
    "无人机证",
    "操作证",
    "合格证",
    "飞行证",
    "机长证",
    "超视距",
    "视距内",
)

COMPOUND_SKILL_KEYWORDS = (
    "数据处理",
    "数据分析",
    "数据采集",
    "建模",
    "三维建模",
    "点云",
    "倾斜摄影",
    "Pix4D",
    "PIX4D",
    "pix4d",
    "DJI Terra",
    "大疆智图",
    "GIS",
    "ArcGIS",
    "QGIS",
    "Python",
    "C++",
    "Java",
    "编程",
    "算法",
)

TYPE_RULES: tuple[dict[str, Any], ...] = (
    {
        "key": "plant_protection",
        "label": "植保",
        "keywords": ("植保", "农业", "农林", "飞防", "喷洒", "农药", "播撒"),
    },
    {
        "key": "instructor",
        "label": "教员",
        "keywords": ("教员", "教师", "老师", "教练", "讲师", "培训", "助教", "教学", "课程"),
    },
    {
        "key": "flight_control_rd",
        "label": "飞控研发",
        "keywords": ("飞控", "研发", "嵌入式", "算法", "导航", "控制律", "航电", "硬件", "软件开发", "C++", "Python"),
    },
    {
        "key": "test",
        "label": "测试",
        "keywords": ("测试", "试飞", "试验", "实验", "验证", "测试工程师"),
    },
    {
        "key": "structure",
        "label": "结构",
        "keywords": ("结构", "机械", "机电", "强度", "复合材料", "工艺", "装配", "结构工程师"),
    },
    {
        "key": "product_manager",
        "label": "产品经理",
        "keywords": ("产品经理", "产品专员", "产品运营", "产品规划", "需求分析", "原型"),
    },
    {
        "key": "technical_support",
        "label": "技术支持",
        "keywords": ("技术支持", "售后", "运维", "实施", "交付", "解决方案", "客户支持", "技术服务"),
    },
    {
        "key": "pilot",
        "label": "飞手",
        "keywords": ("飞手", "驾驶员", "操控员", "操作员", "机长", "航拍", "巡检", "吊运", "飞行员"),
    },
)


def mysql_client_path() -> Path | str:
    candidates = [
        PROJECT_ROOT / ".localdb" / "mariadb-10.11.16-winx64" / "bin" / "mysql.exe",
        PROJECT_ROOT / ".local-mysql" / "mysql-8.0.46-winx64" / "bin" / "mysql.exe",
    ]
    candidates.extend((PROJECT_ROOT / ".local-mysql").glob("mysql-*-winx64/bin/mysql.exe"))
    return resolve_mysql_client(candidates)


def run_lengjing_query(query: str) -> list[dict[str, str]]:
    command = build_mysql_command(mysql_client_path(), query)
    try:
        completed = subprocess.run(command, capture_output=True, timeout=sample_db_query_timeout(), check=True)
    except subprocess.CalledProcessError as exc:
        detail = decode_mysql_output(exc.stderr or exc.stdout or b"").strip()
        raise RuntimeError(f"数据库查询失败：{detail}") from exc
    stdout = decode_mysql_output(completed.stdout)
    lines = [line for line in stdout.splitlines() if line.strip()]
    if not lines:
        return []
    headers = lines[0].split("\t")
    rows: list[dict[str, str]] = []
    for line in lines[1:]:
        values = [unescape_mysql_batch_value(value) for value in line.split("\t")]
        rows.append({header: values[index] if index < len(values) else "" for index, header in enumerate(headers)})
    return rows


def run_lengjing_statement(query: str) -> None:
    command = build_mysql_command(mysql_client_path(), query)
    try:
        subprocess.run(command, capture_output=True, timeout=sample_db_query_timeout(), check=True)
    except subprocess.CalledProcessError as exc:
        detail = decode_mysql_output(exc.stderr or exc.stdout or b"").strip()
        raise RuntimeError(f"数据库写入失败：{detail}") from exc


def mysql_literal(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"


def decode_hex_text(value: str) -> str:
    if not value:
        return ""
    try:
        return bytes.fromhex(value).decode("utf-8", errors="replace")
    except ValueError:
        return value


def safe_int(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def percent(count: int, total: int) -> float:
    return round(count * 100 / total, 2) if total else 0.0


def combined_text(row: dict[str, Any]) -> str:
    return "\n".join(
        [
            str(row.get("title", "")),
            str(row.get("description", "")),
            str(row.get("qualification", "")),
            str(row.get("experience", "")),
            str(row.get("job_tags", "")),
        ]
    )


def salary_midpoint(row: dict[str, Any]) -> float | None:
    minimum = safe_int(str(row.get("salary_min_yuan", "")))
    maximum = safe_int(str(row.get("salary_max_yuan", "")))
    if minimum <= 0 and maximum <= 0:
        return None
    if maximum <= 0:
        maximum = minimum
    if minimum <= 0:
        minimum = maximum
    return (minimum + maximum) / 2


def annual_salary(row: dict[str, Any]) -> float | None:
    monthly = salary_midpoint(row)
    if monthly is None:
        return None
    months = safe_int(str(row.get("salary_extra_months", ""))) or 12
    return monthly * months


def experience_years(raw: str) -> float:
    text = (raw or "").strip()
    if not text or "不限" in text or "应届" in text or "在校" in text or "无经验" in text:
        return 0.0
    if "1年以内" in text or "一年以内" in text:
        return 0.5
    if "10" in text:
        return 10.0
    if "5-10" in text or "5～10" in text or "5到10" in text:
        return 7.5
    if "3-5" in text or "3～5" in text or "3到5" in text:
        return 4.0
    if "1-3" in text or "1～3" in text or "1到3" in text:
        return 2.0
    return 1.0


def classify_type(row: dict[str, Any]) -> dict[str, Any] | None:
    title = str(row.get("title", ""))
    for rule in TYPE_RULES:
        if contains_any(title, rule["keywords"]):
            return rule
    text = combined_text(row)
    for rule in TYPE_RULES:
        if contains_any(text, rule["keywords"]):
            return rule
    return None


def fetch_jobs() -> list[dict[str, Any]]:
    encoded_rows = run_lengjing_query(
        f"""
        SELECT id,
               HEX(COALESCE(title, '')) AS title_hex,
               HEX(COALESCE(description, '')) AS description_hex,
               HEX(COALESCE(qualification, '')) AS qualification_hex,
               HEX(COALESCE(experience, '')) AS experience_hex,
               HEX(COALESCE(job_tags, '')) AS job_tags_hex,
               COALESCE(salary_min_yuan, 0) AS salary_min_yuan,
               COALESCE(salary_max_yuan, 0) AS salary_max_yuan,
               COALESCE(salary_extra_months, 0) AS salary_extra_months
        FROM lengjing.ylt_claw_jobs
        WHERE {SOURCE_FILTER};
        """
    )
    rows: list[dict[str, Any]] = []
    for row in encoded_rows:
        rows.append(
            {
                "id": row.get("id", ""),
                "title": decode_hex_text(row.get("title_hex", "")),
                "description": decode_hex_text(row.get("description_hex", "")),
                "qualification": decode_hex_text(row.get("qualification_hex", "")),
                "experience": decode_hex_text(row.get("experience_hex", "")),
                "job_tags": decode_hex_text(row.get("job_tags_hex", "")),
                "salary_min_yuan": safe_int(row.get("salary_min_yuan", "")),
                "salary_max_yuan": safe_int(row.get("salary_max_yuan", "")),
                "salary_extra_months": safe_int(row.get("salary_extra_months", "")),
            }
        )
    return rows


def average(values: list[float]) -> float:
    return round(sum(values) / len(values), 2) if values else 0.0


def max_or_one(values: list[float]) -> float:
    value = max(values) if values else 0.0
    return value if value > 0 else 1.0


def build_metrics(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    grouped: dict[str, dict[str, Any]] = {
        rule["key"]: {"rule": rule, "rows": []}
        for rule in TYPE_RULES
    }
    unclassified: list[dict[str, Any]] = []
    for row in rows:
        rule = classify_type(row)
        if rule is None:
            unclassified.append(row)
            continue
        grouped[rule["key"]]["rows"].append(row)

    type_rows: list[dict[str, Any]] = []
    for key, group in grouped.items():
        bucket_rows = group["rows"]
        certificate_count = sum(1 for row in bucket_rows if contains_any(combined_text(row), CERTIFICATE_KEYWORDS))
        compound_count = sum(1 for row in bucket_rows if contains_any(combined_text(row), COMPOUND_SKILL_KEYWORDS))
        exp_values = [experience_years(str(row.get("experience", ""))) for row in bucket_rows]
        monthly_values = [value for row in bucket_rows if (value := salary_midpoint(row)) is not None]
        annual_values = [value for row in bucket_rows if (value := annual_salary(row)) is not None]
        type_rows.append(
            {
                "key": key,
                "label": group["rule"]["label"],
                "keywords": list(group["rule"]["keywords"]),
                "jobCount": len(bucket_rows),
                "jobPercent": percent(len(bucket_rows), len(rows)),
                "certificateCount": certificate_count,
                "certificatePercent": percent(certificate_count, len(bucket_rows)),
                "compoundSkillCount": compound_count,
                "compoundSkillPercent": percent(compound_count, len(bucket_rows)),
                "avgExperienceYears": average(exp_values),
                "salarySampleCount": len(monthly_values),
                "avgMonthlySalaryYuan": average(monthly_values),
                "medianMonthlySalaryYuan": round(float(median(monthly_values)), 2) if monthly_values else 0.0,
                "avgAnnualSalaryYuan": average(annual_values),
                "medianAnnualSalaryYuan": round(float(median(annual_values)), 2) if annual_values else 0.0,
            }
        )

    max_count = max_or_one([float(item["jobCount"]) for item in type_rows])
    max_salary = max_or_one([float(item["avgMonthlySalaryYuan"]) for item in type_rows])
    max_experience = max_or_one([float(item["avgExperienceYears"]) for item in type_rows])
    for item in type_rows:
        demand_score = float(item["jobCount"]) / max_count
        requirement_score = (
            float(item["certificatePercent"]) / 100 * 0.35
            + float(item["compoundSkillPercent"]) / 100 * 0.35
            + float(item["avgExperienceYears"]) / max_experience * 0.30
        )
        salary_score = float(item["avgMonthlySalaryYuan"]) / max_salary
        scarcity_index = round((demand_score * 0.40 + requirement_score * 0.35 + salary_score * 0.25) * 100, 2)
        item["scores"] = {
            "demandScore": round(demand_score, 4),
            "requirementScore": round(requirement_score, 4),
            "salaryScore": round(salary_score, 4),
            "scarcityIndex": scarcity_index,
            "weights": {"demand": 0.40, "requirement": 0.35, "salary": 0.25},
        }

    ranked = sorted(type_rows, key=lambda item: (-item["scores"]["scarcityIndex"], -item["jobCount"], item["label"]))
    for rank, item in enumerate(ranked, start=1):
        item["rank"] = rank
    by_key = {item["key"]: item for item in ranked}
    source = {
        "database": "lengjing",
        "table": "ylt_claw_jobs",
        "filter": SOURCE_FILTER,
        "total": len(rows),
        "classifiedTotal": len(rows) - len(unclassified),
        "unclassifiedTotal": len(unclassified),
    }
    metrics = {
        "overall_ranking": {
            "generatedAt": generated_at,
            "source": source,
            "label": "急需紧缺人才类型整体排名",
            "ranking": [
                {
                    "rank": item["rank"],
                    "key": item["key"],
                    "label": item["label"],
                    "jobCount": item["jobCount"],
                    "jobPercent": item["jobPercent"],
                    "scarcityIndex": item["scores"]["scarcityIndex"],
                }
                for item in ranked
            ],
            "unclassified": {
                "count": len(unclassified),
                "percent": percent(len(unclassified), len(rows)),
            },
        }
    }
    for rule in TYPE_RULES:
        item = by_key[rule["key"]]
        metrics[f"type_{rule['key']}"] = {
            "generatedAt": generated_at,
            "source": source,
            "label": item["label"],
            "type": item,
        }
    return metrics


def ensure_target_table() -> None:
    run_lengjing_statement(
        f"""
        CREATE TABLE IF NOT EXISTS {TARGET_TABLE} (
          metric_key VARCHAR(64) NOT NULL,
          metric_value JSON NOT NULL,
          updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
          PRIMARY KEY (metric_key)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """
    )


def upsert_metrics(metrics: dict[str, dict[str, Any]]) -> None:
    for metric_key, metric_value in metrics.items():
        payload = json.dumps(metric_value, ensure_ascii=False, separators=(",", ":"))
        run_lengjing_statement(
            f"""
            INSERT INTO {TARGET_TABLE} (metric_key, metric_value, updated_at)
            VALUES ({mysql_literal(metric_key)}, {mysql_literal(payload)}, NOW())
            ON DUPLICATE KEY UPDATE
              metric_value = VALUES(metric_value),
              updated_at = VALUES(updated_at);
            """
        )


def main() -> int:
    if not shutil.which("cmd") and os.name == "nt":
        raise RuntimeError("Windows shell environment is unavailable.")
    rows = fetch_jobs()
    metrics = build_metrics(rows)
    ensure_target_table()
    upsert_metrics(metrics)
    print(json.dumps({"ok": True, "metrics": metrics}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
