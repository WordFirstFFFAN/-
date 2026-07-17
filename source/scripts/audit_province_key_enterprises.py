#!/usr/bin/env python
"""Audit fixed province key-enterprise rows in lengjing.ylt_province_key_enterprises."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pymysql


OUTPUT_PATH = Path("generated/province_key_enterprises_audit.json")
EXPECTED_PER_PROVINCE = 20


def connect() -> pymysql.connections.Connection:
    password = os.getenv("LENGJING_DB_PASSWORD", "")
    if not password:
        raise RuntimeError("缺少 LENGJING_DB_PASSWORD 环境变量，无法连接数据库。")
    return pymysql.connect(
        host=os.getenv("LENGJING_DB_HOST", "117.33.247.196"),
        port=int(os.getenv("LENGJING_DB_PORT", "1036")),
        user=os.getenv("LENGJING_DB_USER", "lengjing"),
        password=password,
        database=os.getenv("LENGJING_DB_NAME", "lengjing"),
        charset="utf8mb4",
        connect_timeout=15,
        read_timeout=60,
        cursorclass=pymysql.cursors.DictCursor,
    )


def main() -> int:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    province,
                    COUNT(*) AS active_count,
                    MIN(rank_no) AS min_rank,
                    MAX(rank_no) AS max_rank,
                    GROUP_CONCAT(company_name ORDER BY rank_no SEPARATOR '、') AS companies
                FROM ylt_province_key_enterprises
                WHERE is_active = 1
                GROUP BY province
                ORDER BY CONVERT(province USING gbk)
                """
            )
            province_rows = cur.fetchall()

            cur.execute(
                """
                SELECT province, rank_no, COUNT(*) AS duplicate_count
                FROM ylt_province_key_enterprises
                WHERE is_active = 1
                GROUP BY province, rank_no
                HAVING COUNT(*) > 1
                ORDER BY CONVERT(province USING gbk), rank_no
                """
            )
            duplicate_rank_rows = cur.fetchall()

            cur.execute(
                """
                SELECT COUNT(DISTINCT province) AS province_count, COUNT(*) AS active_total
                FROM ylt_province_key_enterprises
                WHERE is_active = 1
                """
            )
            summary = cur.fetchone() or {}

    bad_counts = [
        row for row in province_rows
        if int(row.get("active_count") or 0) != EXPECTED_PER_PROVINCE
        or int(row.get("min_rank") or 0) != 1
        or int(row.get("max_rank") or 0) != EXPECTED_PER_PROVINCE
    ]
    result = {
        "table": "lengjing.ylt_province_key_enterprises",
        "rule": "province + is_active=1; rank_no ASC; fixed 20 rows per province",
        "expectedPerProvince": EXPECTED_PER_PROVINCE,
        "summary": summary,
        "badCounts": bad_counts,
        "duplicateRankRows": duplicate_rank_rows,
        "provinces": province_rows,
        "ok": not bad_counts and not duplicate_rank_rows,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "ok": result["ok"],
        "provinceCount": summary.get("province_count"),
        "activeTotal": summary.get("active_total"),
        "badCountProvinces": len(bad_counts),
        "duplicateRankGroups": len(duplicate_rank_rows),
        "output": str(OUTPUT_PATH),
    }, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
