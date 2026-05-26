#!/usr/bin/env python3
"""Query region profile tables and generate static JSON."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
DEFAULT_MATCH_PATH = Path("source/generated/region_profile/region_enterprise_match.json")
DEFAULT_OUTPUT_DIR = Path("source/generated/region_profile")

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from region_profile_loader import resolve_mysql, run_sql, sql_literal  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def parse_table(output: str) -> list[dict[str, str]]:
    lines = [line for line in output.splitlines() if line.strip()]
    if not lines:
        return []
    headers = lines[0].split("\t")
    rows: list[dict[str, str]] = []
    for line in lines[1:]:
        values = line.split("\t")
        values.extend([""] * (len(headers) - len(values)))
        rows.append(dict(zip(headers, values, strict=False)))
    return rows


def parse_json_field(value: str | None, fallback: Any = None) -> Any:
    text = (value or "").strip()
    if not text or text == "NULL":
        return [] if fallback is None else fallback
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return [] if fallback is None else fallback


def load_match(path: Path = DEFAULT_MATCH_PATH) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8-sig"))


def normalize_province(row: dict[str, str], *, summary: bool = False) -> dict[str, Any]:
    payload = {
        "province": row.get("province") or "",
        "provinceShort": row.get("province_short") or "",
        "economicTier": row.get("economic_tier") or "",
        "characterTags": parse_json_field(row.get("character_tags")),
        "pillarIndustries": parse_json_field(row.get("pillar_industries")),
        "uavFocusScenes": parse_json_field(row.get("uav_focus_scenes")),
        "leadingCities": parse_json_field(row.get("leading_cities")),
        "topEnterpriseHints": parse_json_field(row.get("top_enterprise_hints")),
        "policyContext": row.get("policy_context") or "",
        "sources": parse_json_field(row.get("sources")),
        "confidence": row.get("confidence") or "medium",
        "extractedAt": row.get("extracted_at") or "",
        "updatedAt": row.get("updated_at") or "",
    }
    if not summary:
        payload["economicHighlights"] = row.get("economic_highlights") or ""
        payload["uavEnablement"] = row.get("uav_enablement") or ""
    return payload


def normalize_city(row: dict[str, str]) -> dict[str, Any]:
    return {
        "province": row.get("province") or "",
        "city": row.get("city") or "",
        "cityType": row.get("city_type") or "",
        "characterTags": parse_json_field(row.get("character_tags")),
        "pillarIndustries": parse_json_field(row.get("pillar_industries")),
        "uavEnablement": row.get("uav_enablement") or "",
        "uavFocusScenes": parse_json_field(row.get("uav_focus_scenes")),
        "specialZones": parse_json_field(row.get("special_zones")),
        "sources": parse_json_field(row.get("sources")),
        "confidence": row.get("confidence") or "medium",
        "extractedAt": row.get("extracted_at") or "",
        "updatedAt": row.get("updated_at") or "",
    }


def province_rows(mysql: Path, args: argparse.Namespace) -> list[dict[str, str]]:
    return parse_table(run_sql(mysql, "SELECT * FROM region_profile_province ORDER BY province;", args))


def city_rows(mysql: Path, args: argparse.Namespace, province: str | None = None) -> list[dict[str, str]]:
    where = f"WHERE province = {sql_literal(province)}" if province else ""
    return parse_table(run_sql(mysql, f"SELECT * FROM region_profile_city {where} ORDER BY province, city;", args))


def province_detail(mysql: Path, args: argparse.Namespace, name: str, match: dict[str, Any] | None = None) -> dict[str, Any] | None:
    rows = parse_table(run_sql(mysql, f"SELECT * FROM region_profile_province WHERE province = {sql_literal(name)};", args))
    if not rows:
        return None
    match_payload = (match if match is not None else load_match()).get(name, {})
    payload = normalize_province(rows[0], summary=False)
    payload["enterpriseMatch"] = match_payload
    payload["topEnterprises"] = match_payload.get("topEnterprises", []) if isinstance(match_payload, dict) else []
    return payload


def city_detail(mysql: Path, args: argparse.Namespace, province: str, city: str, match: dict[str, Any] | None = None) -> dict[str, Any] | None:
    rows = parse_table(run_sql(mysql, f"SELECT * FROM region_profile_city WHERE province = {sql_literal(province)} AND city = {sql_literal(city)};", args))
    if not rows:
        return None
    payload = normalize_city(rows[0])
    province_match = (match if match is not None else load_match()).get(province, {})
    city_enterprises = [item for item in province_match.get("topEnterprises", []) if city in (item.get("location") or "")]
    payload["enterpriseMatch"] = {"topEnterprises": city_enterprises[:10]}
    return payload


def all_provinces_summary(mysql: Path, args: argparse.Namespace, match: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    match_payload = match if match is not None else load_match()
    result = []
    for row in province_rows(mysql, args):
        item = normalize_province(row, summary=True)
        province_match = match_payload.get(item["province"], {})
        if isinstance(province_match, dict):
            item["uavCompanyCount"] = province_match.get("uavCompanyCount", 0)
            item["topCities"] = province_match.get("topCities", [])[:3]
        result.append(item)
    return result


def generate_static(mysql: Path, args: argparse.Namespace, output_dir: Path = DEFAULT_OUTPUT_DIR) -> dict[str, Any]:
    match = load_match(Path(args.match_json))
    output_dir.mkdir(parents=True, exist_ok=True)
    summaries = all_provinces_summary(mysql, args, match=match)
    (output_dir / "all_provinces_summary.json").write_text(json.dumps({"ok": True, "data": summaries}, ensure_ascii=False, indent=2), encoding="utf-8")
    written = []
    for item in summaries:
        province = item["province"]
        detail = province_detail(mysql, args, province, match=match)
        if detail is None:
            continue
        detail["cities"] = [normalize_city(row) for row in city_rows(mysql, args, province=province)]
        path = output_dir / f"{province}.json"
        path.write_text(json.dumps({"ok": True, "data": detail}, ensure_ascii=False, indent=2), encoding="utf-8")
        written.append(str(path))
    return {"summary": str(output_dir / "all_provinces_summary.json"), "provinceFiles": written, "provinceCount": len(written)}


def add_db_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3307)
    parser.add_argument("--user", default="root")
    parser.add_argument("--password", default="root")
    parser.add_argument("--database", default="lengjing")
    parser.add_argument("--mysql")
    parser.add_argument("--match-json", default=str(DEFAULT_MATCH_PATH))


def main() -> int:
    parser = argparse.ArgumentParser(description="Query/generate region profile JSON.")
    add_db_args(parser)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("provinces")
    province_parser = sub.add_parser("province")
    province_parser.add_argument("--name", required=True)
    cities_parser = sub.add_parser("cities")
    cities_parser.add_argument("--province", required=True)
    city_parser = sub.add_parser("city")
    city_parser.add_argument("--province", required=True)
    city_parser.add_argument("--city", required=True)
    gen_parser = sub.add_parser("generate-static")
    gen_parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()
    mysql = resolve_mysql(args.mysql)
    if args.command == "provinces":
        payload = {"ok": True, "data": all_provinces_summary(mysql, args)}
    elif args.command == "province":
        payload = {"ok": True, "data": province_detail(mysql, args, args.name)}
    elif args.command == "cities":
        payload = {"ok": True, "data": [normalize_city(row) for row in city_rows(mysql, args, province=args.province)]}
    elif args.command == "city":
        payload = {"ok": True, "data": city_detail(mysql, args, args.province, args.city)}
    else:
        payload = {"ok": True, "data": generate_static(mysql, args, output_dir=Path(args.output_dir))}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
