#!/usr/bin/env python3
"""Offline analysis for enterprise recruitment pain points.

The script reads BOSS job records from lengjing.ylt_claw_jobs and upserts
aggregated metrics into lengjing.ylt_recruitment_painpoint.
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
    normalize_experience_level,
    resolve_mysql_client,
    sample_db_query_timeout,
    unescape_mysql_batch_value,
)

SOURCE_FILTER = "status = 1 AND delete_time = 0 AND source = 'boss'"
TARGET_TABLE = "lengjing.ylt_recruitment_painpoint"

CERTIFICATE_KEYWORDS = (
    "CAAC",
    "AOPA",
    "UTC",
    "无人机驾驶员执照",
    "无人机驾驶证",
    "驾驶员执照",
    "操控员执照",
    "操作证",
    "飞行证",
    "合格证",
    "民用无人机驾驶员",
    "超视距",
    "视距内",
    "机长证",
    "执照",
)

FLIGHT_KEYWORDS = (
    "飞行",
    "飞手",
    "飞控",
    "航拍",
    "巡检",
    "植保",
    "操控",
    "驾驶",
    "航线规划",
    "无人机操作",
)

ADDITIONAL_SKILL_KEYWORDS = {
    "数据处理": ("数据处理", "数据分析", "数据整理", "数据采集", "数据建模", "点云", "影像处理"),
    "建模": ("建模", "三维建模", "倾斜摄影", "实景三维", "数字孪生"),
    "Pix4D": ("Pix4D", "PIX4D", "pix4d"),
    "DJI Terra": ("DJI Terra", "大疆智图", "Terra"),
    "GIS": ("GIS", "ArcGIS", "QGIS", "地理信息", "测绘地信"),
    "编程": ("Python", "C++", "Java", "脚本", "编程", "算法", "二次开发"),
    "CAD": ("CAD", "AutoCAD", "CASS"),
    "摄影摄像": ("摄影", "摄像", "剪辑", "视频", "航拍后期"),
    "项目管理": ("项目管理", "方案编写", "客户沟通", "招投标", "交付"),
}

DATA_PROCESSING_KEYWORDS = (
    "数据处理",
    "数据分析",
    "数据整理",
    "数据采集",
    "建模",
    "三维建模",
    "点云",
    "影像处理",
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
)

COMPLIANCE_KEYWORDS = (
    "空域",
    "法规",
    "合规",
    "禁飞区",
    "报备",
    "管理条例",
    "飞行许可",
    "飞行审批",
    "适航",
    "民航局",
    "监管",
    "安全规范",
    "运行规范",
)

EXPERIENCE_LEVELS = ("无经验", "1-3年", "3-5年", "5-10年", "10年以上")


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
        raise RuntimeError(f"数据库命令失败：{detail}") from exc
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


def contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def matched_keywords(text: str, keywords: tuple[str, ...]) -> list[str]:
    lowered = text.lower()
    return [keyword for keyword in keywords if keyword.lower() in lowered]


def percent(count: int, total: int) -> float:
    return round(count * 100 / total, 2) if total else 0.0


def combined_text(row: dict[str, str]) -> str:
    return "\n".join(
        [
            row.get("title", ""),
            row.get("description", ""),
            row.get("qualification", ""),
            row.get("job_tags", ""),
        ]
    )


def fetch_jobs() -> list[dict[str, str]]:
    encoded_rows = run_lengjing_query(
        f"""
        SELECT id,
               HEX(COALESCE(title, '')) AS title_hex,
               HEX(COALESCE(description, '')) AS description_hex,
               HEX(COALESCE(qualification, '')) AS qualification_hex,
               HEX(COALESCE(experience, '')) AS experience_hex,
               HEX(COALESCE(job_tags, '')) AS job_tags_hex
        FROM lengjing.ylt_claw_jobs
        WHERE {SOURCE_FILTER};
        """
    )
    rows: list[dict[str, str]] = []
    for row in encoded_rows:
        rows.append(
            {
                "id": row.get("id", ""),
                "title": decode_hex_text(row.get("title_hex", "")),
                "description": decode_hex_text(row.get("description_hex", "")),
                "qualification": decode_hex_text(row.get("qualification_hex", "")),
                "experience": decode_hex_text(row.get("experience_hex", "")),
                "job_tags": decode_hex_text(row.get("job_tags_hex", "")),
            }
        )
    return rows


def decode_hex_text(value: str) -> str:
    if not value:
        return ""
    try:
        return bytes.fromhex(value).decode("utf-8", errors="replace")
    except ValueError:
        return value


def build_metrics(rows: list[dict[str, str]]) -> dict[str, dict[str, Any]]:
    total = len(rows)
    certificate_count = 0
    compliance_count = 0
    flight_data_count = 0
    experienced_count = 0
    certificate_keyword_counter: Counter[str] = Counter()
    compliance_keyword_counter: Counter[str] = Counter()
    additional_skill_counter: Counter[str] = Counter()
    experience_counts: Counter[str] = Counter({level: 0 for level in EXPERIENCE_LEVELS})
    experience_raw_counter: Counter[str] = Counter()

    for row in rows:
        text = combined_text(row)

        certificate_hits = matched_keywords(text, CERTIFICATE_KEYWORDS)
        if certificate_hits:
            certificate_count += 1
            certificate_keyword_counter.update(certificate_hits)

        compliance_hits = matched_keywords(text, COMPLIANCE_KEYWORDS)
        if compliance_hits:
            compliance_count += 1
            compliance_keyword_counter.update(compliance_hits)

        has_additional_skill = False
        for skill, keywords in ADDITIONAL_SKILL_KEYWORDS.items():
            if contains_any(text, keywords):
                additional_skill_counter[skill] += 1
                has_additional_skill = True
        if contains_any(text, FLIGHT_KEYWORDS) and contains_any(text, DATA_PROCESSING_KEYWORDS):
            flight_data_count += 1

        raw_experience = row.get("experience", "")
        level = normalize_experience_level(raw_experience)
        experience_counts[level] += 1
        experience_raw_counter[raw_experience or "空白"] += 1
        if raw_experience.strip() and level != "无经验":
            experienced_count += 1

    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    base_source = {
        "database": "lengjing",
        "table": "ylt_claw_jobs",
        "filter": SOURCE_FILTER,
        "total": total,
    }
    return {
        "certificate_requirement": {
            "generatedAt": generated_at,
            "source": base_source,
            "label": "持证要求占比",
            "count": certificate_count,
            "total": total,
            "percent": percent(certificate_count, total),
            "keywords": list(CERTIFICATE_KEYWORDS),
            "keywordTop": [
                {"keyword": keyword, "count": count}
                for keyword, count in certificate_keyword_counter.most_common(20)
            ],
        },
        "compound_skill_requirement": {
            "generatedAt": generated_at,
            "source": base_source,
            "label": "复合型技能要求",
            "additionalSkillTop": [
                {"skill": skill, "count": count, "percent": percent(count, total)}
                for skill, count in additional_skill_counter.most_common()
            ],
            "flightDataCompound": {
                "count": flight_data_count,
                "total": total,
                "percent": percent(flight_data_count, total),
                "flightKeywords": list(FLIGHT_KEYWORDS),
                "dataProcessingKeywords": list(DATA_PROCESSING_KEYWORDS),
            },
        },
        "policy_compliance_requirement": {
            "generatedAt": generated_at,
            "source": base_source,
            "label": "政策合规要求占比",
            "count": compliance_count,
            "total": total,
            "percent": percent(compliance_count, total),
            "keywords": list(COMPLIANCE_KEYWORDS),
            "keywordTop": [
                {"keyword": keyword, "count": count}
                for keyword, count in compliance_keyword_counter.most_common(20)
            ],
        },
        "experience_requirement_distribution": {
            "generatedAt": generated_at,
            "source": base_source,
            "label": "经验要求分布",
            "experiencedCount": experienced_count,
            "experiencedPercent": percent(experienced_count, total),
            "distribution": [
                {"level": level, "count": experience_counts[level], "percent": percent(experience_counts[level], total)}
                for level in EXPERIENCE_LEVELS
            ],
            "rawTop": [
                {"experience": raw, "count": count}
                for raw, count in experience_raw_counter.most_common(20)
            ],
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
