#!/usr/bin/env python3
"""Analyze graduate skill gaps from BOSS job records.

Reads lengjing.ylt_claw_jobs and upserts aggregated metrics into
lengjing.ylt_graduate_skill_gap. Source job rows are read-only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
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
TARGET_TABLE = "lengjing.ylt_graduate_skill_gap"

GRADUATE_EXPERIENCE_KEYWORDS = (
    "经验不限",
    "在校/应届",
    "应届",
    "在校",
)

GRADUATE_DESCRIPTION_KEYWORDS = (
    "应届",
    "在校",
    "无经验",
)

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
    "民用无人机驾驶员",
)

COMPOUND_SKILL_KEYWORDS = (
    "数据处理",
    "数据分析",
    "数据采集",
    "数据建模",
    "建模",
    "三维建模",
    "点云",
    "倾斜摄影",
    "实景三维",
    "Pix4D",
    "PIX4D",
    "pix4d",
    "DJI Terra",
    "大疆智图",
    "Terra",
    "GIS",
    "ArcGIS",
    "QGIS",
    "地理信息",
    "测绘地信",
    "Python",
    "C++",
    "Java",
    "编程",
    "脚本",
    "算法",
)

EXPERIENCE_PROJECT_KEYWORDS = (
    "行业经验",
    "项目经验",
    "工作经验",
    "实习经验",
    "相关经验",
    "从业经验",
    "有经验",
    "经验者优先",
    "项目经历",
    "项目管理",
    "交付经验",
)

EXTRA_CONDITION_KEYWORDS = (
    "C1",
    "c1",
    "驾照",
    "驾驶证",
    "出差",
    "全国范围",
    "驻场",
    "外勤",
    "抗压",
    "加班",
    "吃苦",
    "服从安排",
    "身体健康",
    "无犯罪",
    "色盲",
    "色弱",
    "高空",
    "夜间",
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


def contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def matched_keywords(text: str, keywords: tuple[str, ...]) -> list[str]:
    lowered = text.lower()
    return [keyword for keyword in keywords if keyword.lower() in lowered]


def percent(count: int, total: int) -> float:
    return round(count * 100 / total, 2) if total else 0.0


def safe_int(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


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


def is_graduate_eligible(row: dict[str, Any]) -> bool:
    experience = str(row.get("experience", ""))
    if contains_any(experience, GRADUATE_EXPERIENCE_KEYWORDS):
        return True
    return contains_any(str(row.get("description", "")), GRADUATE_DESCRIPTION_KEYWORDS)


def average_salary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    salaries = [value for row in rows if (value := salary_midpoint(row)) is not None]
    return {
        "count": len(salaries),
        "avgMonthlySalaryYuan": round(sum(salaries) / len(salaries), 2) if salaries else 0.0,
    }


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
               COALESCE(salary_max_yuan, 0) AS salary_max_yuan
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
            }
        )
    return rows


def build_ratio_metric(
    key: str,
    label: str,
    rows: list[dict[str, Any]],
    keywords: tuple[str, ...],
    generated_at: str,
    source: dict[str, Any],
) -> dict[str, Any]:
    count = 0
    keyword_counter: Counter[str] = Counter()
    title_counter: Counter[str] = Counter()
    for row in rows:
        text = combined_text(row)
        hits = matched_keywords(text, keywords)
        if not hits:
            continue
        count += 1
        keyword_counter.update(hits)
        title_counter[str(row.get("title") or "未命名岗位")] += 1
    return {
        "generatedAt": generated_at,
        "source": source,
        "metricKey": key,
        "label": label,
        "count": count,
        "total": len(rows),
        "percent": percent(count, len(rows)),
        "keywords": list(keywords),
        "keywordTop": [{"keyword": keyword, "count": value} for keyword, value in keyword_counter.most_common(20)],
        "titleTop": [{"title": title, "count": value} for title, value in title_counter.most_common(10)],
    }


def build_metrics(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    graduate_rows = [row for row in rows if is_graduate_eligible(row)]
    total_salary = average_salary(rows)
    graduate_salary = average_salary(graduate_rows)
    source = {
        "database": "lengjing",
        "table": "ylt_claw_jobs",
        "filter": SOURCE_FILTER,
        "baseFilter": "experience IN ('经验不限','在校/应届') OR experience contains 应届/在校 OR description contains 应届/在校/无经验",
        "total": len(rows),
        "graduateEligibleTotal": len(graduate_rows),
    }
    salary_gap = round(graduate_salary["avgMonthlySalaryYuan"] - total_salary["avgMonthlySalaryYuan"], 2)
    salary_gap_percent = (
        round(salary_gap * 100 / total_salary["avgMonthlySalaryYuan"], 2)
        if total_salary["avgMonthlySalaryYuan"]
        else 0.0
    )
    return {
        "graduate_job_base": {
            "generatedAt": generated_at,
            "source": source,
            "label": "应届可投递岗位基数",
            "graduateEligibleTotal": len(graduate_rows),
            "allJobTotal": len(rows),
            "graduateEligiblePercent": percent(len(graduate_rows), len(rows)),
            "experienceKeywords": list(GRADUATE_EXPERIENCE_KEYWORDS),
            "descriptionKeywords": list(GRADUATE_DESCRIPTION_KEYWORDS),
        },
        "certificate_requirement": build_ratio_metric(
            "certificate_requirement",
            "应届岗位仍要求持证占比",
            graduate_rows,
            CERTIFICATE_KEYWORDS,
            generated_at,
            source,
        ),
        "compound_skill_requirement": build_ratio_metric(
            "compound_skill_requirement",
            "要求复合技能占比",
            graduate_rows,
            COMPOUND_SKILL_KEYWORDS,
            generated_at,
            source,
        ),
        "experience_project_requirement": build_ratio_metric(
            "experience_project_requirement",
            "要求行业经验/项目经验占比",
            graduate_rows,
            EXPERIENCE_PROJECT_KEYWORDS,
            generated_at,
            source,
        ),
        "extra_condition_requirement": build_ratio_metric(
            "extra_condition_requirement",
            "要求 C1 驾照/出差/抗压等附加条件占比",
            graduate_rows,
            EXTRA_CONDITION_KEYWORDS,
            generated_at,
            source,
        ),
        "salary_comparison": {
            "generatedAt": generated_at,
            "source": source,
            "label": "应届可投递岗位总数 vs 全部岗位占比 + 平均薪资对比",
            "graduateEligibleTotal": len(graduate_rows),
            "allJobTotal": len(rows),
            "graduateEligiblePercent": percent(len(graduate_rows), len(rows)),
            "graduateEligibleSalary": graduate_salary,
            "allJobSalary": total_salary,
            "monthlySalaryGapYuan": salary_gap,
            "monthlySalaryGapPercent": salary_gap_percent,
        },
    }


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
