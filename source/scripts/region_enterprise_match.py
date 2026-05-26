#!/usr/bin/env python3
"""Match regional UAV-related enterprises from local lengjing tables."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
DEFAULT_OUTPUT = Path("source/generated/region_profile/region_enterprise_match.json")
UAV_KEYWORDS = "无人机|UAV|低空|通用航空|航空器|飞行器|飞控|植保飞防|测绘|无人驾驶航空器"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from region_profile_loader import resolve_mysql, run_sql, sql_literal  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def first_location_part(location: str | None, index: int) -> str:
    parts = [part.strip() for part in (location or "").split("-")]
    return parts[index] if len(parts) > index else ""


def query_industry_rows(mysql: Path, args: argparse.Namespace) -> list[dict[str, str]]:
    sql = f"""
SELECT ProvNm AS province, CityNm AS city, CompNm AS name, COALESCE(NULLIF(TRIM(RegLoca), ''), '') AS location, BusScop AS bus_scope
FROM resset_lecocompinduinfo
WHERE BusScop REGEXP {sql_literal(UAV_KEYWORDS)};
"""
    return parse_table(run_sql(mysql, sql, args))


def query_finance_rows(mysql: Path, args: argparse.Namespace) -> list[dict[str, str]]:
    sql = f"""
SELECT Location, FullNmEnter AS name, InvAmount, Unit3, BusScop AS bus_scope, Yr
FROM resset_lecoinvfina
WHERE BusScop REGEXP {sql_literal(UAV_KEYWORDS)};
"""
    return parse_table(run_sql(mysql, sql, args))


def parse_table(output: str) -> list[dict[str, str]]:
    lines = [line for line in output.splitlines() if line.strip()]
    if not lines:
        return []
    headers = lines[0].split("\t")
    rows = []
    for line in lines[1:]:
        values = line.split("\t")
        values.extend([""] * (len(headers) - len(values)))
        rows.append(dict(zip(headers, values, strict=False)))
    return rows


def amount_display(inv_amount: str | None, unit: str | None) -> str:
    amount = (inv_amount or "").strip()
    unit_text = (unit or "").strip()
    if not amount or amount in {"NULL", "null", "未披露"}:
        return "未披露"
    if unit_text and unit_text not in {"NULL", "null"}:
        return f"{amount} {unit_text}"
    return amount


def build_match(mysql: Path, args: argparse.Namespace) -> dict[str, Any]:
    industry_rows = query_industry_rows(mysql, args)
    finance_rows = query_finance_rows(mysql, args)
    result: dict[str, Any] = {}
    seen_names: dict[str, set[str]] = {}
    city_counts: dict[str, dict[str, int]] = {}
    top_enterprises: dict[str, list[dict[str, Any]]] = {}

    for row in industry_rows:
        province = (row.get("province") or "").strip()
        city = (row.get("city") or "").strip()
        name = (row.get("name") or "").strip()
        if not province or not name:
            continue
        seen_names.setdefault(province, set()).add(name)
        if city:
            bucket = city_counts.setdefault(province, {})
            bucket[city] = bucket.get(city, 0) + 1

    for row in finance_rows:
        location = row.get("Location") or ""
        province = first_location_part(location, 0)
        city = first_location_part(location, 1)
        name = (row.get("name") or "").strip()
        if not province or not name:
            continue
        seen_names.setdefault(province, set()).add(name)
        if city:
            bucket = city_counts.setdefault(province, {})
            bucket[city] = bucket.get(city, 0) + 1
        top_enterprises.setdefault(province, []).append(
            {
                "name": name,
                "location": location,
                "invAmount": amount_display(row.get("InvAmount"), row.get("Unit3")),
                "year": int(row.get("Yr") or 0) if str(row.get("Yr") or "").isdigit() else None,
            }
        )

    provinces = sorted(set(seen_names) | set(city_counts) | set(top_enterprises))
    for province in provinces:
        top_cities = [
            {"city": city, "count": count}
            for city, count in sorted(city_counts.get(province, {}).items(), key=lambda item: (-item[1], item[0]))[:5]
        ]
        enterprises = sorted(
            top_enterprises.get(province, []),
            key=lambda item: (-(item.get("year") or 0), item.get("name") or ""),
        )[:10]
        result[province] = {
            "uavCompanyCount": len(seen_names.get(province, set())),
            "topCities": top_cities,
            "topEnterprises": enterprises,
        }
    return result


def add_db_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3307)
    parser.add_argument("--user", default="root")
    parser.add_argument("--password", default="root")
    parser.add_argument("--database", default="lengjing")
    parser.add_argument("--mysql")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate region enterprise match JSON.")
    add_db_args(parser)
    args = parser.parse_args()
    mysql = resolve_mysql(args.mysql)
    payload = build_match(mysql, args)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "provinceCount": len(payload), "output": str(output), "shaanxi": payload.get("陕西省", {})}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
