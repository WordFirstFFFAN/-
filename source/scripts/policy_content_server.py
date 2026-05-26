#!/usr/bin/env python3
"""Compatibility wrapper for the live policy content service.

The previous source file was damaged by an encoding write, but the last
working bytecode is still available in ``__pycache__``.  This wrapper loads
that bytecode and patches only the salary APIs so they can accept a province
filter from the report page.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

SCRIPT_DIR = Path(__file__).resolve().parent
LEGACY_PYC = SCRIPT_DIR / "__pycache__" / "policy_content_server_legacy.cpython-312.pyc"
if not LEGACY_PYC.exists():
    LEGACY_PYC = SCRIPT_DIR / "__pycache__" / "policy_content_server.cpython-312.pyc"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

_spec = importlib.util.spec_from_file_location("_policy_content_server_legacy", LEGACY_PYC)
if _spec is None or _spec.loader is None:
    raise RuntimeError(f"Cannot load legacy policy content server from {LEGACY_PYC}")

_legacy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_legacy)

# Re-export legacy symbols for scripts/tests that import this module directly.
for _name, _value in vars(_legacy).items():
    if _name.startswith("__") and _name not in {"__doc__", "__all__"}:
        continue
    globals()[_name] = _value


def talent_demand_province_where_clause(province: str) -> str:
    if not province:
        return ""
    province_aliases = {province}
    province_aliases.update(alias for alias, full in PROVINCE_SHORT_TO_FULL.items() if full == province)
    city_aliases = {city for city, full in CITY_TO_PROVINCE.items() if full == province}
    province_literals = ", ".join(mysql_string_literal(alias) for alias in sorted(province_aliases))
    clauses = [f"COALESCE(NULLIF(TRIM(province), ''), '') IN ({province_literals})"]
    if city_aliases:
        city_literals = ", ".join(mysql_string_literal(alias) for alias in sorted(city_aliases))
        clauses.append(f"COALESCE(NULLIF(TRIM(city), ''), '') IN ({city_literals})")
    return " AND (" + " OR ".join(clauses) + ")"


def _resolve_salary_province(raw_province: str | None) -> str:
    province, _city = resolve_talent_demand_query_scope(raw_province or "", "")
    if (raw_province or "").strip() and not province:
        raise ValueError("invalid province")
    return province


def _patched_get_salary_distribution(
    self: Any,
    raw_title: str | None = None,
    raw_province: str | None = None,
) -> dict[str, Any]:
    title = (raw_title or "").strip()
    province = _resolve_salary_province(raw_province)
    province_filter = talent_demand_province_where_clause(province)
    unknown_title = TALENT_DEMAND_UNKNOWN_TITLE

    title_options_rows = self.run_lengjing_query(
        f"""
        SELECT COALESCE(NULLIF(TRIM(title), ''), {mysql_string_literal(unknown_title)}) AS title,
               COUNT(*) AS count
        FROM lengjing.ylt_claw_jobs
        WHERE status = 1 AND delete_time = 0{province_filter}
        GROUP BY title
        ORDER BY count DESC, title ASC
        LIMIT 20;
        """
    )
    title_options = [
        {"title": row.get("title", "") or unknown_title, "count": int(row.get("count", "0") or 0)}
        for row in title_options_rows
    ]

    match_mode = "all"
    where_clause = (
        "status = 1 AND delete_time = 0 "
        "AND salary_min_yuan IS NOT NULL AND salary_min_yuan > 0"
        f"{province_filter}"
    )
    if title:
        exact_literal = mysql_string_literal(title)
        exact_total_rows = self.run_lengjing_query(
            f"""
            SELECT COUNT(*) AS total
            FROM lengjing.ylt_claw_jobs
            WHERE status = 1 AND delete_time = 0{province_filter}
              AND TRIM(title) = {exact_literal};
            """
        )
        exact_total = int(exact_total_rows[0].get("total", "0") or 0) if exact_total_rows else 0
        if exact_total > 0:
            where_clause += f" AND TRIM(title) = {exact_literal}"
            match_mode = "exact"
        else:
            like_literal = mysql_string_literal(f"%{title}%")
            where_clause += f" AND title LIKE {like_literal}"
            match_mode = "fuzzy"

    rows = self.run_lengjing_query(
        f"""
        SELECT
          CASE
            WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 2000 THEN '2k以下'
            WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 4000 THEN '2-4k'
            WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 6000 THEN '4-6k'
            WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 8000 THEN '6-8k'
            WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 10000 THEN '8-10k'
            WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 15000 THEN '10-15k'
            WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 20000 THEN '15-20k'
            ELSE '20k以上'
          END AS band,
          COUNT(*) AS count
        FROM lengjing.ylt_claw_jobs
        WHERE {where_clause}
        GROUP BY band;
        """
    )
    counts = {level: 0 for level in SALARY_DISTRIBUTION_LEVELS}
    total = 0
    for row in rows:
        count = int(row.get("count", "0") or 0)
        band = (row.get("band", "") or "").strip()
        if band in counts:
            counts[band] += count
        total += count

    distribution = [
        {
            "level": level,
            "count": counts[level],
            "percent": round(counts[level] * 100 / total, 2) if total else 0,
        }
        for level in SALARY_DISTRIBUTION_LEVELS
    ]

    return {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scope": {"title": title or None, "province": province or None, "matchMode": match_mode},
        "total": total,
        "distribution": distribution,
        "titleOptions": title_options,
    }


def _patched_get_salary_tier(self: Any, raw_province: str | None = None) -> dict[str, Any]:
    province = _resolve_salary_province(raw_province)
    province_filter = talent_demand_province_where_clause(province)
    unknown_title = TALENT_DEMAND_UNKNOWN_TITLE
    title_rows = self.run_lengjing_query(
        f"""
        SELECT COALESCE(NULLIF(TRIM(title), ''), {mysql_string_literal(unknown_title)}) AS title,
               COUNT(*) AS count
        FROM lengjing.ylt_claw_jobs
        WHERE status = 1 AND delete_time = 0{province_filter}
        GROUP BY title
        ORDER BY count DESC, title ASC
        LIMIT 20;
        """
    )
    title_options = [
        {"title": row.get("title", "") or unknown_title, "count": int(row.get("count", "0") or 0)}
        for row in title_rows
    ]

    def tier_of(exp: str) -> str:
        exp = (exp or "").strip()
        if not exp or "不限" in exp or "应届" in exp or "在校" in exp or "无经验" in exp:
            return "entry"
        if "5-10" in exp or "10年" in exp or "10年以上" in exp:
            return "senior"
        if "3-5" in exp:
            return "mid"
        return "entry"

    def fmt_wan(low: float, high: float) -> str:
        if low <= 0 and high <= 0:
            return "数据空白"
        lo = low * 12 / 10000.0
        hi = high * 12 / 10000.0
        return f"{lo:.0f}-{hi:.0f}万"

    def range_p15_p85(values: list[float]) -> tuple[float, float]:
        if not values:
            return (0.0, 0.0)
        ordered = sorted(values)
        n = len(ordered)
        lo_idx = max(0, int(n * 0.15))
        hi_idx = min(n - 1, int(n * 0.85))
        return (ordered[lo_idx], ordered[hi_idx])

    rows = []
    for opt in title_options:
        title = opt["title"]
        literal = mysql_string_literal(title)
        sal_rows = self.run_lengjing_query(
            f"""
            SELECT experience,
                   (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 AS avg_sal
            FROM lengjing.ylt_claw_jobs
            WHERE status = 1 AND delete_time = 0{province_filter}
              AND TRIM(title) = {literal}
              AND salary_min_yuan IS NOT NULL AND salary_min_yuan > 0;
            """
        )
        buckets: dict[str, list[float]] = {"entry": [], "mid": [], "senior": []}
        for r in sal_rows:
            try:
                sal = float(r.get("avg_sal", 0) or 0)
            except (TypeError, ValueError):
                sal = 0.0
            if sal > 0:
                buckets[tier_of(r.get("experience", ""))].append(sal)

        entry_lo, entry_hi = range_p15_p85(buckets["entry"])
        mid_lo, mid_hi = range_p15_p85(buckets["mid"])
        senior_lo, senior_hi = range_p15_p85(buckets["senior"])
        growth = "3-5" if buckets["senior"] else ("4-6" if buckets["mid"] else "3-5")
        rows.append({
            "title": title,
            "count": opt["count"],
            "entrySalary": fmt_wan(entry_lo, entry_hi),
            "midSalary": fmt_wan(mid_lo, mid_hi) if buckets["mid"] else "数据空白",
            "seniorSalary": fmt_wan(senior_lo, senior_hi) if buckets["senior"] else "数据空白",
            "growthYears": growth,
        })

    return {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scope": {"province": province or None},
        "rows": rows,
        "titleOptions": title_options,
    }


PolicyContentState.get_salary_distribution = _patched_get_salary_distribution
PolicyContentState.get_salary_tier = _patched_get_salary_tier

_legacy.PolicyContentState.get_salary_distribution = _patched_get_salary_distribution
_legacy.PolicyContentState.get_salary_tier = _patched_get_salary_tier

_legacy_make_handler = _legacy.make_handler


def make_handler(state: Any):
    BaseHandler = _legacy_make_handler(state)

    class Handler(BaseHandler):
        def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            if parsed.path == "/api/salary-distribution":
                title = query.get("title", [""])[0].strip()
                province = query.get("province", [""])[0].strip()
                try:
                    payload = state.get_salary_distribution(title, province)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - keep page fallback behavior.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/salary-tier":
                province = query.get("province", [""])[0].strip()
                try:
                    payload = state.get_salary_tier(province)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - keep page fallback behavior.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            super().do_GET()

    return Handler


_legacy.make_handler = make_handler


def main() -> int:
    return _legacy.main()


if __name__ == "__main__":
    raise SystemExit(main())
