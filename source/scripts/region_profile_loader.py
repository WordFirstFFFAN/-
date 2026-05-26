#!/usr/bin/env python3
"""Create and load region profile JSON into local lengjing MySQL."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
CREATE_SQL_PATH = SCRIPT_DIR / "sql" / "create_region_profile_tables.sql"
DEFAULT_MYSQL_CANDIDATES = (
    Path(".localdb/mariadb-10.11.16-winx64/bin/mysql.exe"),
    Path(".local-mysql/mysql-8.0.46-winx64/bin/mysql.exe"),
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def resolve_mysql(explicit: str | None = None) -> Path:
    candidates = [Path(explicit)] if explicit else []
    candidates.extend(PROJECT_ROOT / candidate for candidate in DEFAULT_MYSQL_CANDIDATES)
    for candidate in candidates:
        if candidate and candidate.exists():
            return candidate.resolve()
    raise SystemExit("找不到 mysql.exe；请用 --mysql 指定客户端路径。")


def sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    text = str(value)
    return "_utf8mb4 0x" + text.encode("utf-8").hex().upper()


def json_literal(value: Any) -> str:
    return sql_literal(json.dumps(value if value is not None else [], ensure_ascii=False))


def run_sql(mysql: Path, sql: str, args: argparse.Namespace) -> str:
    command = [
        str(mysql), "--protocol=tcp", f"--host={args.host}", f"--port={args.port}", f"--user={args.user}",
        f"--password={args.password}", "--default-character-set=utf8mb4", "--batch", "--raw", args.database,
    ]
    completed = subprocess.run(command, input=sql.encode("utf-8"), capture_output=True)
    stdout = completed.stdout.decode("utf-8", errors="replace")
    stderr = completed.stderr.decode("utf-8", errors="replace")
    if completed.returncode != 0:
        raise RuntimeError(stderr.strip() or stdout.strip())
    return stdout


def read_json_rows(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, list):
        return [row for row in data if isinstance(row, dict)]
    for key in ("data", "items", "rows"):
        rows = data.get(key) if isinstance(data, dict) else None
        if isinstance(rows, list):
            return [row for row in rows if isinstance(row, dict)]
    raise ValueError(f"Unsupported JSON schema: {path}")


def norm_confidence(value: Any) -> str:
    text = str(value or "medium").strip().lower()
    return text if text in {"high", "medium", "low"} else "medium"


def province_insert_sql(row: dict[str, Any]) -> str:
    values = {
        "province": row.get("province"),
        "province_short": row.get("provinceShort"),
        "economic_tier": row.get("economicTier"),
        "character_tags": row.get("characterTags") or [],
        "pillar_industries": row.get("pillarIndustries") or [],
        "economic_highlights": row.get("economicHighlights"),
        "uav_enablement": row.get("uavEnablement"),
        "uav_focus_scenes": row.get("uavFocusScenes") or [],
        "leading_cities": row.get("leadingCities") or [],
        "top_enterprise_hints": row.get("topEnterpriseHints") or [],
        "policy_context": row.get("policyContext"),
        "sources": row.get("sources") or [],
        "confidence": norm_confidence(row.get("_confidence")),
        "extracted_at": row.get("_extractedAt"),
    }
    return f"""
INSERT INTO region_profile_province
(province, province_short, economic_tier, character_tags, pillar_industries, economic_highlights, uav_enablement, uav_focus_scenes, leading_cities, top_enterprise_hints, policy_context, sources, confidence, extracted_at)
VALUES
({sql_literal(values['province'])}, {sql_literal(values['province_short'])}, {sql_literal(values['economic_tier'])}, {json_literal(values['character_tags'])}, {json_literal(values['pillar_industries'])}, {sql_literal(values['economic_highlights'])}, {sql_literal(values['uav_enablement'])}, {json_literal(values['uav_focus_scenes'])}, {json_literal(values['leading_cities'])}, {json_literal(values['top_enterprise_hints'])}, {sql_literal(values['policy_context'])}, {json_literal(values['sources'])}, {sql_literal(values['confidence'])}, {sql_literal(values['extracted_at'])})
ON DUPLICATE KEY UPDATE
province_short=VALUES(province_short), economic_tier=VALUES(economic_tier), character_tags=VALUES(character_tags), pillar_industries=VALUES(pillar_industries), economic_highlights=VALUES(economic_highlights), uav_enablement=VALUES(uav_enablement), uav_focus_scenes=VALUES(uav_focus_scenes), leading_cities=VALUES(leading_cities), top_enterprise_hints=VALUES(top_enterprise_hints), policy_context=VALUES(policy_context), sources=VALUES(sources), confidence=VALUES(confidence), extracted_at=VALUES(extracted_at);
""".strip()


def city_insert_sql(row: dict[str, Any]) -> str:
    values = {
        "province": row.get("province"),
        "city": row.get("city"),
        "city_type": row.get("cityType"),
        "character_tags": row.get("characterTags") or [],
        "pillar_industries": row.get("pillarIndustries") or [],
        "uav_enablement": row.get("uavEnablement"),
        "uav_focus_scenes": row.get("uavFocusScenes") or [],
        "special_zones": row.get("specialZones") or [],
        "sources": row.get("sources") or [],
        "confidence": norm_confidence(row.get("_confidence")),
        "extracted_at": row.get("_extractedAt"),
    }
    return f"""
INSERT INTO region_profile_city
(province, city, city_type, character_tags, pillar_industries, uav_enablement, uav_focus_scenes, special_zones, sources, confidence, extracted_at)
VALUES
({sql_literal(values['province'])}, {sql_literal(values['city'])}, {sql_literal(values['city_type'])}, {json_literal(values['character_tags'])}, {json_literal(values['pillar_industries'])}, {sql_literal(values['uav_enablement'])}, {json_literal(values['uav_focus_scenes'])}, {json_literal(values['special_zones'])}, {json_literal(values['sources'])}, {sql_literal(values['confidence'])}, {sql_literal(values['extracted_at'])})
ON DUPLICATE KEY UPDATE
city_type=VALUES(city_type), character_tags=VALUES(character_tags), pillar_industries=VALUES(pillar_industries), uav_enablement=VALUES(uav_enablement), uav_focus_scenes=VALUES(uav_focus_scenes), special_zones=VALUES(special_zones), sources=VALUES(sources), confidence=VALUES(confidence), extracted_at=VALUES(extracted_at);
""".strip()


def ensure_tables(mysql: Path, args: argparse.Namespace) -> None:
    run_sql(mysql, CREATE_SQL_PATH.read_text(encoding="utf-8"), args)


def load_rows(mysql: Path, args: argparse.Namespace, json_path: Path, kind: str) -> int:
    rows = read_json_rows(json_path)
    builder = province_insert_sql if kind == "province" else city_insert_sql
    statements = [builder(row) for row in rows]
    run_sql(mysql, "\n".join(statements), args)
    return len(rows)


def stats(mysql: Path, args: argparse.Namespace) -> dict[str, Any]:
    output = run_sql(mysql, "SELECT COUNT(*) AS province_count FROM region_profile_province; SELECT COUNT(*) AS city_count FROM region_profile_city;", args)
    counts: dict[str, int] = {}
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    for index, line in enumerate(lines):
        if line == "province_count" and index + 1 < len(lines):
            counts["province_count"] = int(lines[index + 1])
        if line == "city_count" and index + 1 < len(lines):
            counts["city_count"] = int(lines[index + 1])
    return counts


def add_db_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3307)
    parser.add_argument("--user", default="root")
    parser.add_argument("--password", default="root")
    parser.add_argument("--database", default="lengjing")
    parser.add_argument("--mysql")


def main() -> int:
    parser = argparse.ArgumentParser(description="Load region profile JSON into MySQL.")
    add_db_args(parser)
    sub = parser.add_subparsers(dest="command", required=True)
    load_province = sub.add_parser("load-province")
    load_province.add_argument("--json", required=True)
    load_city = sub.add_parser("load-city")
    load_city.add_argument("--json", required=True)
    sub.add_parser("stats")
    args = parser.parse_args()
    mysql = resolve_mysql(args.mysql)
    ensure_tables(mysql, args)
    if args.command == "load-province":
        count = load_rows(mysql, args, Path(args.json), "province")
        payload = {"ok": True, "loaded": count, "kind": "province", "stats": stats(mysql, args)}
    elif args.command == "load-city":
        count = load_rows(mysql, args, Path(args.json), "city")
        payload = {"ok": True, "loaded": count, "kind": "city", "stats": stats(mysql, args)}
    else:
        payload = {"ok": True, "stats": stats(mysql, args)}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
