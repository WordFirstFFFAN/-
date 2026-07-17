#!/usr/bin/env python3
"""Select 20 web-validated low-altitude key enterprises per province and persist them.

The workflow is intentionally repeatable:
1. read candidates from lengjing.resset_lecocompinduinfo;
2. ask DeepSeek with live web context to choose exactly 20 per province;
3. write a new active batch to ylt_province_key_enterprises, deactivating prior
   active rows for the same province only when --write-db is used.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from subprocess import TimeoutExpired
from typing import Any
from urllib.parse import urlparse

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
CREATE_TABLE_SQL = SCRIPT_DIR / "sql" / "create_ylt_province_key_enterprises.sql"
OUTPUT_DIR = SCRIPT_DIR / "generated"
SOURCE_TABLE = "lengjing.resset_lecocompinduinfo"
BLOCKED_SOURCE_HOST_PARTS = (
    "trackingmore.com",
    "theupsstore.com",
    "ups.com",
)

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from deepseek_web_chat import (  # noqa: E402
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    DEFAULT_SEARCH_BACKEND,
    DEFAULT_SEARXNG_URL,
    call_deepseek_chat,
    collect_web_sources,
    format_sources_block,
)
from generate_province_key_enterprises import (  # noqa: E402
    DEFAULT_MYSQL_CANDIDATES,
    PROVINCES_31,
    chain_text,
    infer_demand_jobs,
    low_altitude_profile,
    reg_cap_score,
    sql_literal,
)


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def resolve_mysql(explicit: str = "") -> Path | str:
    candidates = [Path(explicit)] if explicit else []
    env_mysql = os.getenv("SAMPLE_DB_MYSQL") or os.getenv("LENGJING_MYSQL")
    if env_mysql:
        candidates.append(Path(env_mysql))
    candidates.extend(DEFAULT_MYSQL_CANDIDATES)
    candidates.extend((PROJECT_ROOT / ".local-mysql").glob("mysql-*-winx64/bin/mysql.exe"))
    for candidate in candidates:
        if candidate and candidate.exists():
            return candidate.resolve()
    for executable in ("mysql", "mariadb"):
        found = shutil_which(executable)
        if found:
            return found
    raise SystemExit("找不到 MySQL/MariaDB 客户端；请设置 SAMPLE_DB_MYSQL 或 LENGJING_MYSQL。")


def shutil_which(name: str) -> str:
    from shutil import which

    return which(name) or ""


def mysql_command(mysql: Path | str, args: argparse.Namespace) -> list[str]:
    command = [
        str(mysql),
        "--protocol=tcp",
        f"--host={args.host}",
        f"--port={args.port}",
        f"--user={args.user}",
        "--default-character-set=utf8mb4",
        "--batch",
        "--raw",
    ]
    if args.password:
        command.append(f"--password={args.password}")
    command.append(args.database)
    return command


def run_sql(mysql: Path | str, args: argparse.Namespace, sql: str) -> str:
    try:
        completed = subprocess.run(
            mysql_command(mysql, args),
            input=sql.encode("utf-8"),
            capture_output=True,
            timeout=args.db_timeout,
            check=False,
        )
    except TimeoutExpired as exc:
        raise RuntimeError(f"MySQL query timed out after {args.db_timeout}s") from exc
    stdout = completed.stdout.decode("utf-8", errors="replace")
    stderr = completed.stderr.decode("utf-8", errors="replace")
    if completed.returncode != 0:
        raise RuntimeError(stderr.strip() or stdout.strip())
    return stdout


def parse_table(output: str) -> list[dict[str, str]]:
    lines = [line for line in output.splitlines() if line.strip()]
    if not lines:
        return []
    headers = lines[0].split("\t")
    rows: list[dict[str, str]] = []
    for line in lines[1:]:
        values = ["" if value == r"\N" else value for value in line.split("\t")]
        values.extend([""] * (len(headers) - len(values)))
        rows.append(dict(zip(headers, values, strict=False)))
    return rows


def normalize_province(value: str) -> str:
    raw = (value or "").strip()
    if raw in PROVINCES_31:
        return raw
    for province in PROVINCES_31:
        short = re.sub(r"(省|市|壮族自治区|回族自治区|维吾尔自治区|自治区)$", "", province)
        if raw == short:
            return province
    raise SystemExit(f"未知省份：{value}。请使用全称，如 广东省。")


def candidate_query(province: str, limit: int) -> str:
    return f"""
SELECT CompCd, CompNm, RegCap, CompType, Industry, Area, BusScop, Chain, LstFlg, ProvNm, CityNm, RegStatus
FROM resset_lecocompinduinfo
WHERE ProvNm = {sql_literal(province)}
  AND COALESCE(NULLIF(TRIM(CompNm), ''), '') <> ''
  AND COALESCE(NULLIF(TRIM(RegStatus), ''), '') NOT LIKE '%注销%'
  AND COALESCE(NULLIF(TRIM(RegStatus), ''), '') NOT LIKE '%吊销%'
ORDER BY
  CASE
    WHEN CONCAT_WS('', CompNm, Industry, BusScop, Chain) REGEXP '低空|无人机|无人飞行器|无人驾驶航空器|eVTOL|飞行器|飞控|航测|遥感|测绘|植保|巡检|通用航空|智联网' THEN 0
    WHEN CONCAT_WS('', Industry, BusScop, Chain) REGEXP '航空|电力|通信|导航|雷达|物联网|软件|人工智能|数据处理|平台|电池|电机|动力|复合材料|碳纤维|零部件|传感器|精密|机械|电子器件|物流|应急|消防|培训' THEN 1
    ELSE 2
  END,
  CHAR_LENGTH(COALESCE(Chain, '')) DESC,
  CHAR_LENGTH(COALESCE(BusScop, '')) DESC,
  CAST(RegCap AS DECIMAL(20, 4)) DESC,
  CASE WHEN LstFlg = '是' THEN 0 ELSE 1 END,
  CompNm ASC,
  CompCd ASC
LIMIT {int(limit)};
"""


def candidate_score(row: dict[str, str]) -> tuple[Any, ...]:
    profile = low_altitude_profile(
        row.get("CompNm", ""),
        row.get("Industry", ""),
        row.get("BusScop", ""),
        row.get("Chain", ""),
    )
    chain = row.get("Chain", "")
    return (
        -int(profile.get("score") or 0),
        -len([part for part in re.split(r"[、,，/ ]+", chain or "") if part]),
        -len(row.get("BusScop", "") or ""),
        -(1 if row.get("LstFlg") == "是" else 0),
        -reg_cap_score(row.get("RegCap", "")),
        row.get("CompNm", ""),
        row.get("CompCd", ""),
    )


def fetch_candidates(mysql: Path | str, args: argparse.Namespace, province: str) -> list[dict[str, Any]]:
    rows = parse_table(run_sql(mysql, args, candidate_query(province, args.candidate_limit)))
    ranked = sorted(rows, key=candidate_score)
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in ranked:
        comp_cd = (row.get("CompCd") or "").strip()
        if not comp_cd or comp_cd in seen:
            continue
        seen.add(comp_cd)
        name = (row.get("CompNm") or "").strip()
        industry = (row.get("Industry") or "").strip()
        profile = low_altitude_profile(name, industry, row.get("BusScop", ""), row.get("Chain", ""))
        if int(profile.get("score") or 0) <= 0:
            continue
        candidates.append(
            {
                "comp_cd": comp_cd,
                "company_name": name,
                "province": province,
                "city": (row.get("CityNm") or row.get("Area") or "").strip(),
                "industry": industry,
                "chain": chain_text(row.get("Chain", "")),
                "business_summary": str(profile.get("business") or "")[:220],
                "demand_jobs": infer_demand_jobs(name, industry, row.get("BusScop", ""), row.get("Chain", "")),
                "registered_capital": row.get("RegCap", ""),
                "listed": row.get("LstFlg", ""),
                "offline_score": int(profile.get("score") or 0),
            }
        )
    return candidates[: args.llm_candidate_limit]


def build_selection_prompt(province: str, candidates: list[dict[str, Any]]) -> str:
    slim = [
        {
            "comp_cd": item["comp_cd"],
            "company_name": item["company_name"],
            "city": item["city"],
            "industry": item["industry"],
            "chain": item["chain"],
            "business_summary": item["business_summary"],
            "registered_capital": item["registered_capital"],
            "listed": item["listed"],
            "offline_score": item["offline_score"],
        }
        for item in candidates
    ]
    return (
        f"请基于联网资料和下列候选库，从{province}优选 20 家低空经济重点企业。"
        "选择应覆盖无人机/eVTOL/通航运营、飞控导航、遥感测绘、通信感知、材料部件、低空物流/巡检/植保等链条。"
        "只能从候选 JSON 中选择，不要编造企业；企业名称、comp_cd 必须原样返回。"
        "请优先选择有公开网页证据显示其与低空经济、无人机、航空器、通航、测绘遥感、低空应用相关的企业。"
        "输出必须是严格 JSON 对象，不要 Markdown，不要解释，格式为："
        '{"province":"省份","rows":[{"rank_no":1,"comp_cd":"...","company_name":"...",'
        '"city":"...","chain":"上游/中游/下游或组合","business_summary":"不超过80字",'
        '"selected_reason":"不超过80字","evidence":[{"title":"网页标题","url":"https://...","note":"证据点"}]}]}。'
        "rows 必须正好 20 条；rank_no 从 1 到 20 连续。候选 JSON：\n"
        + json.dumps(slim, ensure_ascii=False)
    )


def build_web_first_prompt(province: str) -> str:
    return (
        f"请基于联网资料，列出{province}低空经济、无人机、eVTOL、通用航空产业中"
        "最应作为省级重点企业展示的 20 家企业。"
        "优先选择行业龙头、整机/eVTOL/无人机制造、飞控导航、核心部件、低空运营服务、"
        "测绘巡检物流等真实相关企业；企业名称尽量使用工商登记全称。"
        "输出必须是严格 JSON 对象，不要 Markdown，不要解释，格式为："
        '{"province":"省份","rows":[{"rank_no":1,"company_name":"...",'
        '"city":"...","chain":"上游/中游/下游或组合","business_summary":"不超过80字",'
        '"selected_reason":"不超过80字","evidence":[{"title":"网页标题","url":"https://...","note":"证据点"}]}]}。'
        "rows 必须正好 20 条；rank_no 从 1 到 20 连续。"
    )


def build_selection_search_queries(province: str, candidates: list[dict[str, Any]], override: str = "") -> list[str]:
    if override.strip():
        return [override.strip()]
    queries = [
        f"{province} 低空经济 重点企业 无人机 eVTOL 通用航空",
        f"{province} 无人机 企业 低空经济 产业链 重点项目",
    ]
    top_names = [str(item.get("company_name") or "").strip() for item in candidates[:18] if str(item.get("company_name") or "").strip()]
    for index in range(0, len(top_names), 6):
        names = " ".join(top_names[index : index + 6])
        if names:
            queries.append(f"{province} {names} 低空经济 无人机")
    return queries[:5]


def build_web_first_search_queries(province: str, override: str = "") -> list[str]:
    if override.strip():
        return [override.strip()]
    return [
        f"{province} 低空经济 重点企业 无人机 eVTOL 通用航空",
        f"{province} 低空经济 产业链 龙头企业 无人机 企业 名单",
        f"{province} 无人机 eVTOL 通用航空 整机 飞控 导航 测绘 巡检 企业",
    ]


def filter_relevant_sources(province: str, sources: list[Any], candidates: list[dict[str, Any]]) -> list[Any]:
    candidate_names = [str(item.get("company_name") or "").strip() for item in candidates if str(item.get("company_name") or "").strip()]
    province_short = re.sub(r"(省|市|壮族自治区|回族自治区|维吾尔自治区|自治区)$", "", province)
    relevant_terms = [
        province,
        province_short,
        "低空",
        "无人机",
        "通用航空",
        "航空器",
        "飞行器",
        "eVTOL",
    ]
    low_altitude_terms = ("低空", "无人机", "通用航空", "航空器", "飞行器", "eVTOL")
    relevant_terms.extend(candidate_names[:24])
    filtered: list[Any] = []
    for source in sources:
        host = urlparse(str(getattr(source, "url", "") or "")).netloc.lower()
        if any(part in host for part in BLOCKED_SOURCE_HOST_PARTS):
            continue
        haystack = f"{getattr(source, 'title', '')}\n{getattr(source, 'text', '')}"
        has_scope = province in haystack or province_short in haystack or any(name and name in haystack for name in candidate_names[:24])
        has_low_altitude = any(term in haystack for term in low_altitude_terms)
        if has_scope and has_low_altitude:
            filtered.append(source)
    return filtered


def extract_json_object(text: str) -> dict[str, Any]:
    stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip(), flags=re.I | re.S)
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("DeepSeek 未返回 JSON 对象")
    return json.loads(stripped[start : end + 1])


def select_with_deepseek(args: argparse.Namespace, province: str, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    api_key = os.getenv(args.api_key_env, "")
    if not api_key:
        raise RuntimeError(f"缺少 DeepSeek API key：请设置环境变量 {args.api_key_env} 或在 .env 中配置。")
    if not candidates:
        raise RuntimeError(f"{province} 没有可用于优选的候选企业。")

    question = build_selection_prompt(province, candidates)
    queries = build_selection_search_queries(province, candidates, args.search_query)
    sources = collect_web_sources(
        queries,
        search_backend=args.search_backend,
        searxng_url=args.searxng_url,
        timeout=args.fetch_timeout,
        results_per_query=args.results_per_query,
        max_sources=args.max_sources,
        per_source_chars=args.per_source_chars,
        fetch_workers=args.fetch_workers,
        verbose=args.verbose,
    )
    if not sources:
        raise RuntimeError(f"{province} 联网检索未获得任何可用网页。")
    sources = filter_relevant_sources(province, sources, candidates)
    answer = call_deepseek_chat(
        [
            {
                "role": "system",
                "content": (
                    "你是低空经济产业研究员。请严格基于候选库和联网资料做企业优选，"
                    "不得编造候选库外企业；输出必须是可解析 JSON。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"联网资料：\n{format_sources_block(sources)}\n\n"
                    f"{question}\n\n"
                    "若网页资料只提供区域产业背景而没有逐家企业细节，可结合候选库字段排序，"
                    "但 evidence 中必须说明依据来自候选库还是网页资料。"
                ),
            },
        ],
        base_url=args.base_url,
        api_key=api_key,
        model=args.model,
        timeout=args.llm_timeout,
        temperature=0.2,
    )
    payload = extract_json_object(str(answer or ""))
    rows = payload.get("rows")
    if not isinstance(rows, list):
        raise ValueError("DeepSeek JSON 缺少 rows 数组。")
    web_sources = [{"index": index, "title": source.title, "url": source.url} for index, source in enumerate(sources, start=1)]
    return normalize_selected_rows(province, candidates, rows, web_sources)


def web_company_name_variants(name: str) -> list[str]:
    raw = re.sub(r"\s+", "", name or "")
    if not raw:
        return []
    variants = [raw]
    trimmed = re.sub(r"(?:股份)?有限公司$|有限责任公司$|科技有限公司$|技术有限公司$", "", raw)
    if trimmed and trimmed != raw:
        variants.append(trimmed)
    brand = re.sub(r"^.*?([A-Za-z0-9\u4e00-\u9fff]{2,8})(?:创新|智能|航空|科技|装备|通信|测绘).*$", r"\1", trimmed)
    if brand and brand not in variants and len(brand) >= 2:
        variants.append(brand)
    deduped: list[str] = []
    for variant in variants:
        if variant and variant not in deduped:
            deduped.append(variant)
    return deduped[:4]


def find_source_company_by_web_name(
    mysql: Path | str,
    args: argparse.Namespace,
    province: str,
    name: str,
) -> dict[str, str] | None:
    variants = web_company_name_variants(name)
    if not variants:
        return None
    exact_clauses = [f"REPLACE(CompNm, ' ', '') = {sql_literal(variant)}" for variant in variants]
    like_clauses = [
        f"REPLACE(CompNm, ' ', '') LIKE {sql_literal('%' + variant + '%')}"
        for variant in variants
        if len(variant) >= 2
    ]
    clauses = " OR ".join(exact_clauses + like_clauses)
    rows = parse_table(
        run_sql(
            mysql,
            args,
            f"""
SELECT CompCd, CompNm, RegCap, CompType, Industry, Area, BusScop, Chain, LstFlg, ProvNm, CityNm, RegStatus
FROM resset_lecocompinduinfo
WHERE ProvNm = {sql_literal(province)}
  AND COALESCE(NULLIF(TRIM(CompNm), ''), '') <> ''
  AND COALESCE(NULLIF(TRIM(RegStatus), ''), '') NOT LIKE '%注销%'
  AND COALESCE(NULLIF(TRIM(RegStatus), ''), '') NOT LIKE '%吊销%'
  AND ({clauses})
ORDER BY
  CASE
    WHEN REPLACE(CompNm, ' ', '') = {sql_literal(variants[0])} THEN 0
    WHEN REPLACE(CompNm, ' ', '') LIKE {sql_literal('%' + variants[0] + '%')} THEN 1
    WHEN CONCAT_WS('', CompNm, Industry, BusScop, Chain) REGEXP '低空|无人机|无人飞行器|无人驾驶航空器|eVTOL|飞行器|飞控|航测|遥感|测绘|植保|巡检|通用航空|智联网' THEN 2
    ELSE 3
  END,
  CHAR_LENGTH(COALESCE(BusScop, '')) DESC,
  CAST(RegCap AS DECIMAL(20, 4)) DESC,
  CompCd ASC
LIMIT 1;
""",
        )
    )
    return rows[0] if rows else None


def source_row_to_candidate(row: dict[str, str], province: str, raw: dict[str, Any] | None = None) -> dict[str, Any]:
    name = (row.get("CompNm") or "").strip()
    industry = (row.get("Industry") or "").strip()
    profile = low_altitude_profile(name, industry, row.get("BusScop", ""), row.get("Chain", ""))
    return {
        "comp_cd": (row.get("CompCd") or "").strip(),
        "company_name": name,
        "province": province,
        "city": str((raw or {}).get("city") or row.get("CityNm") or row.get("Area") or "").strip(),
        "industry": industry,
        "chain": chain_text(str((raw or {}).get("chain") or row.get("Chain") or "")),
        "business_summary": str((raw or {}).get("business_summary") or profile.get("business") or "")[:220],
        "demand_jobs": infer_demand_jobs(name, industry, row.get("BusScop", ""), row.get("Chain", "")),
        "registered_capital": row.get("RegCap", ""),
        "listed": row.get("LstFlg", ""),
        "offline_score": int(profile.get("score") or 0),
        "selection_origin": "web_first_matched" if raw else "offline_candidate",
    }


def select_with_deepseek_web_first(
    mysql: Path | str,
    args: argparse.Namespace,
    province: str,
    candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    api_key = os.getenv(args.api_key_env, "") or os.getenv("POLICY_LLM_API_KEY", "")
    if not api_key:
        raise RuntimeError(f"缺少 DeepSeek API key：请设置环境变量 {args.api_key_env} 或 POLICY_LLM_API_KEY。")

    queries = build_web_first_search_queries(province, args.search_query)
    sources = collect_web_sources(
        queries,
        search_backend=args.search_backend,
        searxng_url=args.searxng_url,
        timeout=args.fetch_timeout,
        results_per_query=args.results_per_query,
        max_sources=args.max_sources,
        per_source_chars=args.per_source_chars,
        fetch_workers=args.fetch_workers,
        verbose=args.verbose,
    )
    if not sources and args.search_backend != "scrape":
        sources = collect_web_sources(
            queries,
            search_backend="scrape",
            searxng_url=args.searxng_url,
            timeout=args.fetch_timeout,
            results_per_query=args.results_per_query,
            max_sources=args.max_sources,
            per_source_chars=args.per_source_chars,
            fetch_workers=args.fetch_workers,
            verbose=args.verbose,
        )
    sources = filter_relevant_sources(province, sources, candidates)
    sources_note = ""
    if not sources:
        sources_note = (
            f"{province}本轮联网检索没有获得同时命中地区与低空产业关键词的有效网页。"
            "请使用你的产业知识先生成候选企业名称，但 evidence 必须标注："
            "联网资料不足，模型产业知识生成候选，最终以数据库回库匹配成功为准。"
        )
    answer = call_deepseek_chat(
        [
            {
                "role": "system",
                "content": "你是低空经济产业研究员。请先依据联网资料判断省级重点企业，输出必须是可解析 JSON。",
            },
            {
                "role": "user",
                "content": f"联网资料：\n{format_sources_block(sources)}\n\n{sources_note}\n\n{build_web_first_prompt(province)}",
            },
        ],
        base_url=args.base_url,
        api_key=api_key,
        model=args.model,
        timeout=args.llm_timeout,
        temperature=0.2,
    )
    payload = extract_json_object(str(answer or ""))
    raw_rows = payload.get("rows")
    if not isinstance(raw_rows, list):
        raise ValueError("DeepSeek JSON 缺少 rows 数组。")

    matched_candidates: list[dict[str, Any]] = []
    selected_rows: list[dict[str, Any]] = []
    used: set[str] = set()
    for raw in raw_rows:
        if not isinstance(raw, dict):
            continue
        company_name = str(raw.get("company_name") or raw.get("company") or "").strip()
        source_row = find_source_company_by_web_name(mysql, args, province, company_name)
        if not source_row:
            continue
        comp_cd = (source_row.get("CompCd") or "").strip()
        if not comp_cd or comp_cd in used:
            continue
        used.add(comp_cd)
        candidate = source_row_to_candidate(source_row, province, raw)
        matched_candidates.append(candidate)
        selected_rows.append(
            {
                **raw,
                "comp_cd": comp_cd,
                "company_name": candidate["company_name"],
                "city": raw.get("city") or candidate.get("city"),
                "chain": raw.get("chain") or candidate.get("chain"),
                "business_summary": raw.get("business_summary") or candidate.get("business_summary"),
                "selected_reason": raw.get("selected_reason") or raw.get("reason") or "联网资料显示其属于省级低空经济重点企业。",
                "selection_origin": "web_first_matched",
            }
        )
        if len(selected_rows) >= 20:
            break

    for candidate in candidates:
        if len(selected_rows) >= 20:
            break
        comp_cd = str(candidate.get("comp_cd") or "").strip()
        if not comp_cd or comp_cd in used:
            continue
        used.add(comp_cd)
        matched_candidates.append(candidate)
        selected_rows.append(
            {
                "comp_cd": comp_cd,
                "company_name": candidate.get("company_name"),
                "city": candidate.get("city"),
                "chain": candidate.get("chain"),
                "business_summary": candidate.get("business_summary"),
                "selected_reason": "联网优选企业回库匹配不足 20 家时，由本地低空相关候选库补位。",
                "selection_origin": "offline_candidate_fill",
                "evidence": [{"title": "本地候选库补位", "url": "", "note": "候选库字段命中低空经济相关业务。"}],
            }
        )

    if len(selected_rows) != 20:
        raise ValueError(f"{province} 联网优先回库匹配后有效返回 {len(selected_rows)} 条，不等于 20。")
    web_sources = [{"index": index, "title": source.title, "url": source.url} for index, source in enumerate(sources, start=1)]
    return normalize_selected_rows(province, matched_candidates, selected_rows, web_sources)


def normalize_selected_rows(
    province: str,
    candidates: list[dict[str, Any]],
    selected_rows: list[Any],
    web_sources: Any,
) -> list[dict[str, Any]]:
    by_cd = {item["comp_cd"]: item for item in candidates}
    normalized: list[dict[str, Any]] = []
    used: set[str] = set()
    for raw in selected_rows:
        if not isinstance(raw, dict):
            continue
        comp_cd = str(raw.get("comp_cd") or raw.get("CompCd") or "").strip()
        if comp_cd not in by_cd or comp_cd in used:
            continue
        base = by_cd[comp_cd]
        evidence = raw.get("evidence")
        if not isinstance(evidence, list):
            evidence = []
        normalized.append(
            {
                "province": province,
                "rank_no": len(normalized) + 1,
                "comp_cd": comp_cd,
                "company_name": base["company_name"],
                "city": str(raw.get("city") or base.get("city") or "").strip(),
                "chain": str(raw.get("chain") or base.get("chain") or "").strip(),
                "business_summary": str(raw.get("business_summary") or base.get("business_summary") or "").strip()[:500],
                "demand_jobs": base.get("demand_jobs") or [],
                "selected_reason": str(raw.get("selected_reason") or "联网资料与候选库共同指向低空经济相关。").strip()[:500],
                "evidence_json": {
                    "evidence": evidence[:5],
                    "web_sources": web_sources,
                    "candidate": base,
                    "selection_origin": raw.get("selection_origin") or base.get("selection_origin") or "",
                },
                "source_table": SOURCE_TABLE,
            }
        )
        used.add(comp_cd)
        if len(normalized) >= 20:
            break
    if len(normalized) != 20:
        raise ValueError(f"{province} DeepSeek 有效返回 {len(normalized)} 条，不等于 20；请调高候选数或重试。")
    return normalized


def json_sql(value: Any) -> str:
    return sql_literal(json.dumps(value, ensure_ascii=False, separators=(",", ":")))


def build_insert_sql(provinces: list[str], batch_id: str, rows: list[dict[str, Any]]) -> str:
    province_literals = ", ".join(sql_literal(province) for province in provinces)
    values: list[str] = []
    for row in rows:
        values.append(
            "("
            + ", ".join(
                [
                    sql_literal(row["province"]),
                    str(int(row["rank_no"])),
                    sql_literal(row["comp_cd"]),
                    sql_literal(row["company_name"]),
                    sql_literal(row.get("city", "")),
                    sql_literal(row.get("chain", "")),
                    sql_literal(row.get("business_summary", "")),
                    json_sql(row.get("demand_jobs") or []),
                    sql_literal(row.get("selected_reason", "")),
                    json_sql(row.get("evidence_json") or {}),
                    sql_literal(row.get("source_table") or SOURCE_TABLE),
                    sql_literal(batch_id),
                    "1",
                ]
            )
            + ")"
        )
    return f"""
START TRANSACTION;
UPDATE ylt_province_key_enterprises
SET is_active = 0
WHERE is_active = 1 AND province IN ({province_literals});
INSERT INTO ylt_province_key_enterprises
  (province, rank_no, comp_cd, company_name, city, chain, business_summary, demand_jobs, selected_reason, evidence_json, source_table, batch_id, is_active)
VALUES
  {",\n  ".join(values)}
ON DUPLICATE KEY UPDATE
  comp_cd = VALUES(comp_cd),
  company_name = VALUES(company_name),
  city = VALUES(city),
  chain = VALUES(chain),
  business_summary = VALUES(business_summary),
  demand_jobs = VALUES(demand_jobs),
  selected_reason = VALUES(selected_reason),
  evidence_json = VALUES(evidence_json),
  source_table = VALUES(source_table),
  is_active = VALUES(is_active),
  updated_at = CURRENT_TIMESTAMP;
COMMIT;
"""


def write_database(mysql: Path | str, args: argparse.Namespace, provinces: list[str], batch_id: str, rows: list[dict[str, Any]]) -> None:
    ddl = CREATE_TABLE_SQL.read_text(encoding="utf-8")
    run_sql(mysql, args, ddl)
    run_sql(mysql, args, build_insert_sql(provinces, batch_id, rows))


def parse_args() -> argparse.Namespace:
    load_env(PROJECT_ROOT / ".env")
    load_env(SCRIPT_DIR / ".env")
    parser = argparse.ArgumentParser(description="联网优选每省 20 家低空经济重点企业并可写入线上库。")
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--province", help="单省全称或简称，如 广东省/广东。")
    scope.add_argument("--all", action="store_true", help="处理 31 个省级行政区。")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="只生成输出 JSON，不写数据库。")
    mode.add_argument("--write-db", action="store_true", help="建表并写入 ylt_province_key_enterprises。")
    parser.add_argument("--host", default=os.getenv("SAMPLE_DB_HOST") or os.getenv("LENGJING_DB_HOST") or "127.0.0.1")
    parser.add_argument("--port", default=os.getenv("SAMPLE_DB_PORT") or os.getenv("LENGJING_DB_PORT") or "3307")
    parser.add_argument("--user", default=os.getenv("SAMPLE_DB_USER") or os.getenv("LENGJING_DB_USER") or "root")
    parser.add_argument("--password", default=os.getenv("SAMPLE_DB_PASSWORD") or os.getenv("LENGJING_DB_PASSWORD") or "root")
    parser.add_argument("--database", default=os.getenv("LENGJING_DB_NAME", "lengjing"))
    parser.add_argument("--mysql", default="")
    parser.add_argument("--db-timeout", type=int, default=int(os.getenv("SAMPLE_DB_QUERY_TIMEOUT", "180")))
    parser.add_argument("--candidate-limit", type=int, default=180)
    parser.add_argument("--llm-candidate-limit", type=int, default=80)
    parser.add_argument("--base-url", default=os.getenv("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL))
    parser.add_argument("--model", default=os.getenv("DEEPSEEK_MODEL", DEFAULT_MODEL))
    parser.add_argument("--api-key-env", default="DEEPSEEK_API_KEY")
    parser.add_argument("--search-backend", choices=("searxng", "scrape"), default=os.getenv("DEEPSEEK_SEARCH_BACKEND", DEFAULT_SEARCH_BACKEND))
    parser.add_argument("--searxng-url", default=os.getenv("SEARXNG_URL", DEFAULT_SEARXNG_URL))
    parser.add_argument("--search-query", default="", help="单省调试时覆盖默认搜索词。")
    parser.add_argument("--max-sources", type=int, default=8)
    parser.add_argument("--results-per-query", type=int, default=8)
    parser.add_argument("--per-source-chars", type=int, default=2200)
    parser.add_argument("--fetch-workers", type=int, default=8)
    parser.add_argument("--llm-timeout", type=int, default=180)
    parser.add_argument("--fetch-timeout", type=int, default=20)
    parser.add_argument("--batch-id", default="")
    parser.add_argument("--output", default="")
    parser.add_argument(
        "--candidate-only-selection",
        action="store_true",
        help="使用旧逻辑：DeepSeek 只能从本地候选 JSON 中选择。默认使用联网清单优先、回库匹配、本地候选补位。",
    )
    parser.add_argument("--continue-on-error", action="store_true", help="处理多省时单省失败继续执行，并在输出 diagnostics 中记录错误。")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    if not args.dry_run and not args.write_db:
        args.dry_run = True
    return args


def main() -> int:
    args = parse_args()
    mysql = resolve_mysql(args.mysql)
    provinces = [normalize_province(args.province)] if args.province else list(PROVINCES_31)
    batch_id = args.batch_id or datetime.now().strftime("province-key-%Y%m%d-%H%M%S")
    all_rows: list[dict[str, Any]] = []
    diagnostics: dict[str, Any] = {}

    for province in provinces:
        try:
            print(f"[province] {province}: querying candidates", file=sys.stderr)
            candidates = fetch_candidates(mysql, args, province)
            print(f"[province] {province}: {len(candidates)} candidates, asking DeepSeek/web", file=sys.stderr)
            if args.candidate_only_selection:
                rows = select_with_deepseek(args, province, candidates)
            else:
                rows = select_with_deepseek_web_first(mysql, args, province, candidates)
            if args.write_db:
                print(f"[db] writing {province} batch {batch_id}", file=sys.stderr)
                write_database(mysql, args, [province], batch_id, rows)
            all_rows.extend(rows)
            diagnostics[province] = {"candidate_count": len(candidates), "selected_count": len(rows), "ok": True}
        except Exception as exc:  # noqa: BLE001 - allow long all-province runs to continue when requested.
            diagnostics[province] = {"ok": False, "error": str(exc)}
            if not args.continue_on_error:
                raise
            print(f"[province] {province}: failed, continue-on-error enabled: {exc}", file=sys.stderr)

    payload = {
        "ok": True,
        "mode": "write-db" if args.write_db else "dry-run",
        "batch_id": batch_id,
        "source_table": SOURCE_TABLE,
        "target_table": "ylt_province_key_enterprises",
        "province_count": len(provinces),
        "row_count": len(all_rows),
        "diagnostics": diagnostics,
        "rows": all_rows,
    }
    output = Path(args.output) if args.output else OUTPUT_DIR / f"province_key_enterprises_web_{batch_id}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("ok", "mode", "batch_id", "province_count", "row_count")}, ensure_ascii=False, indent=2))
    print(f"output={output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
