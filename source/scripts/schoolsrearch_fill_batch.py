#!/usr/bin/env python3
"""Batch-fill UAV major school records with auditable source links.

The script follows `.plans/talent-demand-report/researcher/schoolsrearch-rule.md`.
It is intentionally conservative: it writes only fields supported by fetched
source URLs and keeps final/audit JSON files for review.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pymysql
from pypdf import PdfReader


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_ROOT = PROJECT_ROOT / "source" / "generated" / "schoolsrearch_batch"
DB_NAME = "uav_major_school_20260622"
TABLE_NAME = "school_major_construction_compare"
AUDIT_TABLE = "school_major_construction_audit"

FINAL_FIELDS = [
    "province",
    "city",
    "secondary_college",
    "start_year_text",
    "key_major_status",
    "special_training_status",
    "training_objective",
    "courses",
    "training_environment",
    "employment_direction",
    "vocational_skill_training",
    "quality_course_construction",
    "planned_textbook_construction",
    "teaching_resource_library",
    "teaching_awards",
    "industry_college_construction",
    "student_skill_competition_awards",
    "teacher_team_construction",
]

FIELD_LABELS = {
    "province": "所在省份",
    "city": "所在城市",
    "secondary_college": "所属二级学院",
    "start_year_text": "开办时间",
    "key_major_status": "是否为国家（省）级双高专业、重点专业、一流专业",
    "special_training_status": "是否为定向军士培养专业、贯通培养专业",
    "training_objective": "专业培养目标",
    "courses": "开设课程情况",
    "training_environment": "实训环境建设情况",
    "employment_direction": "学生就业方向",
    "vocational_skill_training": "职业技能培训开展情况",
    "quality_course_construction": "精品课程建设情况",
    "planned_textbook_construction": "规划教材建设情况",
    "teaching_resource_library": "专业教学资源库建设情况",
    "teaching_awards": "教学成果奖获奖情况",
    "industry_college_construction": "产业学院建设情况",
    "student_skill_competition_awards": "学生技能大赛获奖情况",
    "teacher_team_construction": "教师团队建设情况",
}

PROVINCE_HINTS = {
    "上海": ("上海市", "上海市"),
    "北京": ("北京市", "北京市"),
    "天津": ("天津市", "天津市"),
    "重庆": ("重庆市", "重庆市"),
    "四川": ("四川省", ""),
    "成都": ("四川省", "成都市"),
    "宜宾": ("四川省", "宜宾市"),
    "绵阳": ("四川省", "绵阳市"),
    "自贡": ("四川省", "自贡市"),
    "山东": ("山东省", ""),
    "威海": ("山东省", "威海市"),
    "日照": ("山东省", "日照市"),
    "潍坊": ("山东省", "潍坊市"),
    "滨州": ("山东省", "滨州市"),
    "烟台": ("山东省", "烟台市"),
    "山西": ("山西省", ""),
    "广州": ("广东省", "广州市"),
    "惠州": ("广东省", "惠州市"),
    "深圳": ("广东省", "深圳市"),
    "广西": ("广西壮族自治区", ""),
    "柳州": ("广西壮族自治区", "柳州市"),
    "南京": ("江苏省", "南京市"),
    "江苏": ("江苏省", ""),
    "南通": ("江苏省", "南通市"),
    "常州": ("江苏省", "常州市"),
    "无锡": ("江苏省", "无锡市"),
    "苏州": ("江苏省", "苏州市"),
    "连云港": ("江苏省", "连云港市"),
    "江西": ("江西省", ""),
    "廊坊": ("河北省", "廊坊市"),
    "石家庄": ("河北省", "石家庄市"),
    "河北": ("河北省", ""),
    "邯郸": ("河北省", "邯郸市"),
    "河南": ("河南省", ""),
    "周口": ("河南省", "周口市"),
    "安阳": ("河南省", "安阳市"),
    "许昌": ("河南省", "许昌市"),
    "浙江": ("浙江省", ""),
    "金华": ("浙江省", "金华市"),
    "三亚": ("海南省", "三亚市"),
    "湖北": ("湖北省", ""),
    "武汉": ("湖北省", "武汉市"),
    "武昌": ("湖北省", "武汉市"),
    "襄阳": ("湖北省", "襄阳市"),
    "黄冈": ("湖北省", "黄冈市"),
    "湖南": ("湖南省", ""),
    "张家界": ("湖南省", "张家界市"),
    "长沙": ("湖南省", "长沙市"),
    "福建": ("福建省", ""),
    "厦门": ("福建省", "厦门市"),
    "泉州": ("福建省", "泉州市"),
    "福州": ("福建省", "福州市"),
    "辽宁": ("辽宁省", ""),
    "陕西": ("陕西省", ""),
    "西安": ("陕西省", "西安市"),
    "哈尔滨": ("黑龙江省", "哈尔滨市"),
    "甘肃": ("甘肃省", ""),
    "兰州": ("甘肃省", "兰州市"),
    "临夏": ("甘肃省", "临夏市"),
    "贵州": ("贵州省", ""),
    "安顺": ("贵州省", "安顺市"),
    "宁夏": ("宁夏回族自治区", ""),
    "银川": ("宁夏回族自治区", "银川市"),
    "青海": ("青海省", ""),
    "新疆": ("新疆维吾尔自治区", ""),
    "克拉玛依": ("新疆维吾尔自治区", "克拉玛依市"),
    "昌吉": ("新疆维吾尔自治区", "昌吉市"),
    "塔里木": ("新疆维吾尔自治区", "阿拉尔市"),
}

COURSE_KEYWORDS = [
    "无人机组装与调试",
    "无人机飞行操控技术",
    "无人机操控技术",
    "无人机航拍应用技术",
    "无人机航拍技术",
    "无人机测绘应用技术",
    "无人机测绘技术",
    "无人机行业应用技术",
    "无人机维护技术",
    "无人机检测与维修",
    "无人机结构与系统",
    "无人机导论",
    "无人机系统基础",
    "空气动力学与飞行原理",
    "无人机飞行安全及法律法规",
    "无人机任务载荷",
    "无人机应用系统三维建模",
    "传感器与检测技术",
    "电工电子技术",
    "机械制图",
    "工程制图",
    "单片机",
    "航空摄影测量",
    "GIS",
    "遥感技术应用",
    "虚拟仿真",
    "岗位实习",
    "毕业设计",
]


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def db_config(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "host": args.host,
        "port": args.port,
        "user": args.user,
        "password": args.password,
        "charset": "utf8mb4",
        "autocommit": False,
    }


def slugify(text: str) -> str:
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    ascii_part = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return ascii_part or digest


def clean_text(text: str) -> str:
    text = html.unescape(text)
    text = re.sub(r"<script\b.*?</script>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<style\b.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fetch_url(url: str, timeout: int = 18) -> tuple[bytes, str]:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 schoolsrearch/1.0",
            "Accept": "text/html,application/pdf,application/xhtml+xml,*/*",
        },
    )
    context = ssl.create_default_context()
    with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
        return response.read(5_000_000), response.headers.get("Content-Type", "")


def bing_rss(query: str, limit: int = 8) -> list[dict[str, str]]:
    url = "https://www.bing.com/search?format=rss&q=" + urllib.parse.quote(query)
    try:
        data, _ = fetch_url(url)
    except Exception:
        return []
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return []
    items: list[dict[str, str]] = []
    for item in root.findall(".//item")[:limit]:
        title = item.findtext("title") or ""
        link = item.findtext("link") or ""
        desc = clean_text(item.findtext("description") or "")
        items.append({"title": title, "url": link, "snippet": desc, "source_type": "search_result"})
    return items


def is_probably_official(url: str, school: str) -> bool:
    host = urllib.parse.urlparse(url).netloc.lower()
    if "bing.com" in host or "baidu.com" in host or "so.com" in host:
        return False
    if host.endswith(".edu.cn") or ".edu.cn" in host:
        return True
    if "zhaosheng" in host or "zs." in host or "jw." in host or "jwc." in host:
        return True
    if any(token in host for token in ["school", "college", "edu"]):
        return True
    short = school.replace("职业技术学院", "").replace("职业大学", "").replace("学院", "")
    return bool(short and short[:2] in url)


def source_score(result: dict[str, str], school: str) -> int:
    text = result["title"] + " " + result["url"] + " " + result.get("snippet", "")
    score = 0
    if is_probably_official(result["url"], school):
        score += 8
    if school in text:
        score += 4
    if "无人机" in text:
        score += 4
    if "人才培养方案" in text:
        score += 5
    if "专业介绍" in text or "招生" in text:
        score += 3
    if result["url"].lower().endswith(".pdf") or ".pdf" in result["url"].lower():
        score += 3
    return score


def discover_sources(school: str) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    queries = [
        f"{school} 无人机应用技术专业 人才培养方案",
        f"{school} 无人机应用技术专业介绍",
        f"{school} 无人机应用技术 招生",
    ]
    query_log: list[dict[str, Any]] = []
    seen: set[str] = set()
    sources: list[dict[str, str]] = []
    for query in queries:
        query_log.append({"query": query, "engine": "bing_rss", "searched_at": dt.datetime.now().isoformat(timespec="seconds")})
        for result in bing_rss(query):
            url = result.get("url", "")
            if not url or url in seen:
                continue
            seen.add(url)
            result["score"] = str(source_score(result, school))
            result["is_official"] = str(is_probably_official(url, school)).lower()
            sources.append(result)
        time.sleep(0.4)
    sources.sort(key=lambda row: int(row.get("score", "0")), reverse=True)
    return sources[:10], query_log


def extract_html_sources(base_url: str, text: str) -> list[str]:
    urls: list[str] = []
    for attr in ("href", "src"):
        for match in re.finditer(attr + r'\s*=\s*["\']([^"\']+)["\']', text, flags=re.I):
            raw = html.unescape(match.group(1))
            if any(token in raw.lower() for token in [".pdf", "download", "__local", "attach"]):
                urls.append(urllib.parse.urljoin(base_url, raw))
    return urls


def pdf_text_from_bytes(data: bytes, scratch: Path) -> str:
    scratch.write_bytes(data)
    try:
        reader = PdfReader(str(scratch))
        parts = [(page.extract_text() or "") for page in reader.pages[:80]]
        return "\n".join(parts)
    except Exception:
        return ""


def fetch_source_text(source: dict[str, str], school: str, scratch_dir: Path) -> dict[str, Any]:
    url = source["url"]
    payload = {**source, "fetched": False, "content_text": "", "pdf_urls": [], "page_url": url}
    try:
        data, content_type = fetch_url(url)
    except Exception as exc:
        payload["fetch_error"] = str(exc)
        return payload
    payload["fetched"] = True
    lower_url = url.lower()
    if "pdf" in content_type.lower() or lower_url.endswith(".pdf"):
        payload["content_text"] = pdf_text_from_bytes(data, scratch_dir / (slugify(url) + ".pdf"))
        payload["pdf_urls"] = [url]
        return payload
    for encoding in ("utf-8", "gb18030", "gbk"):
        try:
            raw_text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            raw_text = data.decode("utf-8", errors="replace")
    pdf_urls = extract_html_sources(url, raw_text)
    payload["pdf_urls"] = pdf_urls[:8]
    html_text = clean_text(raw_text)
    payload["content_text"] = html_text
    # Prefer embedded major-specific PDF text when present.
    pdf_texts = []
    for pdf_url in pdf_urls[:4]:
        if "无人机" not in urllib.parse.unquote(pdf_url) and "人才培养" not in raw_text[max(0, raw_text.find(pdf_url) - 300): raw_text.find(pdf_url) + 300]:
            continue
        try:
            pdf_data, _ = fetch_url(pdf_url, timeout=25)
            text = pdf_text_from_bytes(pdf_data, scratch_dir / (slugify(pdf_url) + ".pdf"))
            if "无人机" in text:
                pdf_texts.append({"url": pdf_url, "text": text})
        except Exception:
            continue
    if pdf_texts:
        payload["content_text"] = html_text + "\n" + "\n".join(item["text"] for item in pdf_texts)
        payload["selected_pdf_url"] = pdf_texts[0]["url"]
    return payload


def around(text: str, keywords: list[str], window: int = 420) -> str:
    best = ""
    for keyword in keywords:
        index = text.find(keyword)
        if index >= 0:
            best = text[max(0, index - 80): index + window]
            break
    return re.sub(r"\s+", " ", best).strip()


def sentence_with(text: str, keywords: list[str], window: int = 700) -> str:
    snippet = around(text, keywords, window)
    if not snippet:
        return ""
    # Trim obvious table-of-contents fragments.
    if "................................................................" in snippet:
        second = text.find(keywords[0], text.find(keywords[0]) + 1) if keywords else -1
        if second >= 0:
            snippet = text[max(0, second - 80): second + window]
    return re.sub(r"\s+", " ", snippet).strip(" ：:;；，,")


def infer_location(school: str) -> tuple[str, str, str]:
    for key, (province, city) in sorted(PROVINCE_HINTS.items(), key=lambda item: len(item[0]), reverse=True):
        if key in school:
            return province, city, f"由院校名称中的地域词“{key}”推断，需人工复核"
    return "", "", ""


def extract_fields(row: dict[str, Any], fetched_sources: list[dict[str, Any]]) -> tuple[dict[str, str], dict[str, Any]]:
    school = row["school_name"]
    combined = "\n".join(source.get("content_text", "")[:120_000] for source in fetched_sources if source.get("content_text"))
    best_source = next((source for source in fetched_sources if source.get("content_text") and "无人机" in source.get("content_text", "")), None)
    source_url = (best_source or {}).get("selected_pdf_url") or (best_source or {}).get("url", "")
    page_url = (best_source or {}).get("page_url", source_url)
    pdf_url = (best_source or {}).get("selected_pdf_url", source_url if source_url.lower().endswith(".pdf") else "")

    values: dict[str, str] = {}
    evidence: dict[str, Any] = {}

    def add(field: str, value: str, quote: str = "", confidence: str = "medium", reason: str = "") -> None:
        value = re.sub(r"\s+", " ", value or "").strip()
        if not value:
            return
        values[field] = value
        evidence[FIELD_LABELS[field]] = {
            "value": value,
            "source_url": source_url,
            "source_page_url": page_url,
            "source_pdf_url": pdf_url,
            "evidence_quote": quote[:500] if quote else value[:500],
            "confidence": confidence,
            "adoption_reason": reason or "自动抽取，需抽样复核",
        }

    if not row.get("province") or not row.get("city"):
        province, city, reason = infer_location(school)
        if province:
            add("province", province, school, "low", reason)
        if city:
            add("city", city, school, "low", reason)

    text = combined
    if text:
        college_snip = sentence_with(text, ["学院", "系", "专业隶属", "所属"], 260)
        match = re.search(r"([\u4e00-\u9fa5A-Za-z0-9]{2,24}(?:学院|系|部))", college_snip)
        if match and "职业" not in match.group(1) and "学院" in match.group(1):
            add("secondary_college", match.group(1), college_snip, "medium", "来源文本中出现二级学院/院系信息")

        year_snip = sentence_with(text, ["开设", "获批", "招生", "成立"], 360)
        year_match = re.search(r"(20\d{2}|19\d{2})\s*年", year_snip)
        if year_match:
            add("start_year_text", year_match.group(0), year_snip, "medium", "来源文本中出现开设/招生/获批年份")

        objective = sentence_with(text, ["培养目标"], 950)
        if objective and "目录" not in objective[:80] and len(objective) > 80:
            add("training_objective", objective, objective, "high" if pdf_url else "medium", "从培养目标章节抽取")

        found_courses = []
        for course in COURSE_KEYWORDS:
            if course in text and course not in found_courses:
                found_courses.append(course)
        if found_courses:
            add("courses", "；".join(found_courses[:30]), "；".join(found_courses[:30]), "medium", "从课程设置/专业介绍文本中匹配专业课名称")

        training = sentence_with(text, ["实训室", "实训基地", "教学条件", "实践教学", "飞行场"], 800)
        if training:
            add("training_environment", training, training, "medium", "从实训/教学条件相关文本抽取")

        employment = sentence_with(text, ["就业方向", "职业面向", "主要岗位", "毕业生可", "从事"], 700)
        if employment:
            add("employment_direction", employment, employment, "medium", "从就业方向/职业面向文本抽取")

        cert = sentence_with(text, ["CAAC", "1+X", "AOPA", "UTC", "证书", "执照"], 600)
        if cert:
            add("vocational_skill_training", cert, cert, "medium", "从证书/执照相关文本抽取")

        key_major = sentence_with(text, ["双高", "高水平专业群", "重点专业"], 500)
        if key_major and school in text:
            add("key_major_status", key_major, key_major, "low", "检测到双高/重点专业相关文本，需人工核验是否指向本专业")

        special = sentence_with(text, ["定向培养军士", "定向军士", "贯通培养", "中高职贯通"], 500)
        if special:
            add("special_training_status", special, special, "medium", "检测到定向军士/贯通培养相关文本")

        teacher = sentence_with(text, ["师资队伍", "教师团队", "双师", "专任教师"], 700)
        if teacher and "目录" not in teacher[:80]:
            add("teacher_team_construction", teacher, teacher, "medium", "从师资队伍相关文本抽取")

        for field, keywords in {
            "quality_course_construction": ["精品课程", "在线精品课程", "精品在线开放课程"],
            "planned_textbook_construction": ["规划教材", "教材"],
            "teaching_resource_library": ["教学资源库", "资源库"],
            "teaching_awards": ["教学成果奖"],
            "industry_college_construction": ["产业学院"],
            "student_skill_competition_awards": ["技能大赛", "职业院校技能大赛", "竞赛"],
        }.items():
            snip = sentence_with(text, keywords, 550)
            if snip and "无人机" in snip:
                add(field, snip, snip, "medium", f"从{FIELD_LABELS[field]}相关文本抽取")

    return values, evidence


def ensure_audit_table(conn: pymysql.connections.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cur.execute(f"USE `{DB_NAME}`")
        cur.execute(
            f"""
            CREATE TABLE IF NOT EXISTS `{AUDIT_TABLE}` (
              id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
              school_record_id BIGINT UNSIGNED NOT NULL,
              school_name VARCHAR(255) NOT NULL,
              final_json LONGTEXT NOT NULL,
              audit_json LONGTEXT NOT NULL,
              status VARCHAR(64) NOT NULL,
              updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
              UNIQUE KEY uniq_school_record_id (school_record_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
        )
    conn.commit()


def select_rows(conn: pymysql.connections.Connection, limit: int, offset: int) -> list[dict[str, Any]]:
    with conn.cursor(pymysql.cursors.DictCursor) as cur:
        cur.execute(
            f"""
            SELECT *
            FROM `{DB_NAME}`.`{TABLE_NAME}`
            ORDER BY id
            LIMIT %s OFFSET %s
            """,
            (limit, offset),
        )
        return list(cur.fetchall())


def merge_values(row: dict[str, Any], extracted: dict[str, str]) -> dict[str, str]:
    merged: dict[str, str] = {}
    for field in FINAL_FIELDS:
        current = row.get(field)
        if current is not None and str(current).strip() and str(current).strip() != "未获取":
            merged[field] = str(current).strip()
        elif extracted.get(field):
            merged[field] = extracted[field]
        else:
            merged[field] = "未获取"
    return merged


def update_database(conn: pymysql.connections.Connection, row: dict[str, Any], extracted: dict[str, str], final: dict[str, Any], audit: dict[str, Any], dry_run: bool) -> None:
    status = "dry_run" if dry_run else "updated"
    if not dry_run:
        assignments = []
        params: list[Any] = []
        for field, value in extracted.items():
            current = row.get(field)
            if current is None or not str(current).strip() or str(current).strip() == "未获取":
                assignments.append(f"`{field}`=%s")
                params.append(value)
        if assignments:
            params.append(row["id"])
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{DB_NAME}`.`{TABLE_NAME}` SET {', '.join(assignments)} WHERE id=%s",
                    params,
                )
    with conn.cursor() as cur:
        cur.execute(
            f"""
            INSERT INTO `{DB_NAME}`.`{AUDIT_TABLE}`
            (school_record_id, school_name, final_json, audit_json, status)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
              final_json=VALUES(final_json),
              audit_json=VALUES(audit_json),
              status=VALUES(status),
              updated_at=CURRENT_TIMESTAMP
            """,
            (
                row["id"],
                row["school_name"],
                json.dumps(final, ensure_ascii=False, indent=2),
                json.dumps(audit, ensure_ascii=False, indent=2),
                status,
            ),
        )
    conn.commit()


def process_row(row: dict[str, Any], output_root: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, str]]:
    school = row["school_name"]
    slug = f"{int(row['id']):03d}-{slugify(school)}"
    school_dir = output_root / slug
    scratch_dir = school_dir / "scratch"
    scratch_dir.mkdir(parents=True, exist_ok=True)

    sources, query_log = discover_sources(school)
    fetched = []
    for source in sources[:5]:
        fetched_source = fetch_source_text(source, school, scratch_dir)
        fetched.append(fetched_source)
        if fetched_source.get("content_text") and "无人机" in fetched_source.get("content_text", ""):
            # Fetch at least two useful sources where possible, but avoid needless crawling.
            useful = sum(1 for item in fetched if item.get("content_text") and "无人机" in item.get("content_text", ""))
            if useful >= 2:
                break
        time.sleep(0.3)

    extracted, evidence = extract_fields(row, fetched)
    merged = merge_values(row, extracted)
    final = {
        "院校名称": school,
        **{FIELD_LABELS[field]: merged[field] for field in FINAL_FIELDS},
        "主要资料来源": "",
        "主要资料来源链接": "",
        "PDF来源链接": "",
        "核验日期": dt.date.today().isoformat(),
        "来源备注": "",
    }
    primary = next((src for src in fetched if src.get("content_text") and "无人机" in src.get("content_text", "")), None)
    if primary:
        final["主要资料来源"] = primary.get("title") or "自动发现来源"
        final["主要资料来源链接"] = primary.get("page_url") or primary.get("url", "")
        final["PDF来源链接"] = primary.get("selected_pdf_url") or ""
        final["来源备注"] = "自动抽取字段已在 audit_json 中保留字段级出处链接；低置信字段需人工复核。"

    audit = {
        "school": school,
        "major": "无人机应用技术",
        "record_id": row["id"],
        "query_log": query_log,
        "sources": [
            {
                "source_id": f"S{idx}",
                "title": src.get("title", ""),
                "url": src.get("url", ""),
                "source_type": "学校官网/教务处/招生网候选" if src.get("is_official") == "true" else "搜索候选",
                "published_at": "",
                "is_official": src.get("is_official") == "true",
                "is_major_specific": "无人机" in (src.get("content_text") or src.get("snippet", "")),
                "usable": bool(src.get("content_text") and "无人机" in src.get("content_text", "")),
                "score": src.get("score", ""),
                "pdf_urls": src.get("pdf_urls", []),
                "selected_pdf_url": src.get("selected_pdf_url", ""),
                "fetch_error": src.get("fetch_error", ""),
            }
            for idx, src in enumerate(fetched, start=1)
        ],
        "field_evidence": evidence,
        "extracted_fields": extracted,
        "status": "auto_partial" if extracted else "needs_manual_review",
    }

    (school_dir / "final.json").write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")
    (school_dir / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    return final, audit, extracted


def write_summary(output_root: Path, summaries: list[dict[str, Any]]) -> None:
    output_root.mkdir(parents=True, exist_ok=True)
    (output_root / "summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# schoolsrearch batch summary",
        "",
        f"- generated_at: {dt.datetime.now().isoformat(timespec='seconds')}",
        f"- records: {len(summaries)}",
        "",
        "| id | school | status | extracted_fields | primary_source |",
        "|---:|---|---|---:|---|",
    ]
    for item in summaries:
        lines.append(
            f"| {item['id']} | {item['school']} | {item['status']} | {item['extracted_count']} | {item.get('primary_source','')} |"
        )
    (output_root / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3307)
    parser.add_argument("--user", default="root")
    parser.add_argument("--password", default="root")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    output_root = OUTPUT_ROOT / dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    output_root.mkdir(parents=True, exist_ok=True)
    conn = pymysql.connect(**db_config(args))
    ensure_audit_table(conn)
    rows = select_rows(conn, args.limit, args.offset)
    summaries: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        print(f"[{index}/{len(rows)}] {row['school_name']}", flush=True)
        try:
            final, audit, extracted = process_row(row, output_root)
            update_database(conn, row, extracted, final, audit, args.dry_run)
            summaries.append(
                {
                    "id": row["id"],
                    "school": row["school_name"],
                    "status": audit["status"],
                    "extracted_count": len(extracted),
                    "extracted_fields": list(extracted.keys()),
                    "primary_source": final.get("主要资料来源链接", ""),
                    "output_dir": str((output_root / f"{int(row['id']):03d}-{slugify(row['school_name'])}").resolve()),
                }
            )
        except Exception as exc:
            summaries.append(
                {
                    "id": row["id"],
                    "school": row["school_name"],
                    "status": "error",
                    "error": str(exc),
                    "extracted_count": 0,
                    "output_dir": "",
                }
            )
            print(f"  ERROR: {exc}", flush=True)
        write_summary(output_root, summaries)
    print(f"summary={output_root / 'summary.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
