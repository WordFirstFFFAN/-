#!/usr/bin/env python3
"""Query regional investment projects from local lengjing MySQL.

The script is SELECT-only and shells out to mysql.exe so no Python database
dependency is required.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

TABLE_NAME = "resset_lecoinvfina"
DEFAULT_MYSQL_CANDIDATES = (
    Path(".localdb/mariadb-10.11.16-winx64/bin/mysql.exe"),
    Path(".local-mysql/mysql-8.0.46-winx64/bin/mysql.exe"),
)
DEFAULT_OUTPUT_DIR = Path("source/generated/region_projects")
UNDISCLOSED_KEYWORDS = ("".join(chr(x) for x in [26410, 25259, 38706]), "".join(chr(x) for x in [19981, 35814]), "".join(chr(x) for x in [26410, 30693]), "".join(chr(x) for x in [26242, 26080]), "".join(chr(x) for x in [26080]), "NULL", "null", "None", "-")
CHINA_PROVINCES = (
    "".join(chr(x) for x in [21271, 20140, 24066]),
    "".join(chr(x) for x in [22825, 27941, 24066]),
    "".join(chr(x) for x in [27827, 21271, 30465]),
    "".join(chr(x) for x in [23665, 35199, 30465]),
    "".join(chr(x) for x in [20869, 33945, 21476, 33258, 27835, 21306]),
    "".join(chr(x) for x in [36797, 23425, 30465]),
    "".join(chr(x) for x in [21513, 26519, 30465]),
    "".join(chr(x) for x in [40657, 40857, 27743, 30465]),
    "".join(chr(x) for x in [19978, 28023, 24066]),
    "".join(chr(x) for x in [27743, 33487, 30465]),
    "".join(chr(x) for x in [27993, 27743, 30465]),
    "".join(chr(x) for x in [23433, 24509, 30465]),
    "".join(chr(x) for x in [31119, 24314, 30465]),
    "".join(chr(x) for x in [27743, 35199, 30465]),
    "".join(chr(x) for x in [23665, 19996, 30465]),
    "".join(chr(x) for x in [27827, 21335, 30465]),
    "".join(chr(x) for x in [28246, 21271, 30465]),
    "".join(chr(x) for x in [28246, 21335, 30465]),
    "".join(chr(x) for x in [24191, 19996, 30465]),
    "".join(chr(x) for x in [24191, 35199, 22766, 26063, 33258, 27835, 21306]),
    "".join(chr(x) for x in [28023, 21335, 30465]),
    "".join(chr(x) for x in [37325, 24198, 24066]),
    "".join(chr(x) for x in [22235, 24029, 30465]),
    "".join(chr(x) for x in [36149, 24030, 30465]),
    "".join(chr(x) for x in [20113, 21335, 30465]),
    "".join(chr(x) for x in [35199, 34255, 33258, 27835, 21306]),
    "".join(chr(x) for x in [38485, 35199, 30465]),
    "".join(chr(x) for x in [29976, 32899, 30465]),
    "".join(chr(x) for x in [38738, 28023, 30465]),
    "".join(chr(x) for x in [23425, 22799, 22238, 26063, 33258, 27835, 21306]),
    "".join(chr(x) for x in [26032, 30086, 32500, 21566, 23572, 33258, 27835, 21306]),
)
DIRECT_ADMIN_MUNICIPALITIES = (
    "".join(chr(x) for x in [21271, 20140, 24066]),
    "".join(chr(x) for x in [22825, 27941, 24066]),
    "".join(chr(x) for x in [19978, 28023, 24066]),
    "".join(chr(x) for x in [37325, 24198, 24066]),
)
UAV_BUSINESS_REGEXP = "".join(chr(x) for x in [26080, 20154, 26426, 124, 85, 65, 86, 124, 26080, 20154, 39550, 39542, 33322, 31354, 22120, 124, 39134, 25511, 124, 20302, 31354, 124, 36890, 29992, 33322, 31354, 124, 26893, 20445])

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


@dataclass(frozen=True)
class DbConfig:
    host: str
    port: int
    user: str
    password: str
    database: str
    mysql: Path


def sql_literal(value: str) -> str:
    return "_utf8mb4 0x" + value.encode("utf-8").hex().upper()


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


def run_mysql_query(db: DbConfig, query: str) -> list[dict[str, str]]:
    if re.search(r"\b(UPDATE|DELETE|DROP|INSERT|ALTER|CREATE|REPLACE|TRUNCATE)\b", query, re.I):
        raise ValueError("Only SELECT queries are allowed")
    command = build_mysql_command(db)
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".sql", delete=False) as handle:
            handle.write(query)
            handle.write("\n")
            sql_path = Path(handle.name)
        with sql_path.open("rb") as stdin:
            completed = subprocess.run(command, check=False, stdin=stdin, capture_output=True)
    except OSError as exc:
        raise RuntimeError(f"执行 mysql.exe 失败: {exc}") from exc
    finally:
        if "sql_path" in locals():
            sql_path.unlink(missing_ok=True)
    stdout = decode_mysql_output(completed.stdout)
    stderr = decode_mysql_output(completed.stderr)
    if completed.returncode != 0:
        detail = stderr.strip() or stdout.strip()
        raise RuntimeError(f"数据库查询失败，exit={completed.returncode}: {detail}")
    lines = [line for line in stdout.splitlines() if line.strip()]
    if not lines:
        return []
    headers = lines[0].split("\t")
    rows: list[dict[str, str]] = []
    for line in lines[1:]:
        values = line.split("\t")
        values.extend([""] * (len(headers) - len(values)))
        rows.append(dict(zip(headers, values, strict=False)))
    return rows


def build_mysql_command(db: DbConfig) -> list[str]:
    return [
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
    ]


def decode_mysql_output(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def split_location(location: str | None) -> tuple[str, str, str]:
    parts = [part.strip() for part in (location or "").split("-")]
    parts = [part for part in parts if part]
    province = parts[0] if len(parts) >= 1 else ""
    city = parts[1] if len(parts) >= 2 else ""
    district = parts[2] if len(parts) >= 3 else ""
    return province, city, district


def is_direct_admin_municipality(province: str | None) -> bool:
    return (province or "").strip() in DIRECT_ADMIN_MUNICIPALITIES


def same_direct_admin_city(province: str | None, city: str | None) -> bool:
    province_text = (province or "").strip()
    city_text = (city or "").strip()
    return is_direct_admin_municipality(province_text) and city_text in {province_text, province_text.removesuffix("市")}


def valid_region_option(value: str | None) -> bool:
    text = (value or "").strip()
    return bool(text) and text not in UNDISCLOSED_KEYWORDS



def is_china_location(location: str | None) -> bool:
    province, _, _ = split_location(location)
    return province in CHINA_PROVINCES


def valid_location(location: str | None, exclude_overseas: bool = True) -> bool:
    province, _, _ = split_location(location)
    if not province or province in {"???", "??", "??"}:
        return False
    return not exclude_overseas or province in CHINA_PROVINCES



def china_location_condition() -> str:
    literals = ", ".join(sql_literal(province) for province in CHINA_PROVINCES)
    first_part = "SUBSTRING_INDEX(Location, '-', 1)"
    return f"{first_part} IN ({literals})"


def build_location_where(
    province: str | None = None,
    city: str | None = None,
    district: str | None = None,
    *,
    exclude_overseas: bool = True,
) -> str:
    parts = ["Location IS NOT NULL", "Location <> ''", f"Location <> {sql_literal('???')}"]
    if exclude_overseas:
        parts.append(china_location_condition())
    if province:
        if city:
            if same_direct_admin_city(province, city):
                if district:
                    parts.append(
                        "("
                        f"Location = {sql_literal(f'{province}-{district}')} "
                        f"OR Location = {sql_literal(f'{province}-{city}-{district}')}"
                        ")"
                    )
                else:
                    parts.append(f"(Location = {sql_literal(province)} OR Location LIKE {sql_literal(province + '-%')})")
            elif district:
                parts.append(f"Location = {sql_literal(f'{province}-{city}-{district}')}")
            else:
                city_prefix = f"{province}-{city}"
                parts.append(f"(Location = {sql_literal(city_prefix)} OR Location LIKE {sql_literal(city_prefix + '-%')})")
        else:
            parts.append(f"(Location = {sql_literal(province)} OR Location LIKE {sql_literal(province + '-%')})")
    return " AND ".join(f"({part})" for part in parts)


def first_text(*values: str | None) -> str:
    for value in values:
        text = (value or "").strip()
        if text:
            return text
    return ""


def decimal_from_match(match_text: str) -> Decimal | None:
    try:
        return Decimal(match_text.replace(",", ""))
    except InvalidOperation:
        return None


def unit_multiplier(unit: str, amount_text: str) -> Decimal:
    combined = f"{amount_text}{unit}"
    multiplier = Decimal("1")
    if "亿" in combined:
        multiplier = Decimal("100000000")
    elif "万" in combined:
        multiplier = Decimal("10000")
    if "美元" in combined or "美金" in combined or "USD" in combined.upper():
        multiplier *= Decimal("7")
    return multiplier



def normalize_amount(amount: str | None, unit: str | None = None) -> tuple[int | None, str]:
    raw_amount = (amount or "").strip()
    raw_unit = (unit or "").strip()
    compact = re.sub(r"\s+", "", raw_amount)
    undisclosed = "\u672a\u62ab\u9732"
    precise = "\u7cbe\u786e"
    fuzzy = "\u6a21\u7cca"
    if not compact or compact in UNDISCLOSED_KEYWORDS:
        return None, undisclosed
    if undisclosed in compact and not re.search(r"\d", compact):
        return None, undisclosed

    fuzzy_rules: list[tuple[tuple[str, ...], int]] = [
        (("\u4e0a\u4ebf", "\u8fd1\u4ebf", "\u6570\u4ebf", "\u4ebf\u7ea7", "\u4ebf(\u7ea7)", "\u4ebf\u5143\u7ea7"), 500_000_000),
        (("\u6570\u5343\u4e07", "\u5343\u4e07\u7ea7", "\u5343\u4e07(\u7ea7)", "\u5343\u4e07\u5143\u7ea7"), 50_000_000),
        (("\u6570\u767e\u4e07", "\u767e\u4e07\u7ea7", "\u767e\u4e07(\u7ea7)", "\u767e\u4e07\u5143\u7ea7"), 5_000_000),
    ]
    for keywords, value in fuzzy_rules:
        if any(keyword in compact for keyword in keywords):
            multiplier = 7 if any(token in f"{compact}{raw_unit}" for token in ("\u7f8e\u5143", "\u7f8e\u91d1")) else 1
            return value * multiplier, fuzzy

    numbers = [decimal_from_match(match.group(0)) for match in re.finditer(r"\d+(?:\.\d+)?", raw_amount.replace(",", ""))]
    valid_numbers = [number for number in numbers if number is not None]
    if not valid_numbers:
        return None, undisclosed
    value = sum(valid_numbers, Decimal("0")) * unit_multiplier(raw_unit, compact)
    return int(value), precise


def row_amount(row: dict[str, str]) -> tuple[int | None, str, str]:
    inv_amount = (row.get("InvAmount") or "").strip()
    inv_unit = (row.get("Unit3") or "").strip()
    trans_amount = (row.get("TransAmount") or "").strip()
    trans_unit = (row.get("Unit") or "").strip()
    amount, tier = normalize_amount(inv_amount, inv_unit)
    if amount is not None or inv_amount:
        return amount, tier, inv_amount
    amount, tier = normalize_amount(trans_amount, trans_unit)
    return amount, tier, trans_amount


def truncate_text(value: str | None, limit: int) -> str:
    text = re.sub(r"\s+", " ", value or "").strip()
    return text[:limit]





def format_amount_number(value: float) -> str:
    if value.is_integer():
        return f"{value:.0f}"
    return f"{value:.2f}".rstrip("0").rstrip(".")


def build_amount_display(inv_amount: str | None, unit3: str | None) -> str:
    undisclosed = "\u672a\u62ab\u9732"
    amount = (inv_amount or "").strip()
    unit = (unit3 or "").strip()
    if not amount or amount in (undisclosed, "NULL", "null"):
        return undisclosed
    parts = amount.split()
    if parts and len(set(parts)) == 1 and parts[0] == undisclosed:
        return undisclosed
    if unit and unit not in ("NULL", "null"):
        unit_parts = unit.split()
        if unit_parts and len(set(unit_parts)) == 1:
            unit = unit_parts[0]
        numeric_parts: list[float] = []
        for part in parts:
            try:
                numeric_parts.append(float(part))
            except ValueError:
                numeric_parts = []
                break
        if len(numeric_parts) >= 2:
            return f"\u7d2f\u8ba1 {format_amount_number(sum(numeric_parts))} {unit} ({len(numeric_parts)} \u7b14)"
        return f"{amount} {unit}"
    return amount


_UAV_BUSINESS_PATTERN = re.compile(UAV_BUSINESS_REGEXP)


def is_uav_business(row: dict[str, str]) -> bool:
    haystack = f"{row.get('BusScop') or ''} {row.get('CompProf') or ''}"
    return bool(_UAV_BUSINESS_PATTERN.search(haystack))


def normalize_project_row(row: dict[str, str]) -> dict[str, Any]:
    amount, tier, raw_amount = row_amount(row)
    year_val = int(row.get("Yr") or 0) if str(row.get("Yr") or "").isdigit() else None
    return {
        "enterName": first_text(row.get("FullNmEnter"), row.get("EnterAbb")),
        "location": row.get("Location") or "",
        "detAddr": row.get("DetAdd") or "",
        "invAmount_raw": raw_amount,
        "invAmountDisplay": build_amount_display(row.get("InvAmount"), row.get("Unit3")),
        "invAmount_normalized_yuan": amount,
        "invAmountTier": tier,
        "is_overseas": not is_china_location(row.get("Location")),
        "is_uav_related": is_uav_business(row),
        "is_recent": (year_val or 0) >= 2020,
        "investors": row.get("InvNm") or "",
        "year": year_val,
        "tradeDate": row.get("TrdHour") or "",
        "busScope": truncate_text(row.get("BusScop"), 100),
        "compProf": truncate_text(row.get("CompProf"), 200),
    }



def build_options_query(level: str, province: str | None = None, city: str | None = None, *, exclude_overseas: bool = True) -> str:
    where = build_location_where(province=province, city=city, exclude_overseas=exclude_overseas)
    return f"""
SELECT DISTINCT Location
FROM {TABLE_NAME}
WHERE {where}
ORDER BY Location;
""".strip()



def province_options(db: DbConfig, exclude_overseas: bool = True) -> list[str]:
    if exclude_overseas:
        return sorted(CHINA_PROVINCES)
    rows = run_mysql_query(db, build_options_query("province", exclude_overseas=exclude_overseas))
    return sorted({split_location(row.get("Location"))[0] for row in rows if valid_location(row.get("Location"), exclude_overseas=exclude_overseas)})


def city_options(db: DbConfig, province: str, exclude_overseas: bool = True) -> list[str]:
    if is_direct_admin_municipality(province):
        return [province]
    rows = run_mysql_query(db, build_options_query("city", province=province, exclude_overseas=exclude_overseas))
    return sorted({split_location(row.get("Location"))[1] for row in rows if split_location(row.get("Location"))[0] == province and valid_region_option(split_location(row.get("Location"))[1])})


def district_options(db: DbConfig, province: str, city: str, exclude_overseas: bool = True) -> list[str]:
    rows = run_mysql_query(db, build_options_query("district", province=province, city=city, exclude_overseas=exclude_overseas))
    if same_direct_admin_city(province, city):
        return sorted({split_location(row.get("Location"))[1] for row in rows if split_location(row.get("Location"))[0] == province and valid_region_option(split_location(row.get("Location"))[1])})
    return sorted({split_location(row.get("Location"))[2] for row in rows if split_location(row.get("Location"))[:2] == (province, city) and valid_region_option(split_location(row.get("Location"))[2])})



def build_projects_query(
    province: str | None = None,
    city: str | None = None,
    district: str | None = None,
    *,
    uav_only: bool = True,
    min_year: int | None = 2020,
    exclude_overseas: bool = True,
) -> str:
    where_parts = [build_location_where(province=province, city=city, district=district, exclude_overseas=exclude_overseas)]
    if uav_only:
        where_parts.append(f"BusScop REGEXP {sql_literal(UAV_BUSINESS_REGEXP)}")
    if min_year is not None:
        where_parts.append(f"Yr >= {int(min_year)}")
    where = " AND ".join(f"({part})" for part in where_parts if part)
    return f"""
SELECT
  FullNmEnter,
  EnterAbb,
  Location,
  DetAdd,
  InvAmount,
  Unit3,
  TransAmount,
  Unit,
  PostVal,
  Unit1,
  InvNm,
  BusScop,
  CompProf,
  TrdHour,
  Yr
FROM {TABLE_NAME}
WHERE {where};
""".strip()


def sort_projects(projects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    precise = "\u7cbe\u786e"
    fuzzy = "\u6a21\u7cca"

    def sort_key(project: dict[str, Any]) -> tuple[int, int, int, int]:
        tier = project.get("invAmountTier")
        is_uav = bool(project.get("is_uav_related"))
        is_recent = bool(project.get("is_recent"))
        amount = project.get("invAmount_normalized_yuan") or 0
        is_high_quality = (
            tier == precise
            and is_uav
            and is_recent
            and isinstance(project.get("invAmount_normalized_yuan"), int)
        )
        quality_rank = 0 if is_high_quality else 1
        if tier == precise and isinstance(project.get("invAmount_normalized_yuan"), int):
            tier_rank, amount_neg = 0, -amount
        elif tier == fuzzy:
            tier_rank, amount_neg = 1, -amount
        else:
            tier_rank, amount_neg = 2, 0
        year_neg = -(project.get("year") or 0)
        return (quality_rank, tier_rank, amount_neg, year_neg)

    return sorted(projects, key=sort_key)



def projects(
    db: DbConfig,
    province: str | None = None,
    city: str | None = None,
    district: str | None = None,
    *,
    uav_only: bool = False,
    min_year: int | None = None,
    exclude_overseas: bool = True,
    limit: int = 20,
) -> list[dict[str, Any]]:
    rows = run_mysql_query(
        db,
        build_projects_query(
            province=province,
            city=city,
            district=district,
            uav_only=uav_only,
            min_year=min_year,
            exclude_overseas=exclude_overseas,
        ),
    )
    normalized = [normalize_project_row(row) for row in rows]
    return sort_projects(normalized)[: max(0, limit)]


def split_investors(value: str | None) -> list[str]:
    text = value or ""
    parts = re.split(r"[;,，；、\s]+", text)
    return [part.strip() for part in parts if part.strip() and part.strip() not in UNDISCLOSED_KEYWORDS]



def region_summary(db: DbConfig, province: str | None = None, *, uav_only: bool = True, min_year: int | None = 2020, exclude_overseas: bool = True) -> dict[str, Any]:
    rows = run_mysql_query(db, build_projects_query(province=province, uav_only=uav_only, min_year=min_year, exclude_overseas=exclude_overseas))
    projects_all = [normalize_project_row(row) for row in rows]
    disclosed = [project for project in projects_all if isinstance(project.get("invAmount_normalized_yuan"), int)]
    investors = {investor for row in rows for investor in split_investors(row.get("InvNm"))}
    city_counts: dict[str, int] = {}
    for row in rows:
        _, city, _ = split_location(row.get("Location"))
        if city:
            city_counts[city] = city_counts.get(city, 0) + 1
    top_cities = [
        {"city": city, "projectCount": count}
        for city, count in sorted(city_counts.items(), key=lambda item: (-item[1], item[0]))[:3]
    ]
    return {
        "province": province or None,
        "projectCount": len(projects_all),
        "disclosedAmountProjectCount": len(disclosed),
        "estimatedTotalInvestmentYuan": sum(int(project["invAmount_normalized_yuan"]) for project in disclosed),
        "investorCount": len(investors),
        "top3Cities": top_cities,
        "filters": {"uav_only": uav_only, "min_year": min_year, "exclude_overseas": exclude_overseas},
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
    }


def build_payload(command: str, data: Any, **meta: Any) -> dict[str, Any]:
    return {"ok": True, "command": command, "data": data, **meta}


def write_json_stdout(payload: Any) -> None:
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


def make_db_config(args: argparse.Namespace) -> DbConfig:
    project_root = Path(__file__).resolve().parents[2]
    return DbConfig(
        host=args.host,
        port=args.port,
        user=args.user,
        password=args.password,
        database=args.database,
        mysql=resolve_mysql(project_root, args.mysql),
    )


def add_db_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3307)
    parser.add_argument("--user", default="root")
    parser.add_argument("--password", default="root")
    parser.add_argument("--database", default="lengjing")
    parser.add_argument("--mysql", help="mysql.exe path")


def add_filter_args(parser: argparse.ArgumentParser, *, include_uav: bool = False, include_year: bool = False) -> None:
    parser.add_argument("--include-overseas", action="store_true", help="Include overseas locations; default returns China mainland provinces only.")
    if include_uav:
        parser.add_argument("--no-uav-only", action="store_true", help="Disable UAV business keyword filter.")
    if include_year:
        parser.add_argument("--min-year", type=int, default=2020, help="Minimum Yr filter; default 2020.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Query regional financing projects from lengjing.resset_lecoinvfina.")
    add_db_args(parser)
    subparsers = parser.add_subparsers(dest="command", required=True)

    provinces_parser = subparsers.add_parser("provinces", help="List province options")
    add_filter_args(provinces_parser)

    cities_parser = subparsers.add_parser("cities", help="List city options")
    cities_parser.add_argument("--province", required=True)
    add_filter_args(cities_parser)

    districts_parser = subparsers.add_parser("districts", help="List district options")
    districts_parser.add_argument("--province", required=True)
    districts_parser.add_argument("--city", required=True)
    add_filter_args(districts_parser)

    projects_parser = subparsers.add_parser("projects", help="List projects")
    projects_parser.add_argument("--province")
    projects_parser.add_argument("--city")
    projects_parser.add_argument("--district")
    projects_parser.add_argument("--limit", type=int, default=20)
    add_filter_args(projects_parser, include_uav=True, include_year=True)

    summary_parser = subparsers.add_parser("region-summary", help="Summarize projects by region")
    summary_parser.add_argument("--province")
    add_filter_args(summary_parser, include_uav=True, include_year=True)

    args = parser.parse_args()
    db = make_db_config(args)
    exclude_overseas = not getattr(args, "include_overseas", False)

    if args.command == "provinces":
        payload = build_payload("provinces", province_options(db, exclude_overseas=exclude_overseas), exclude_overseas=exclude_overseas)
    elif args.command == "cities":
        payload = build_payload("cities", city_options(db, args.province, exclude_overseas=exclude_overseas), province=args.province, exclude_overseas=exclude_overseas)
    elif args.command == "districts":
        payload = build_payload("districts", district_options(db, args.province, args.city, exclude_overseas=exclude_overseas), province=args.province, city=args.city, exclude_overseas=exclude_overseas)
    elif args.command == "projects":
        uav_only = not args.no_uav_only
        payload = build_payload(
            "projects",
            projects(
                db,
                province=args.province,
                city=args.city,
                district=args.district,
                uav_only=uav_only,
                min_year=args.min_year,
                exclude_overseas=exclude_overseas,
                limit=args.limit,
            ),
            province=args.province or None,
            city=args.city or None,
            district=args.district or None,
            limit=args.limit,
            uav_only=uav_only,
            min_year=args.min_year,
            exclude_overseas=exclude_overseas,
        )
    elif args.command == "region-summary":
        uav_only = not args.no_uav_only
        payload = build_payload(
            "region-summary",
            region_summary(db, province=args.province, uav_only=uav_only, min_year=args.min_year, exclude_overseas=exclude_overseas),
            province=args.province or None,
            uav_only=uav_only,
            min_year=args.min_year,
            exclude_overseas=exclude_overseas,
        )
    else:  # pragma: no cover - argparse enforces choices.
        raise SystemExit(f"Unknown command: {args.command}")

    write_json_stdout(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
