#!/usr/bin/env python3
"""Query nationwide city-level UAV industry-chain counts from local lengjing MySQL.

The script is intentionally SELECT-only. It shells out to the local mysql.exe
client so no extra Python database dependency is required.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

# === Configurable classification rules (edit here first) =====================
# SQL snippets below are appended inside SUM(CASE WHEN <rule> THEN 1 ELSE 0 END).
# Main signal is BusScop (business scope long text); a few rules also use Chain or
# Industry where it materially improves stability against the Guangdong reference.
KEYWORD_MAP: dict[str, dict[str, str]] = {
    "motor": {
        "label": "电机",
        "rule": "BusScop LIKE '%电机%'",
    },
    "battery": {
        "label": "电池",
        "rule": "BusScop LIKE '%电池%'",
    },
    "lidar": {
        "label": "激光雷达",
        "rule": "BusScop LIKE '%激光雷达%' OR BusScop LIKE '%激光雷射%' OR BusScop LIKE '%LiDAR%'",
    },
    "civilian_uav": {
        "label": "民用无人机",
        "rule": "BusScop LIKE '%无人机%' AND Industry LIKE '%制造%'",
    },
    "agri_plant_protection": {
        "label": "农林植保",
        "rule": "BusScop LIKE '%农林植保%' OR BusScop LIKE '%植保无人机%' OR BusScop LIKE '%农业植保%' OR (BusScop LIKE '%无人机%' AND (BusScop LIKE '%农业%' OR BusScop LIKE '%农林%' OR BusScop LIKE '%植保%' OR BusScop LIKE '%喷洒%'))",
    },
    "power_remote_sensing": {
        "label": "电力遥感",
        "rule": "(BusScop LIKE '%电力%' AND (BusScop LIKE '%巡检%' OR BusScop LIKE '%遥感%' OR BusScop LIKE '%航测%' OR BusScop LIKE '%无人机%')) OR (BusScop LIKE '%电网%' AND (BusScop LIKE '%巡检%' OR BusScop LIKE '%无人机%'))",
    },
    "aerial_camera": {
        "label": "航摄相机",
        "rule": "BusScop LIKE '%航摄%' OR BusScop LIKE '%航空摄影%' OR BusScop LIKE '%航空相机%' OR BusScop LIKE '%航拍%' OR (BusScop LIKE '%无人机%' AND (BusScop LIKE '%摄影%' OR BusScop LIKE '%摄像%' OR BusScop LIKE '%相机%'))",
    },
    "flight_control_nav": {
        "label": "飞控导航",
        "rule": "BusScop LIKE '%飞控%' OR BusScop LIKE '%飞行控制%' OR BusScop LIKE '%惯性导航%' OR BusScop LIKE '%导航系统%' OR (BusScop LIKE '%无人机%' AND BusScop LIKE '%控制系统%')",
    },
}
ACTIVE_REG_STATUS = (
    "存续（在营、开业、在册）",
    "在营（开业）企业",
    "开业",
    "存续",
    "正常",
    "在业",
)
DEFAULT_MYSQL_CANDIDATES = (
    Path(".localdb/mariadb-10.11.16-winx64/bin/mysql.exe"),
    Path(".local-mysql/mysql-8.0.46-winx64/bin/mysql.exe"),
)
DEFAULT_OUTPUT_DIR = Path("source/generated/industry_chain")
REFERENCE_SHENZHEN = {"motor": 407, "battery": 736, "civilian_uav": 509}


@dataclass(frozen=True)
class DbConfig:
    host: str
    port: int
    user: str
    password: str
    database: str
    mysql: Path


def sql_literal(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"


def resolve_mysql(project_root: Path, explicit: str | None = None) -> Path:
    candidates = [Path(explicit)] if explicit else []
    candidates.extend(project_root / candidate for candidate in DEFAULT_MYSQL_CANDIDATES)
    found = shutil.which("mysql")
    if found:
        candidates.append(Path(found))
    for candidate in candidates:
        if candidate and candidate.exists():
            return candidate.resolve()
    raise SystemExit("找不到 mysql.exe；请用 --mysql 指定客户端路径，或确认 .localdb/.local-mysql 存在。")


def build_status_condition(active_only: bool) -> str:
    if not active_only:
        return "1=1"
    statuses = ", ".join(sql_literal(status) for status in ACTIVE_REG_STATUS)
    return f"(RegStatus IS NULL OR RegStatus IN ({statuses}))"


def build_query(province: str | None, active_only: bool) -> str:
    where_parts = [build_status_condition(active_only), "ProvNm IS NOT NULL", "CityNm IS NOT NULL", "CityNm <> ''"]
    if province:
        where_parts.append(f"ProvNm = {sql_literal(province)}")
    where_clause = " AND ".join(f"({part})" for part in where_parts)
    metric_selects = [
        f"SUM(CASE WHEN ({config['rule']}) THEN 1 ELSE 0 END) AS `{key}`"
        for key, config in KEYWORD_MAP.items()
    ]
    select_columns = [
        "COALESCE(ProvNm, '') AS province",
        "COALESCE(CityNm, '') AS city",
        "COUNT(*) AS total",
        *metric_selects,
    ]
    return f"""
SELECT
  {',\n  '.join(select_columns)}
FROM resset_lecocompinduinfo
WHERE {where_clause}
GROUP BY ProvNm, CityNm
ORDER BY ProvNm, CityNm;
""".strip()


def run_mysql_query(db: DbConfig, query: str) -> list[dict[str, str]]:
    command = [
        str(db.mysql),
        "--protocol=tcp",
        f"--host={db.host}",
        f"--port={db.port}",
        f"--user={db.user}",
        f"--password={db.password}",
        "--default-character-set=utf8mb4",
        "--batch",
        "--raw",
        db.database,
        "-e",
        query,
    ]
    try:
        completed = subprocess.run(command, check=False, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as exc:
        raise RuntimeError(f"执行 mysql.exe 失败: {exc}") from exc
    if completed.returncode != 0:
        stderr = completed.stderr.strip() or completed.stdout.strip()
        raise RuntimeError(f"数据库查询失败，exit={completed.returncode}: {stderr}")
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    if not lines:
        return []
    headers = lines[0].split("\t")
    rows: list[dict[str, str]] = []
    for line in lines[1:]:
        values = line.split("\t")
        values.extend([""] * (len(headers) - len(values)))
        rows.append(dict(zip(headers, values, strict=False)))
    return rows


def normalize_row(row: dict[str, str]) -> dict[str, Any]:
    normalized: dict[str, Any] = {
        "province": row.get("province", ""),
        "city": row.get("city", ""),
        "total": int(row.get("total") or 0),
    }
    for key in KEYWORD_MAP:
        normalized[key] = int(row.get(key) or 0)
    return normalized


def group_payload(rows: list[dict[str, Any]], province: str | None, active_only: bool, generated_at: str) -> dict[str, Any]:
    provinces: list[dict[str, Any]] = []
    for province_name in sorted({row["province"] for row in rows}):
        city_rows = [row for row in rows if row["province"] == province_name]
        province_totals = {key: sum(city[key] for city in city_rows) for key in ["total", *KEYWORD_MAP.keys()]}
        provinces.append(
            {
                "province": province_name,
                "city_count": len(city_rows),
                "totals": province_totals,
                "cities": city_rows,
            }
        )
    if province:
        cities = provinces[0]["cities"] if provinces else []
        totals = provinces[0]["totals"] if provinces else {key: 0 for key in ["total", *KEYWORD_MAP.keys()]}
        return {
            "province": province,
            "generated_at": generated_at,
            "active_only": active_only,
            "category_labels": {key: config["label"] for key, config in KEYWORD_MAP.items()},
            "totals": totals,
            "cities": cities,
        }
    return {
        "province": None,
        "generated_at": generated_at,
        "active_only": active_only,
        "category_labels": {key: config["label"] for key, config in KEYWORD_MAP.items()},
        "province_count": len(provinces),
        "city_count": len(rows),
        "provinces": provinces,
    }


def flatten_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    if payload.get("province"):
        return list(payload.get("cities", []))
    rows: list[dict[str, Any]] = []
    for province in payload.get("provinces", []):
        rows.extend(province.get("cities", []))
    return rows


def write_outputs(payload: dict[str, Any], output_dir: Path, out: str | None, generated_at: str) -> tuple[Path, Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.fromisoformat(generated_at).strftime("%Y%m%d_%H%M%S")
    json_path = Path(out) if out else output_dir / f"industry_chain_{timestamp}.json"
    if json_path.suffix.lower() != ".json":
        json_path = json_path.with_suffix(".json")
    csv_path = json_path.with_suffix(".csv")
    latest_path = output_dir / "latest.json"

    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_text = json.dumps(payload, ensure_ascii=False, indent=2)
    json_path.write_text(json_text, encoding="utf-8")
    latest_path.write_text(json_text, encoding="utf-8")

    rows = flatten_rows(payload)
    fieldnames = ["province", "city", "total", *KEYWORD_MAP.keys()]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows({field: row.get(field, "") for field in fieldnames} for row in rows)
    return json_path, csv_path, latest_path


def shenzhen_reference_summary(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    shenzhen = next((row for row in rows if row.get("province") == "广东省" and row.get("city") == "深圳市"), None)
    if not shenzhen:
        return None
    metrics = {}
    for key, reference in REFERENCE_SHENZHEN.items():
        value = int(shenzhen.get(key) or 0)
        metrics[key] = {
            "value": value,
            "reference": reference,
            "deviation_pct": round(abs(value - reference) / reference * 100, 2) if reference else None,
        }
    return metrics


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Query city-level UAV industry-chain counts from local lengjing database.")
    parser.add_argument("--prov", help="省份名称，如 广东省；不填则查询全国。")
    parser.add_argument("--out", help="JSON 输出文件；未指定则写入 source/generated/industry_chain/<timestamp>.json。")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="默认输出目录。")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3307)
    parser.add_argument("--user", default="root")
    parser.add_argument("--password", default="root")
    parser.add_argument("--database", default="lengjing")
    parser.add_argument("--mysql", help="mysql.exe 路径；默认自动查找本项目本机客户端。")
    parser.add_argument("--active-only", action="store_true", help="仅统计存续/在业/开业/正常及 NULL 状态企业；默认全量以贴近参考图口径。")
    parser.add_argument("--stdout", action="store_true", help="同时将 JSON 输出到 stdout。")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    project_root = Path(__file__).resolve().parents[2]
    mysql_path = resolve_mysql(project_root, args.mysql)
    db = DbConfig(args.host, args.port, args.user, args.password, args.database, mysql_path)
    generated_at = datetime.now().isoformat(timespec="seconds")
    query = build_query(args.prov, args.active_only)
    try:
        raw_rows = run_mysql_query(db, query)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    rows = [normalize_row(row) for row in raw_rows]
    payload = group_payload(rows, args.prov, args.active_only, generated_at)
    json_path, csv_path, latest_path = write_outputs(payload, project_root / args.output_dir, args.out, generated_at)
    if args.stdout:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    flat_rows = flatten_rows(payload)
    print(f"Rows: {len(flat_rows)}")
    print(f"JSON: {json_path}")
    print(f"CSV: {csv_path}")
    print(f"Latest: {latest_path}")
    summary = shenzhen_reference_summary(flat_rows)
    if summary:
        print("Shenzhen reference check:")
        for key, item in summary.items():
            print(f"  {key}: {item['value']} (ref {item['reference']}, deviation {item['deviation_pct']}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


