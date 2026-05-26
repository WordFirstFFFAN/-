#!/usr/bin/env python3
"""Generate policy report content, remove dead links, and write Vue content data.

The workflow is intentionally split into visible stages:
1. ask the model with a markdown prompt
2. parse the returned markdown policy tables
3. validate source URLs and drop whole invalid rows
4. write JSON/Markdown audit files and a TypeScript module for the fixed page

API keys are read from environment variables and are never written to disk.
"""

from __future__ import annotations

import argparse
import contextlib
import html
import json
import os
import re
import socket
import ssl
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, quote_plus, unquote, urlparse, urlunparse
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

try:
    from msvcrt import LK_LOCK, LK_UNLCK, locking
except ImportError:  # pragma: no cover - Windows Task Scheduler is the target runtime.
    LK_LOCK = LK_UNLCK = None
    locking = None


DEFAULT_BASE_URL = "https://testvideo.site/v1"
DEFAULT_MODEL = "gpt-5.5"
DEFAULT_PROMPT_PATH = ""
DEFAULT_OUTPUT_DIR = Path(__file__).parent.parent / "generated/policy_workflow"
DEFAULT_TS_OUTPUT = Path("source/src/app/views/drone_data_platform/generated_report_content.ts")
DEFAULT_POLICY_STORE = DEFAULT_OUTPUT_DIR / "policy_store.json"
DEFAULT_WORKFLOW_LOCK = DEFAULT_OUTPUT_DIR / "policy_workflow.lock"
POLICY_BATCHES_PER_CATEGORY = 5
POLICY_BATCH_TARGET_ROWS = 4
POLICY_NEW_ROWS_PER_CATEGORY_LIMIT = 10
POLICY_STORE_ROWS_PER_CATEGORY_LIMIT = 30
POLICY_DISPLAY_ROWS_PER_CATEGORY_LIMIT = 10
POLICY_RECENT_YEAR_MIN = int(os.getenv("POLICY_RECENT_YEAR_MIN", "2025"))
POLICY_RECENT_MIN_SCORE = POLICY_RECENT_YEAR_MIN * 10000 + 101
POLICY_STRICT_RECENT = os.getenv("POLICY_STRICT_RECENT", "1") != "0"
POLICY_USE_SCRIPT_WEB_SEARCH = os.getenv("POLICY_USE_SCRIPT_WEB_SEARCH", "1") != "0"
POLICY_LLM_STRICT_URL_POOL = os.getenv("POLICY_LLM_STRICT_URL_POOL", "1") != "0"
POLICY_SEARCH_PROVIDER = os.getenv("POLICY_SEARCH_PROVIDER", "bing").lower()
POLICY_ENABLE_DUCKDUCKGO = os.getenv("POLICY_ENABLE_DUCKDUCKGO", "0") == "1"
POLICY_SEARCH_RESULTS_PER_QUERY = int(os.getenv("POLICY_SEARCH_RESULTS_PER_QUERY", "8"))
POLICY_WEB_CANDIDATES_PER_CATEGORY = int(os.getenv("POLICY_WEB_CANDIDATES_PER_CATEGORY", "18"))
POLICY_OFFICIAL_HOSTS = (
    "www.gov.cn",
    "gov.cn",
    "www.npc.gov.cn",
    "npc.gov.cn",
    "www.cppcc.gov.cn",
    "cppcc.gov.cn",
    "www.moe.gov.cn",
    "moe.gov.cn",
    "www.miit.gov.cn",
    "miit.gov.cn",
    "www.caac.gov.cn",
    "caac.gov.cn",
    "www.ndrc.gov.cn",
    "ndrc.gov.cn",
    "www.samr.gov.cn",
    "samr.gov.cn",
    "www.sasac.gov.cn",
    "sasac.gov.cn",
)
POLICY_RELEVANCE_KEYWORDS = ("政策", "通知", "意见", "规划", "方案", "纲要", "条例", "办法", "低空", "无人机", "通用航空", "职业教育", "产教融合", "技能人才")
POLICY_INSTITUTION_WHITELIST = (
    "国务院",
    "中央",
    "全国人大",
    "全国政协",
    "国家发展改革委",
    "发展改革委",
    "工业和信息化部",
    "工信部",
    "教育部",
    "民航局",
    "中国民用航空局",
    "市场监管总局",
    "国家市场监督管理总局",
    "国务院国资委",
    "国资委",
    "财政部",
    "交通运输部",
    "公安部",
    "商务部",
    "自然资源部",
    "生态环境部",
    "国家统计局",
    "国家标准委",
    "委员会",
)
POLICY_FORMAL_DOCUMENT_KEYWORDS = (
    "通知",
    "意见",
    "办法",
    "规划",
    "指南",
    "标准",
    "报告",
    "会议",
    "会议部署",
    "法律",
    "法规",
    "条例",
    "统计分类",
    "方案",
    "纲要",
)
POLICY_PERSONAL_CONTENT_KEYWORDS = ("专访", "访谈", "署名文章", "专栏")
POLICY_PERSONAL_SOURCE_KEYWORDS = ("个人公众号", "个人专栏", "媒体专访栏目")
POLICY_PERSONAL_ROLE_COLON_RE = re.compile(
    r"^[^:：]{0,40}(?:委员|代表|董事长|书记|局长|总经理|教授|研究员|院士|主任|理事长|会长|专家|学者|负责人)[\u4e00-\u9fff]{0,4}\s*[:：]"
)
POLICY_PERSON_NAME_COLON_RE = re.compile(r"^[\u4e00-\u9fff]{2,4}\s*[:：]")
POLICY_DOCUMENT_NUMBER_RE = re.compile(r"〔\d{4}〕\s*\d+\s*号")

SOURCE_RE = re.compile(r"【\s*来源[:：](?P<name>[^@】]+)@地址[:：](?P<url>https?://[^\s】]+)\s*】")
POLICY_BATCH_TOPICS = {
    "产业政策": "低空经济、无人机、通用航空、智能制造、无人机应用技术专业产业链直接相关政策",
    "职业教育政策": "职业教育、产教融合、专业建设、技能人才，且能承接无人机应用技术专业培养",
}
POLICY_WEB_SEARCH_QUERIES = {
    "产业政策": [
        "site:gov.cn 2025 低空经济 无人机 政策",
        "site:gov.cn 2025 通用航空 低空经济 政策",
        "site:miit.gov.cn 2025 无人机 低空经济 政策",
        "site:caac.gov.cn 2025 无人机 低空经济 政策",
        "site:ndrc.gov.cn 2025 低空经济 政策",
        "site:gov.cn 2026 低空经济 无人机 政策",
        "site:gov.cn 2025 政府工作报告 低空经济",
    ],
    "职业教育政策": [
        "site:gov.cn 2025 职业教育 技能人才 政策",
        "site:moe.gov.cn 2025 职业教育 专业建设 政策",
        "site:moe.gov.cn 2025 产教融合 职业教育 政策",
        "site:gov.cn 2025 教育强国 职业教育 技能人才",
        "site:moe.gov.cn 2025 职业教育 专业目录",
        "site:moe.gov.cn 2026 职业教育 政策",
        "site:gov.cn 2025 教育强国建设规划纲要 职业教育",
    ],
}
POLICY_SEED_URLS = {
    "产业政策": [
        "https://www.gov.cn/lianbo/202602/content_7056842.htm",
        "https://www.gov.cn/zhengce/zhengceku/202602/content_7056835.htm",
        "https://www.samr.gov.cn/bzjss/zcfg/art/2026/art_688745c034654328b589af994eb4d2f6.html",
        "https://www.gov.cn/zhengce/202501/content_6996109.htm",
        "http://www.sasac.gov.cn/n2588025/n2588134/c33502480/content.html",
        "http://www.cppcc.gov.cn/zxww/2025/03/25/ARTI1742867983849268.shtml",
    ],
    "职业教育政策": [
        "https://www.moe.gov.cn/jyb_xwfb/gzdt_gzdt/s5987/202501/t20250119_1176166.html",
        "https://www.gov.cn/zhengce/202501/content_6999913.htm",
        "https://www.gov.cn/gongbao/2025/issue_11846/202502/content_7002799.html",
        "https://www.moe.gov.cn/jyb_xwfb/xw_zt/moe_357/2025/2025_zt08/mtbd/202505/t20250509_1189846.html",
        "https://www.moe.gov.cn/jyb_xwfb/xw_zt/moe_357/2026/2026_zt02/qgsdjyxw/08/202601/t20260122_1427227.html",
        "https://www.moe.gov.cn/jyb_xwfb/xw_zt/moe_357/2026/2026_zt03/lhjy/lhsy/202603/t20260303_1429849.html",
    ],
}


@dataclass
class PolicyRow:
    publishDate: str
    title: str
    content: str
    urls: list[str]
    tableTitle: str


@dataclass
class LinkCheck:
    url: str
    ok: bool
    status: int | None = None
    finalUrl: str | None = None
    reason: str = ""
    category: str = ""
    elapsedMs: int | None = None
    errorMessage: str = ""


@dataclass
class CleanPolicyRow:
    publishDate: str
    title: str
    content: str
    urls: list[str]
    tableTitle: str
    linkChecks: list[LinkCheck]


@dataclass
class WebPolicyCandidate:
    tableTitle: str
    publishDate: str
    title: str
    sourceName: str
    url: str
    snippet: str


@dataclass
class GenerationResult:
    markdown: str
    droppedRows: list[dict[str, Any]]


def policy_date_score(date_text: str) -> int:
    text = (date_text or "").strip()
    if not text:
        return 0

    year = month = day = 0

    iso_match = re.search(r"(\d{4})[-/.](\d{1,2})(?:[-/.](\d{1,2}))?", text)
    if iso_match:
        year = int(iso_match.group(1))
        month = int(iso_match.group(2))
        if iso_match.group(3):
            day = int(iso_match.group(3))
    else:
        year_match = re.search(r"(\d{4})\s*年", text)
        if year_match:
            year = int(year_match.group(1))
        month_match = re.search(r"年\s*(\d{1,2})\s*月", text)
        if month_match:
            month = int(month_match.group(1))
        day_match = re.search(r"月\s*(\d{1,2})\s*日", text)
        if day_match:
            day = int(day_match.group(1))
        if year == 0:
            bare_year = re.search(r"(?<!\d)(\d{4})(?!\d)", text)
            if bare_year:
                year = int(bare_year.group(1))

    if year == 0:
        return 0
    if not 1 <= month <= 12:
        month = 0
    if not 1 <= day <= 31:
        day = 0
    return year * 10000 + month * 100 + day


def is_recent_policy_row(row: CleanPolicyRow | PolicyRow) -> bool:
    if not POLICY_STRICT_RECENT:
        return True
    return policy_date_score(row.publishDate) >= POLICY_RECENT_MIN_SCORE


def source_from_policy_row(row: PolicyRow | CleanPolicyRow) -> str:
    source_names = [match.group("name").strip() for match in SOURCE_RE.finditer(row.content or "") if match.group("name").strip()]
    if source_names:
        return " ".join(source_names)
    derived_sources = [source_name_from_url(url) for url in row.urls if url]
    return " ".join(source for source in derived_sources if source)


def national_policy_filter_reason(title: str, source: str) -> str:
    normalized_title = re.sub(r"\s+", "", title or "").strip("《》〈〉“”\"'『』【】[]（）()")
    normalized_source = re.sub(r"\s+", "", source or "")
    combined = f"{normalized_title} {normalized_source}"

    if POLICY_PERSONAL_ROLE_COLON_RE.search(normalized_title):
        return "matched personal title pattern"
    if POLICY_PERSON_NAME_COLON_RE.search(normalized_title):
        return "matched personal name colon pattern"
    if any(keyword in normalized_title for keyword in POLICY_PERSONAL_CONTENT_KEYWORDS):
        return "matched personal content keyword"
    if any(keyword in normalized_source for keyword in POLICY_PERSONAL_SOURCE_KEYWORDS):
        return "matched personal source keyword"
    if any(institution in combined for institution in POLICY_INSTITUTION_WHITELIST):
        return ""
    if POLICY_DOCUMENT_NUMBER_RE.search(normalized_title):
        return ""
    if any(keyword in normalized_title for keyword in POLICY_FORMAL_DOCUMENT_KEYWORDS):
        return ""
    return ""


def is_national_level_policy(title: str, source: str) -> bool:
    return not national_policy_filter_reason(title, source)


def read_text(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text()


def strip_html_tags(text: str) -> str:
    text = re.sub(r"(?is)<(script|style|noscript|svg).*?</\1>", " ", text)
    text = re.sub(r"(?is)<br\s*/?>", "\n", text)
    text = re.sub(r"(?is)</p\s*>|</div\s*>|</li\s*>|</h[1-6]\s*>", "\n", text)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def decode_response_body(raw: bytes, content_type: str = "") -> str:
    charset_match = re.search(r"charset=([\w-]+)", content_type or "", re.I)
    encodings = [charset_match.group(1)] if charset_match else []
    encodings.extend(["utf-8", "gb18030", "gbk"])
    for encoding in encodings:
        if not encoding:
            continue
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def fetch_url_text(url: str, timeout: int = 20, max_bytes: int = 500000, insecure_ssl: bool = False) -> str:
    request = Request(
        url,
        method="GET",
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
    )
    context = ssl._create_unverified_context() if insecure_ssl else None
    try:
        with urlopen(request, timeout=timeout, context=context) as response:
            raw = response.read(max_bytes)
            return decode_response_body(raw, response.headers.get("Content-Type", ""))
    except Exception as exc:
        if not insecure_ssl and "CERTIFICATE_VERIFY_FAILED" in str(exc):
            return fetch_url_text(url, timeout=timeout, max_bytes=max_bytes, insecure_ssl=True)
        raise


def canonical_search_url(url: str) -> str:
    url = html.unescape(url)
    parsed = urlparse(url)
    if "bing.com" in parsed.netloc and parsed.path.startswith("/ck/a"):
        values = parse_qs(parsed.query)
        for key in ("u", "url"):
            if values.get(key):
                candidate = values[key][0]
                if candidate.startswith("a1"):
                    candidate = candidate[2:]
                try:
                    import base64

                    padded = candidate + "=" * (-len(candidate) % 4)
                    decoded = base64.urlsafe_b64decode(padded).decode("utf-8", errors="ignore")
                    if decoded.startswith(("http://", "https://")):
                        return decoded
                except Exception:
                    pass
                decoded = unquote(candidate)
                if decoded.startswith(("http://", "https://")):
                    return decoded
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        values = parse_qs(parsed.query)
        if values.get("uddg"):
            return unquote(values["uddg"][0])
    return url


def is_official_policy_url(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if not parsed.scheme.startswith("http"):
        return False
    if host not in POLICY_OFFICIAL_HOSTS:
        return False
    if any(bad in parsed.path.lower() for bad in ("/search", "/sousuo", "/index", "/node_", "/col/")):
        return False
    return has_deep_path(url, min_parts=2)


def extract_page_title(html_text: str) -> str:
    patterns = [
        r"(?is)<meta\s+property=[\"']og:title[\"']\s+content=[\"']([^\"']+)",
        r"(?is)<meta\s+name=[\"']title[\"']\s+content=[\"']([^\"']+)",
        r"(?is)<title[^>]*>(.*?)</title>",
        r"(?is)<h1[^>]*>(.*?)</h1>",
    ]
    for pattern in patterns:
        match = re.search(pattern, html_text)
        if match:
            title = strip_html_tags(match.group(1))
            title = re.sub(r"[_\-].*$", "", title).strip()
            if title:
                return title
    return ""


def extract_publish_date(text: str) -> str:
    patterns = [
        r"(\d{4})[-年](\d{1,2})[-月](\d{1,2})",
        r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日",
        r"发布时间[:：\s]*(\d{4})[-./年](\d{1,2})[-./月](\d{1,2})",
        r"发布日期[:：\s]*(\d{4})[-./年](\d{1,2})[-./月](\d{1,2})",
        r"公开日期[:：\s]*(\d{4})[-./年](\d{1,2})[-./月](\d{1,2})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            year, month, day = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
            return f"{year}年{month}月{day}日"
    return ""


def source_name_from_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if "moe.gov.cn" in host:
        return "教育部"
    if "miit.gov.cn" in host:
        return "工业和信息化部"
    if "caac.gov.cn" in host:
        return "中国民用航空局"
    if "ndrc.gov.cn" in host:
        return "国家发展改革委"
    if "samr.gov.cn" in host:
        return "市场监管总局"
    if "sasac.gov.cn" in host:
        return "国务院国资委"
    if "cppcc.gov.cn" in host:
        return "全国政协"
    if "npc.gov.cn" in host:
        return "全国人大"
    if "gov.cn" in host:
        return "中国政府网"
    return host


@contextlib.contextmanager
def workflow_file_lock(lock_path: Path):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as lock_file:
        lock_file.seek(0)
        lock_file.write(b"0")
        lock_file.flush()
        if locking is None:
            yield
            return
        lock_file.seek(0)
        locking(lock_file.fileno(), LK_LOCK, 1)
        try:
            yield
        finally:
            lock_file.seek(0)
            locking(lock_file.fileno(), LK_UNLCK, 1)


def call_openai_compatible_chat(
    *,
    prompt: str,
    base_url: str,
    api_key: str,
    model: str,
    timeout: int,
) -> str:
    endpoint = base_url.rstrip("/") + "/chat/completions"
    body = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "你是政策检索与报告内容生成助手。严格按用户给定 Markdown 格式输出，不要输出代码围栏。",
            },
            {"role": "user", "content": prompt},
        ],
    }
    data = json.dumps(body, ensure_ascii=True).encode("utf-8")
    request = Request(
        endpoint,
        data=data,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            with urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return payload["choices"][0]["message"]["content"]
        except HTTPError as exc:
            last_error = exc
            if exc.code != 524 or attempt == 2:
                raise RuntimeError(f"内容生成阶段失败：上游大模型接口返回 HTTP {exc.code}") from exc
            time.sleep(2 + attempt * 2)
        except Exception as exc:  # noqa: BLE001 - preserve stage information for the workflow UI.
            last_error = exc
            if attempt == 2:
                raise RuntimeError(f"内容生成阶段失败：{exc}") from exc
            time.sleep(2 + attempt * 2)
    raise RuntimeError(f"内容生成阶段失败：{last_error}")


def normalize_url_for_dedupe(url: str) -> str:
    parsed = urlparse(url.strip())
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", "", ""))


def candidate_url_keys(candidates: list[WebPolicyCandidate]) -> set[str]:
    return {normalize_url_for_dedupe(candidate.url) for candidate in candidates if candidate.url}


def normalize_title_for_dedupe(title: str) -> str:
    text = strip_markdown_emphasis(title)
    text = re.sub(r"[《》〈〉「」『』“”\"'()\[\]（）\s]", "", text)
    text = text.replace("—", "-").replace("－", "-")
    return text.lower()


def policy_row_dedupe_keys(row: CleanPolicyRow | PolicyRow) -> list[tuple[str, str]]:
    title_key = normalize_title_for_dedupe(row.title)
    url_keys = [normalize_url_for_dedupe(url) for url in row.urls if url]
    keys = [(row.tableTitle, f"title:{title_key}")] if title_key else []
    keys.extend((row.tableTitle, f"url:{url_key}") for url_key in url_keys if url_key)
    return keys


def extract_json_array(text: str) -> list[dict[str, Any]]:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", stripped, flags=re.I | re.S).strip()
    start = stripped.find("[")
    end = stripped.rfind("]")
    if start == -1 or end == -1 or end <= start:
        raise RuntimeError("模型批量检索结果不是 JSON 数组")
    return json.loads(stripped[start : end + 1])


def search_result_urls(query: str, timeout: int = 20) -> list[str]:
    encoded_query = quote_plus(query)
    bing_rss_url = "https://www.bing.com/search?format=rss&q=" + encoded_query
    bing_html_url = "https://www.bing.com/search?q=" + encoded_query
    duckduckgo_url = "https://duckduckgo.com/html/?q=" + encoded_query
    search_urls = [bing_rss_url, bing_html_url]
    if POLICY_ENABLE_DUCKDUCKGO:
        search_urls.append(duckduckgo_url)
    if POLICY_SEARCH_PROVIDER == "duckduckgo" and POLICY_ENABLE_DUCKDUCKGO:
        search_urls = [duckduckgo_url, bing_rss_url, bing_html_url]

    urls: list[str] = []
    errors: list[str] = []
    for search_url in search_urls:
        try:
            html_text = fetch_url_text(search_url, timeout=timeout, max_bytes=350000)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{urlparse(search_url).netloc}: {exc}")
            continue
        for match in re.finditer(r"(?is)<link>(?P<url>https?://.*?)</link>", html_text):
            urls.append(canonical_search_url(match.group("url")))
        for match in re.finditer(r"""href=(["'])(?P<url>.*?)(\1)""", html_text, re.I):
            raw_url = html.unescape(match.group("url"))
            if raw_url.startswith(("/ck/a", "/l/")):
                raw_url = "https://www.bing.com" + raw_url if raw_url.startswith("/ck/a") else "https://duckduckgo.com" + raw_url
            if raw_url.startswith(("http://", "https://")):
                urls.append(canonical_search_url(raw_url))
        for match in re.finditer(r"https?://[^\s\"'<>]+", html_text):
            urls.append(canonical_search_url(match.group(0)))

    if not urls and errors:
        raise RuntimeError("搜索引擎请求失败：" + "；".join(errors))

    filtered: list[str] = []
    for url in urls:
        url = html.unescape(url).rstrip(".,;，。；")
        if url.startswith(("http://", "https://")) and is_official_policy_url(url):
            filtered.append(url)
    deduped: list[str] = []
    seen: set[str] = set()
    for url in filtered:
        key = normalize_url_for_dedupe(url)
        if key not in seen:
            seen.add(key)
            deduped.append(url)
    return deduped[:POLICY_SEARCH_RESULTS_PER_QUERY]


def fetch_policy_candidate(table_title: str, url: str, timeout: int = 20) -> WebPolicyCandidate | None:
    try:
        html_text = fetch_url_text(url, timeout=timeout)
    except Exception:
        return None
    plain_text = strip_html_tags(html_text)
    if len(plain_text) < 200:
        return None
    title = extract_page_title(html_text) or extract_page_title(plain_text)
    publish_date = extract_publish_date(plain_text)
    relevance_text = f"{title}\n{plain_text[:3000]}"
    if not any(keyword in relevance_text for keyword in POLICY_RELEVANCE_KEYWORDS):
        return None
    if table_title == "产业政策" and not any(keyword in relevance_text for keyword in ("低空", "无人机", "通用航空", "航空器", "智能制造")):
        return None
    if table_title == "职业教育政策" and not any(keyword in relevance_text for keyword in ("职业教育", "产教融合", "技能人才", "专业", "教育强国")):
        return None
    candidate = WebPolicyCandidate(
        tableTitle=table_title,
        publishDate=publish_date,
        title=f"《{title.strip('《》')}》" if title and not title.startswith("《") else title,
        sourceName=source_name_from_url(url),
        url=url,
        snippet=plain_text[:1800],
    )
    if not candidate.title or not candidate.publishDate:
        return None
    if policy_date_score(candidate.publishDate) < POLICY_RECENT_MIN_SCORE:
        return None
    return candidate


def collect_web_policy_candidates(
    *,
    link_timeout: int,
    progress: Callable[[dict[str, Any]], None] | None,
) -> dict[str, list[WebPolicyCandidate]]:
    grouped: dict[str, list[WebPolicyCandidate]] = {title: [] for title in POLICY_BATCH_TOPICS}
    seen_urls: set[str] = set()
    for table_title, queries in POLICY_WEB_SEARCH_QUERIES.items():
        if progress:
            progress({"step": "web-search", "status": "running", "message": f"脚本联网检索：{table_title}"})
        candidate_urls: list[str] = []
        for url in POLICY_SEED_URLS.get(table_title, []):
            key = normalize_url_for_dedupe(url)
            if key not in seen_urls and is_official_policy_url(url):
                seen_urls.add(key)
                candidate_urls.append(url)
        for query in queries:
            try:
                urls = search_result_urls(query, timeout=link_timeout)
            except Exception as exc:  # noqa: BLE001
                if progress:
                    progress({"step": "web-search", "status": "running", "message": f"搜索失败，继续下一组关键词：{query} / {exc}"})
                continue
            for url in urls:
                key = normalize_url_for_dedupe(url)
                if key not in seen_urls:
                    seen_urls.add(key)
                    candidate_urls.append(url)
            if len(candidate_urls) >= POLICY_WEB_CANDIDATES_PER_CATEGORY:
                break

        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = [
                executor.submit(fetch_policy_candidate, table_title, url, link_timeout)
                for url in candidate_urls[: POLICY_WEB_CANDIDATES_PER_CATEGORY * 2]
            ]
            for future in as_completed(futures):
                candidate = future.result()
                if candidate is not None:
                    grouped[table_title].append(candidate)

        grouped[table_title] = sorted(
            grouped[table_title],
            key=lambda item: policy_date_score(item.publishDate),
            reverse=True,
        )[:POLICY_WEB_CANDIDATES_PER_CATEGORY]
        if progress:
            progress(
                {
                    "step": "web-search",
                    "status": "running",
                    "message": f"{table_title} 脚本检索到 {len(grouped[table_title])} 条 2025 年以来候选政策",
                }
            )
    return grouped


def build_candidate_summary_prompt(table_title: str, candidates: list[WebPolicyCandidate], target_rows: int) -> str:
    payload = [
        {
            "publishDate": candidate.publishDate,
            "title": candidate.title,
            "sourceName": candidate.sourceName,
            "url": candidate.url,
            "snippet": candidate.snippet[:1200],
        }
        for candidate in candidates
    ]
    return f"""下面是脚本已经联网搜索、打开官方网页并清洗出的候选政策。你不能新增链接，不能编造未给出的政策，只能从候选中挑选并摘要。

政策分类：{table_title}
候选政策 JSON：
{json.dumps(payload, ensure_ascii=False, indent=2)}

请按发布时间由近到远选择最多 {target_rows} 条，输出 JSON 数组，不要 Markdown，不要解释：
[
  {{
    "publishDate": "2025年1月1日",
    "title": "《政策完整标题》",
    "summary": "围绕低空经济、无人机应用技术专业人才需求、职业教育或产教融合的中文摘要，80-160字",
    "sourceName": "中国政府网",
    "url": "https://候选中的原始url"
  }}
]

硬性规则：
1. 只能使用候选政策 JSON 中已有的 publishDate、title、sourceName、url。
2. 不要输出 2025 年以前政策。
3. summary 不要包含来源标记或 URL。
4. 如果候选不足，可以少于 {target_rows} 条，不要补旧政策。
"""


def rows_from_summary_items(table_title: str, items: list[dict[str, Any]]) -> list[PolicyRow]:
    rows: list[PolicyRow] = []
    seen: set[str] = set()
    for item in items:
        title = strip_markdown_emphasis(str(item.get("title", "")).strip())
        if title and not title.startswith("《"):
            title = f"《{title.strip('《》')}》"
        url = str(item.get("url", "")).strip()
        summary = str(item.get("summary", "")).strip()
        source_name = str(item.get("sourceName", "")).strip() or source_name_from_url(url)
        publish_date = str(item.get("publishDate", "")).strip()
        if not title or not url.startswith(("http://", "https://")) or not summary:
            continue
        candidate = PolicyRow(
            publishDate=publish_date,
            title=title,
            content=f"{summary}【 来源:{source_name}@地址:{url} 】",
            urls=[url],
            tableTitle=table_title,
        )
        key = "|".join([table_title, normalize_title_for_dedupe(title), normalize_url_for_dedupe(url)])
        if key in seen or not is_recent_policy_row(candidate):
            continue
        seen.add(key)
        rows.append(candidate)
    return rows


def link_check_detail(check: LinkCheck) -> dict[str, Any]:
    detail: dict[str, Any] = {
        "url": check.url,
        "status": "ok" if check.ok else "fail",
    }
    if check.category:
        detail["category"] = check.category
    if check.status is not None:
        detail["http_code"] = check.status
    if check.finalUrl:
        detail["final_url"] = check.finalUrl
    if check.elapsedMs is not None:
        detail["elapsed_ms"] = check.elapsedMs
    if check.reason:
        detail["reason"] = check.reason
    if check.errorMessage:
        detail["error_message"] = check.errorMessage
    return detail


def dropped_row_payload(row: PolicyRow | CleanPolicyRow, drop_reason: str, checks: list[LinkCheck]) -> dict[str, Any]:
    return {
        "row": asdict(row),
        "drop_reason": drop_reason,
        "url_check_details": [link_check_detail(check) for check in checks],
        "checked_at": datetime.now().isoformat(timespec="seconds"),
    }


def hallucinated_url_drop(row: PolicyRow, allowed_url_keys: set[str]) -> dict[str, Any]:
    checks = []
    for url in row.urls:
        url_key = normalize_url_for_dedupe(url)
        checks.append(
            LinkCheck(
                url=url,
                ok=False,
                reason="URL was not present in the verified candidate pool",
                category="hallucinated_url" if url_key not in allowed_url_keys else "",
                errorMessage="LLM returned URL outside candidate pool" if url_key not in allowed_url_keys else "",
            )
        )
    if not checks:
        checks.append(
            LinkCheck(
                url="",
                ok=False,
                reason="missing source url",
                category="hallucinated_url",
                errorMessage="LLM returned row without URL while strict candidate pool was enabled",
            )
        )
    return dropped_row_payload(row, "hallucinated_url", checks)


def split_rows_by_candidate_pool(rows: list[PolicyRow], candidates: list[WebPolicyCandidate]) -> tuple[list[PolicyRow], list[dict[str, Any]]]:
    allowed_url_keys = candidate_url_keys(candidates)
    if not POLICY_LLM_STRICT_URL_POOL or not allowed_url_keys:
        return rows, []
    accepted: list[PolicyRow] = []
    dropped: list[dict[str, Any]] = []
    for row in rows:
        row_url_keys = {normalize_url_for_dedupe(url) for url in row.urls if url}
        if row_url_keys and row_url_keys.issubset(allowed_url_keys):
            accepted.append(row)
        else:
            dropped.append(hallucinated_url_drop(row, allowed_url_keys))
    return accepted, dropped


def heuristic_rows_from_candidates(table_title: str, candidates: list[WebPolicyCandidate], target_rows: int) -> list[PolicyRow]:
    rows: list[PolicyRow] = []
    for candidate in candidates[:target_rows]:
        summary = re.sub(r"\s+", " ", candidate.snippet).strip()
        summary = summary[:180]
        rows.append(
            PolicyRow(
                publishDate=candidate.publishDate,
                title=candidate.title,
                content=f"{summary}【 来源:{candidate.sourceName}@地址:{candidate.url} 】",
                urls=[candidate.url],
                tableTitle=table_title,
            )
        )
    return rows


def call_script_web_policy_generation(
    *,
    base_url: str,
    api_key: str,
    model: str,
    llm_timeout: int,
    link_timeout: int,
    progress: Callable[[dict[str, Any]], None] | None,
) -> GenerationResult:
    grouped_candidates = collect_web_policy_candidates(link_timeout=link_timeout, progress=progress)
    grouped_rows: dict[str, list[PolicyRow]] = {table_title: [] for table_title in POLICY_BATCH_TOPICS}
    dropped_rows: list[dict[str, Any]] = []
    for table_title, candidates in grouped_candidates.items():
        if not candidates:
            continue
        if progress:
            progress({"step": "summarize", "status": "running", "message": f"大模型摘要脚本检索结果：{table_title}"})
        try:
            content = call_openai_compatible_chat(
                prompt=build_candidate_summary_prompt(table_title, candidates, POLICY_DISPLAY_ROWS_PER_CATEGORY_LIMIT),
                base_url=base_url,
                api_key=api_key,
                model=model,
                timeout=llm_timeout,
            )
            rows = rows_from_summary_items(table_title, extract_json_array(content))
        except Exception as exc:  # noqa: BLE001
            if progress:
                progress({"step": "summarize", "status": "running", "message": f"{table_title} 摘要失败，使用脚本摘要兜底：{exc}"})
            rows = heuristic_rows_from_candidates(table_title, candidates, POLICY_DISPLAY_ROWS_PER_CATEGORY_LIMIT)
        rows, hallucinated_rows = split_rows_by_candidate_pool(rows, candidates)
        if hallucinated_rows and progress:
            progress(
                {
                    "step": "summarize",
                    "status": "running",
                    "message": f"{table_title} 拦截 {len(hallucinated_rows)} 条候选池外 URL",
                }
            )
        dropped_rows.extend(hallucinated_rows)
        grouped_rows[table_title] = rows

    if not any(grouped_rows.values()):
        raise RuntimeError(f"脚本联网检索未获得 {POLICY_RECENT_YEAR_MIN} 年以来的官方政策链接")

    lines: list[str] = []
    for table_title, rows in grouped_rows.items():
        lines.append(f"**《{table_title}》**")
        lines.append("")
        lines.append("| 发布时间 | 政策名称 | 主要内容 |")
        lines.append("| :--- | :--- | :--- |")
        for row in sorted(rows, key=lambda item: policy_date_score(item.publishDate), reverse=True):
            lines.append(f"| {row.publishDate} | {row.title} | {row.content} |")
        lines.append("")
    return GenerationResult(markdown="\n".join(lines), droppedRows=dropped_rows)


def build_batch_prompt(topic: str, batch_index: int, target_rows: int, seen_titles: list[str], seen_urls: list[str]) -> str:
    seen_hint = ""
    today = datetime.now().strftime("%Y年%m月%d日")
    if seen_titles or seen_urls:
        seen_hint = (
            "\n已使用过的政策名称和链接如下，本批禁止重复：\n"
            + "\n".join(f"- {item}" for item in (seen_titles[-12:] + seen_urls[-12:]))
        )
    return f"""你必须使用大模型联网搜索能力，搜索并打开网页核验后输出结果。当前日期：{today}。

主题：{topic}
批次：{batch_index}
数量：恰好 {target_rows} 条。
{seen_hint}

只输出 JSON 数组，不要解释，不要 Markdown，不要代码围栏。
JSON schema：
[
  {{
    "publishDate": "2026年2月2日",
    "title": "《政策完整标题》",
    "summary": "中文归纳内容",
    "sourceName": "中国政府网",
    "url": "https://完整具体正文链接"
  }}
]

硬性规则：
1. 必须联网检索 2025年1月1日 至 {today} 之间发布、印发或公开的最新政策，按发布时间由近到远挑选。
2. 如果找不到 2025 年以来的可访问政策，返回空数组 []，禁止用 2024 年及更早政策补数。
3. 必须是国务院、国办、中央部委、全国人大或国家级公开文本，排除地市、区县和普通媒体稿。
4. title 只写完整题名，并用《》括起。
5. summary 不要包含来源标记或 URL。
6. url 必须是你本轮网络搜索后打开核验过的最新官方具体正文页，不要根域名，不要列表页，不要搜索结果页。
7. 如果页面打不开、不是正文页、没有明确发布时间或时间早于 2025年1月1日，不要写入，换一条。
8. publishDate 必须尽量精确到日，summary 要说明该政策与无人机应用技术专业人才需求或低空经济/职业教育的关系。
"""


def build_strict_batch_prompt(
    table_title: str,
    topic: str,
    batch_index: int,
    target_rows: int,
    candidates: list[WebPolicyCandidate],
) -> str:
    payload = [
        {
            "publishDate": candidate.publishDate,
            "title": candidate.title,
            "sourceName": candidate.sourceName,
            "url": candidate.url,
            "snippet": candidate.snippet[:1200],
        }
        for candidate in candidates
    ]
    today = datetime.now().strftime("%Y年%m月%d日")
    return f"""以下是已验证存在的候选 URL 列表，脚本已打开网页并抽取正文摘要。请只从该列表中挑选适合的政策条目，严禁生成列表外的 URL。如果候选不足，允许返回空数组。当前日期：{today}。

政策分类：{table_title}
主题：{topic}
批次：{batch_index}
候选政策 JSON：
{json.dumps(payload, ensure_ascii=False, indent=2)}

只输出 JSON 数组，不要解释，不要 Markdown，不要代码围栏。最多输出 {target_rows} 条：
[
  {{
    "publishDate": "候选政策 JSON 中的 publishDate",
    "title": "候选政策 JSON 中的 title",
    "summary": "围绕低空经济、无人机应用技术专业人才需求、职业教育或产教融合的中文摘要，80-160字",
    "sourceName": "候选政策 JSON 中的 sourceName",
    "url": "候选政策 JSON 中的 url"
  }}
]

硬性规则：
1. url 必须逐字复制候选政策 JSON 中已有 URL，禁止改写、补全、猜测或生成列表外 URL。
2. publishDate、title、sourceName 必须来自同一个候选对象。
3. 不要输出 2025 年以前政策。
4. 如果没有足够相关候选，可以少于 {target_rows} 条或返回 []，不要补造政策。
"""


def call_batched_policy_generation(
    *,
    base_url: str,
    api_key: str,
    model: str,
    timeout: int,
    progress: Callable[[dict[str, Any]], None] | None,
) -> GenerationResult:
    batches: list[tuple[str, str, int, int]] = [
        (table_title, topic, batch_index, POLICY_BATCH_TARGET_ROWS)
        for table_title, topic in POLICY_BATCH_TOPICS.items()
        for batch_index in range(1, POLICY_BATCHES_PER_CATEGORY + 1)
    ]
    grouped_rows: dict[str, list[PolicyRow]] = {table_title: [] for table_title in POLICY_BATCH_TOPICS}
    strict_candidates: dict[str, list[WebPolicyCandidate]] = {}
    if POLICY_LLM_STRICT_URL_POOL:
        strict_candidates = collect_web_policy_candidates(link_timeout=timeout, progress=progress)
        batches = [
            (table_title, topic, batch_index, min(POLICY_BATCH_TARGET_ROWS, len(strict_candidates.get(table_title, []))))
            for table_title, topic, batch_index, _target_rows in batches
            if strict_candidates.get(table_title)
        ]
    seen_titles: set[str] = set()
    seen_urls: set[str] = set()
    dropped_rows: list[dict[str, Any]] = []
    def run_batch(batch: tuple[str, str, int, int]) -> tuple[str, int, list[dict[str, Any]], str | None]:
        table_title, topic, batch_index, target_rows = batch
        if progress:
            progress(
                {
                    "step": "generate",
                    "status": "running",
                    "message": f"大模型联网搜索：{table_title} 第 {batch_index} 批",
                }
            )
        try:
            prompt = build_batch_prompt(topic, batch_index, target_rows, [], [])
            if POLICY_LLM_STRICT_URL_POOL:
                prompt = build_strict_batch_prompt(
                    table_title,
                    topic,
                    batch_index,
                    target_rows,
                    strict_candidates.get(table_title, []),
                )
            content = call_openai_compatible_chat(
                prompt=prompt,
                base_url=base_url,
                api_key=api_key,
                model=model,
                timeout=timeout,
            )
            return table_title, batch_index, extract_json_array(content), None
        except Exception as exc:  # noqa: BLE001 - keep successful batches instead of failing the workflow.
            return table_title, batch_index, [], str(exc)

    batch_results: list[tuple[str, int, list[dict[str, Any]], str | None]] = []
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = [executor.submit(run_batch, batch) for batch in batches]
        for future in as_completed(futures):
            table_title, batch_index, items, error = future.result()
            batch_results.append((table_title, batch_index, items, error))
            if error:
                if progress:
                    progress(
                        {
                            "step": "generate",
                            "status": "running",
                            "message": f"{table_title} 第 {batch_index} 批失败，继续使用其他批次：{error}",
                        }
                    )
            elif progress:
                progress(
                    {
                        "step": "generate",
                        "status": "running",
                        "message": f"{table_title} 第 {batch_index} 批完成，返回 {len(items)} 条候选",
                    }
                )

    for table_title, batch_index, items, error in sorted(batch_results, key=lambda item: (item[0], item[1])):
        if error:
            if progress:
                progress(
                    {
                        "step": "generate",
                        "status": "running",
                        "message": f"{table_title} 第 {batch_index} 批已跳过",
                    }
                )
            continue
        for item in items:
            title = strip_markdown_emphasis(str(item.get("title", "")).strip())
            if title and not title.startswith("《"):
                title = f"《{title.strip('《》')}》"
            url = str(item.get("url", "")).strip()
            summary = str(item.get("summary", "")).strip()
            source_name = str(item.get("sourceName", "")).strip() or "政策来源"
            publish_date = str(item.get("publishDate", "")).strip()
            if not title or not url.startswith(("http://", "https://")) or not summary:
                continue
            candidate = PolicyRow(
                publishDate=publish_date,
                title=title,
                content=f"{summary}【 来源:{source_name}@地址:{url} 】",
                urls=[url],
                tableTitle=table_title,
            )
            if not is_recent_policy_row(candidate):
                if progress:
                    progress(
                        {
                            "step": "generate",
                            "status": "running",
                            "message": f"已过滤旧政策：{publish_date} {title}",
                        }
                    )
                continue
            if POLICY_LLM_STRICT_URL_POOL:
                allowed_url_keys = candidate_url_keys(strict_candidates.get(table_title, []))
                if normalize_url_for_dedupe(url) not in allowed_url_keys:
                    dropped_rows.append(hallucinated_url_drop(candidate, allowed_url_keys))
                    if progress:
                        progress(
                            {
                                "step": "generate",
                                "status": "running",
                                "message": f"已拦截候选池外 URL：{title}",
                            }
                        )
                    continue
            title_key = normalize_title_for_dedupe(title)
            url_key = normalize_url_for_dedupe(url)
            if title_key in seen_titles or url_key in seen_urls:
                dropped_rows.append(
                    dropped_row_payload(
                        candidate,
                        "duplicate",
                        [
                            LinkCheck(
                                url=url,
                                ok=False,
                                reason="duplicate policy title or URL in current generation round",
                                category="duplicate",
                                errorMessage="duplicate policy title or URL in current generation round",
                            )
                        ],
                    )
                )
                continue
            seen_titles.add(title_key)
            seen_urls.add(url_key)
            grouped_rows[table_title].append(candidate)

    if not any(grouped_rows.values()):
        raise RuntimeError(f"内容生成阶段失败：未获得 {POLICY_RECENT_YEAR_MIN} 年以来的可访问政策，请确认模型服务具备联网搜索能力")

    lines: list[str] = []
    for table_title, rows in grouped_rows.items():
        lines.append(f"**《{table_title}》**")
        lines.append("")
        lines.append("| 发布时间 | 政策名称 | 主要内容 |")
        lines.append("| :--- | :--- | :--- |")
        for row in rows:
            lines.append(f"| {row.publishDate} | {row.title} | {row.content} |")
        lines.append("")
    return GenerationResult(markdown="\n".join(lines), droppedRows=dropped_rows)


def split_markdown_row(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [part.strip() for part in text.split("|")]


def is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)


def normalize_heading(line: str) -> str | None:
    text = line.strip()
    if not text or "|" in text:
        return None
    text = text.lstrip("#").strip()
    text = re.sub(r"^(\*\*|__)+|(\*\*|__)+$", "", text).strip()
    text = text.strip("《》「」『』【】[]（）() ")
    text = text.rstrip("》」』】)） ")
    if not text:
        return None
    if len(text) > 40:
        return None
    return text


def strip_markdown_emphasis(text: str) -> str:
    return re.sub(r"^(\*\*|__)+|(\*\*|__)+$", "", text.strip()).strip()


def parse_policy_tables(markdown: str) -> list[PolicyRow]:
    rows: list[PolicyRow] = []
    current_title = "政策表"
    lines = markdown.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        heading = normalize_heading(line)
        if heading and "|" not in line:
            current_title = heading
            i += 1
            continue

        cells = split_markdown_row(line) if "|" in line else []
        if cells == ["发布时间", "政策名称", "主要内容"] and i + 1 < len(lines):
            separator = split_markdown_row(lines[i + 1])
            if not is_separator_row(separator):
                i += 1
                continue
            i += 2
            while i < len(lines):
                row_line = lines[i].strip()
                if not row_line or "|" not in row_line:
                    break
                row_cells = split_markdown_row(row_line)
                if len(row_cells) < 3 or is_separator_row(row_cells):
                    i += 1
                    continue
                publish_date, title, content = row_cells[:3]
                urls = [match.group("url").rstrip("。；;，,") for match in SOURCE_RE.finditer(content)]
                rows.append(
                    PolicyRow(
                        publishDate=publish_date,
                        title=strip_markdown_emphasis(title),
                        content=content,
                        urls=urls,
                        tableTitle=current_title,
                    )
                )
                i += 1
            continue
        i += 1
    return rows


def has_deep_path(url: str, min_parts: int = 2) -> bool:
    parsed = urlparse(url)
    parts = [part for part in parsed.path.split("/") if part]
    return len(parts) >= min_parts


def check_link(url: str, timeout: int, retries: int) -> LinkCheck:
    if not has_deep_path(url):
        return LinkCheck(
            url=url,
            ok=False,
            reason="URL path has fewer than two levels",
            category="path_too_shallow",
            errorMessage="URL path has fewer than two levels",
        )

    last_error = ""
    last_category = "request_error"
    for attempt in range(retries + 1):
        try:
            return request_link_once(url, timeout=timeout)
        except HTTPError as exc:
            return LinkCheck(
                url=url,
                ok=False,
                status=exc.code,
                reason=f"HTTP {exc.code}",
                category=link_failure_category(status=exc.code),
                errorMessage=f"HTTP {exc.code} {exc.reason}",
            )
        except Exception as exc:  # noqa: BLE001 - audit reason should capture any network failure.
            last_error = str(exc)
            last_category = exception_failure_category(exc)
            if "CERTIFICATE_VERIFY_FAILED" in last_error:
                try:
                    return request_link_once(url, timeout=timeout, insecure_ssl=True)
                except Exception as insecure_exc:  # noqa: BLE001
                    last_error = str(insecure_exc)
                    last_category = exception_failure_category(insecure_exc)
            if attempt < retries:
                time.sleep(0.8 * (attempt + 1))
    return LinkCheck(
        url=url,
        ok=False,
        reason=last_error or "request failed",
        category=last_category,
        errorMessage=last_error or "request failed",
    )


def link_failure_category(status: int | None = None, reason: str = "") -> str:
    if status == 404:
        return "http_404"
    if status == 403:
        return "http_403"
    if status is not None and status >= 500:
        return "http_5xx"
    if status is not None and status >= 400:
        return "http_4xx"
    reason_text = reason.lower()
    if "too short" in reason_text:
        return "content_too_short"
    if "dead-page" in reason_text or "404" in reason_text or "not found" in reason_text:
        return "content_404_text"
    if "ssl" in reason_text or "certificate" in reason_text:
        return "ssl_error"
    if "timed out" in reason_text or "timeout" in reason_text:
        return "timeout"
    return "request_error"


def exception_failure_category(exc: Exception) -> str:
    if isinstance(exc, TimeoutError | socket.timeout):
        return "timeout"
    if isinstance(exc, ssl.SSLError):
        return "ssl_error"
    reason = getattr(exc, "reason", None)
    if isinstance(reason, TimeoutError | socket.timeout):
        return "timeout"
    if isinstance(reason, ssl.SSLError):
        return "ssl_error"
    return link_failure_category(reason=str(exc))


def request_link_once(url: str, timeout: int, insecure_ssl: bool = False) -> LinkCheck:
    started = time.perf_counter()
    request = Request(
        url,
        method="GET",
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
            )
        },
    )
    context = ssl._create_unverified_context() if insecure_ssl else None
    with urlopen(request, timeout=timeout, context=context) as response:
        status = response.getcode()
        final_url = response.geturl()
        chunk = response.read(12000)
        text = chunk.decode("utf-8", errors="ignore")
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    if status >= 400:
        return LinkCheck(
            url=url,
            ok=False,
            status=status,
            finalUrl=final_url,
            reason=f"HTTP {status}",
            category=link_failure_category(status=status),
            elapsedMs=elapsed_ms,
            errorMessage=f"HTTP {status}",
        )
    if re.search(r"(404|页面不存在|访问出错|Not Found|无权访问|Forbidden)", text, re.I):
        return LinkCheck(
            url=url,
            ok=False,
            status=status,
            finalUrl=final_url,
            reason="dead-page text detected",
            category="content_404_text",
            elapsedMs=elapsed_ms,
            errorMessage="dead-page text detected",
        )
    if len(text.strip()) < 80:
        return LinkCheck(
            url=url,
            ok=False,
            status=status,
            finalUrl=final_url,
            reason="page content too short",
            category="content_too_short",
            elapsedMs=elapsed_ms,
            errorMessage="page content too short",
        )
    reason = "SSL verification bypassed after local certificate failure" if insecure_ssl else ""
    return LinkCheck(url=url, ok=True, status=status, finalUrl=final_url, reason=reason, elapsedMs=elapsed_ms)


def clean_dead_links(rows: list[PolicyRow], timeout: int, retries: int) -> tuple[list[CleanPolicyRow], list[dict[str, Any]]]:
    kept: list[CleanPolicyRow] = []
    dropped: list[dict[str, Any]] = []
    for row in rows:
        checks = [check_link(url, timeout=timeout, retries=retries) for url in row.urls]
        if row.urls and all(check.ok for check in checks):
            kept.append(
                CleanPolicyRow(
                    publishDate=row.publishDate,
                    title=row.title,
                    content=row.content,
                    urls=row.urls,
                    tableTitle=row.tableTitle,
                    linkChecks=checks,
                )
            )
        else:
            if not row.urls:
                checks = [
                    LinkCheck(
                        url="",
                        ok=False,
                        reason="missing source url",
                        category="missing_url",
                        errorMessage="missing source url",
                    )
                ]
            dropped.append(dropped_row_payload(row, "all_urls_failed", checks))
    return kept, dropped


def personal_opinion_drop(row: PolicyRow, source: str, reason: str) -> dict[str, Any]:
    checks = [
        LinkCheck(
            url=url,
            ok=False,
            reason=reason,
            category="personal_opinion",
            errorMessage=f"FILTERED_PERSONAL_OPINION source={source or 'unknown'}",
        )
        for url in row.urls
    ]
    if not checks:
        checks.append(
            LinkCheck(
                url="",
                ok=False,
                reason=reason,
                category="personal_opinion",
                errorMessage=f"FILTERED_PERSONAL_OPINION source={source or 'unknown'}",
            )
        )
    return dropped_row_payload(row, "personal_opinion", checks)


def append_personal_filter_log(output_dir: Path, row: PolicyRow, reason: str) -> None:
    log_path = output_dir / "scheduled_policy_workflow.log"
    safe_title = (row.title or "").replace('"', r'\"')
    safe_reason = reason.replace('"', r'\"')
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(f'{datetime.now().strftime("%Y-%m-%d %H:%M:%S")} FILTERED_PERSONAL_OPINION: title="{safe_title}" reason="{safe_reason}"\n')


def filter_national_policy_rows(rows: list[PolicyRow], output_dir: Path) -> tuple[list[PolicyRow], list[dict[str, Any]]]:
    kept: list[PolicyRow] = []
    dropped: list[dict[str, Any]] = []
    for row in rows:
        source = source_from_policy_row(row)
        reason = national_policy_filter_reason(row.title, source)
        if reason:
            append_personal_filter_log(output_dir, row, reason)
            dropped.append(personal_opinion_drop(row, source, reason))
        else:
            kept.append(row)
    return kept, dropped


def is_clean_national_policy_row(row: CleanPolicyRow) -> bool:
    return not national_policy_filter_reason(row.title, source_from_policy_row(row))


def drop_reason_counts(dropped_rows: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for dropped in dropped_rows:
        reason = str(dropped.get("drop_reason") or "unknown")
        details = dropped.get("url_check_details")
        if reason == "all_urls_failed" and isinstance(details, list):
            fail_categories = [
                str(detail.get("category"))
                for detail in details
                if isinstance(detail, dict) and detail.get("status") == "fail" and detail.get("category")
            ]
            if fail_categories:
                reason = fail_categories[0]
        counts[reason] = counts.get(reason, 0) + 1
    return counts


def format_drop_stats(total: int, kept: int, dropped_rows: list[dict[str, Any]]) -> str:
    counts = drop_reason_counts(dropped_rows)
    reasons = ", ".join(f"{key}:{counts[key]}" for key in sorted(counts))
    return f"DROP_STATS: total={total} kept={kept} dropped={len(dropped_rows)} reasons={{{reasons}}}"


def append_drop_stats_log(output_dir: Path, total: int, kept: int, dropped_rows: list[dict[str, Any]]) -> str:
    line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {format_drop_stats(total, kept, dropped_rows)}"
    log_path = output_dir / "scheduled_policy_workflow.log"
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    return line


def group_tables(rows: list[CleanPolicyRow]) -> list[dict[str, Any]]:
    groups: dict[str, list[CleanPolicyRow]] = {}
    for row in rows:
        groups.setdefault(row.tableTitle, []).append(row)
    return [
        {
            "title": title,
            "rows": [
                {
                    "publishDate": row.publishDate,
                    "title": row.title,
                    "content": row.content,
                    "urls": row.urls,
                }
                for row in sorted(group_rows, key=lambda item: policy_date_score(item.publishDate), reverse=True)
            ],
        }
        for title, group_rows in groups.items()
    ]


def rows_from_store_payload(payload: dict[str, Any]) -> list[CleanPolicyRow]:
    rows: list[CleanPolicyRow] = []
    for table in payload.get("storePolicyTables") or payload.get("policyTables", []):
        for row in table.get("rows", []):
            content = str(row.get("content", ""))
            row_urls = row.get("urls")
            urls = [str(url) for url in row_urls] if isinstance(row_urls, list) else []
            if not urls:
                urls = [match.group("url").rstrip("。；;，,") for match in SOURCE_RE.finditer(content)]
            rows.append(
                CleanPolicyRow(
                    publishDate=str(row.get("publishDate", "")),
                    title=str(row.get("title", "")),
                    content=content,
                    urls=urls,
                    tableTitle=str(table.get("title", "政策表")),
                    linkChecks=[],
                )
            )
    return rows


def add_or_replace_policy_row(rows: list[CleanPolicyRow], candidate: CleanPolicyRow) -> None:
    candidate_keys = set(policy_row_dedupe_keys(candidate))
    if not candidate_keys:
        return
    matched_indexes = [
        index for index, row in enumerate(rows) if not candidate_keys.isdisjoint(policy_row_dedupe_keys(row))
    ]
    if not matched_indexes:
        rows.append(candidate)
        return

    candidates = [candidate, *(rows[index] for index in matched_indexes)]
    keeper = max(candidates, key=lambda row: policy_date_score(row.publishDate))
    for index in reversed(matched_indexes):
        del rows[index]
    rows.append(keeper)


def latest_rows_per_category(rows: list[CleanPolicyRow], per_category_limit: int) -> list[CleanPolicyRow]:
    limited_rows: list[CleanPolicyRow] = []
    rows = [row for row in rows if is_recent_policy_row(row)]
    categories = sorted({row.tableTitle for row in rows})
    for category in categories:
        category_rows = [row for row in rows if row.tableTitle == category]
        limited_rows.extend(
            sorted(category_rows, key=lambda item: policy_date_score(item.publishDate), reverse=True)[:per_category_limit]
        )
    return limited_rows


def merge_policy_store(
    store_path: Path,
    clean_rows: list[CleanPolicyRow],
    new_rows_per_category_limit: int = POLICY_NEW_ROWS_PER_CATEGORY_LIMIT,
    per_category_limit: int = POLICY_STORE_ROWS_PER_CATEGORY_LIMIT,
) -> list[CleanPolicyRow]:
    existing_rows: list[CleanPolicyRow] = []
    if store_path.exists():
        existing_rows = rows_from_store_payload(json.loads(read_text(store_path)))
    existing_rows = [row for row in existing_rows if is_recent_policy_row(row) and is_clean_national_policy_row(row)]
    clean_rows = [row for row in clean_rows if is_recent_policy_row(row) and is_clean_national_policy_row(row)]

    merged_rows: list[CleanPolicyRow] = []
    limited_clean_rows = latest_rows_per_category(clean_rows, per_category_limit=new_rows_per_category_limit)
    for row in existing_rows + limited_clean_rows:
        add_or_replace_policy_row(merged_rows, row)

    limited_rows = latest_rows_per_category(merged_rows, per_category_limit=per_category_limit)
    payload = build_macro_background_payload(limited_rows, display_limit=POLICY_DISPLAY_ROWS_PER_CATEGORY_LIMIT)
    payload["storePolicyTables"] = group_tables(limited_rows)
    payload["storePolicyCount"] = len(limited_rows)
    payload["storeUpdatedAt"] = datetime.now().isoformat(timespec="seconds")
    store_path.parent.mkdir(parents=True, exist_ok=True)
    store_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return limited_rows


def build_report_sections(clean_rows: list[CleanPolicyRow]) -> list[dict[str, Any]]:
    return []


def build_macro_background_paragraphs(clean_rows: list[CleanPolicyRow]) -> list[str]:
    return []


def js_literal(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=4)


def write_ts_module(path: Path, clean_rows: list[CleanPolicyRow]) -> None:
    display_rows = limit_rows_per_category(clean_rows, display_limit=POLICY_DISPLAY_ROWS_PER_CATEGORY_LIMIT)
    sections = build_report_sections(display_rows)
    macro_paragraphs = build_macro_background_paragraphs(display_rows)
    macro_tables = group_tables(display_rows)
    policy_count = len(display_rows)
    basic_info = [
        {"label": "报告类型", "value": "人才需求调研报告"},
        {"label": "专业方向", "value": "无人机应用技术"},
        {"label": "生成状态", "value": "生成完成"},
        {"label": "有效政策", "value": f"{policy_count} 条"},
        {"label": "报告用途", "value": "专业建设与人才培养方案优化"},
    ]
    content = f"""export interface GeneratedBasicInfoItem {{
    label: string;
    value: string;
}}

export interface GeneratedPolicyRow {{
    publishDate: string;
    title: string;
    content: string;
    urls: string[];
}}

export interface GeneratedPolicyTable {{
    title: string;
    rows: GeneratedPolicyRow[];
}}

export interface GeneratedReportNode {{
    id: string;
    title: string;
    level: number;
    paragraphs?: string[];
    policyTables?: GeneratedPolicyTable[];
    children: GeneratedReportNode[];
}}

export const generatedBasicInfoItems: GeneratedBasicInfoItem[] = {js_literal(basic_info)};

export const generatedReportSections: GeneratedReportNode[] = {js_literal(sections)};

export const generatedMacroBackgroundParagraphs: string[] = {js_literal(macro_paragraphs)};

export const generatedMacroBackgroundPolicyTables: GeneratedPolicyTable[] = {js_literal(macro_tables)};
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def limit_rows_per_category(rows: list[CleanPolicyRow], display_limit: int) -> list[CleanPolicyRow]:
    limited: list[CleanPolicyRow] = []
    rows = [row for row in rows if is_recent_policy_row(row) and is_clean_national_policy_row(row)]
    for category in sorted({row.tableTitle for row in rows}):
        category_rows = [row for row in rows if row.tableTitle == category]
        limited.extend(sorted(category_rows, key=lambda item: policy_date_score(item.publishDate), reverse=True)[:display_limit])
    return limited


def build_macro_background_payload(clean_rows: list[CleanPolicyRow], display_limit: int = 10) -> dict[str, Any]:
    display_rows = limit_rows_per_category(clean_rows, display_limit=display_limit)
    return {
        "paragraphs": build_macro_background_paragraphs(display_rows),
        "policyTables": group_tables(display_rows),
        "policyCount": len(display_rows),
        "storePolicyCount": len(clean_rows),
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
    }


def run_policy_generation(
    *,
    prompt_path: Path,
    base_url: str,
    api_key: str,
    model: str,
    output_dir: Path,
    llm_timeout: int,
    link_timeout: int,
    retries: int,
    raw_markdown: str | None = None,
    progress: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    store_path = output_dir / DEFAULT_POLICY_STORE.name
    generation_dropped_rows: list[dict[str, Any]] = []

    if raw_markdown is None:
        if progress:
            progress({"step": "generate", "status": "running", "message": "正在进行政策联网检索与内容生成"})
        force_batched = os.getenv("POLICY_FORCE_BATCHED_LLM", "1") != "0" or not str(prompt_path).strip()
        if POLICY_LLM_STRICT_URL_POOL and POLICY_USE_SCRIPT_WEB_SEARCH:
            generation_result = call_script_web_policy_generation(
                base_url=base_url,
                api_key=api_key,
                model=model,
                llm_timeout=llm_timeout,
                link_timeout=link_timeout,
                progress=progress,
            )
            raw_markdown = generation_result.markdown
            generation_dropped_rows.extend(generation_result.droppedRows)
        elif force_batched:
            generation_result = call_batched_policy_generation(
                base_url=base_url,
                api_key=api_key,
                model=model,
                timeout=llm_timeout,
                progress=progress,
            )
            raw_markdown = generation_result.markdown
            generation_dropped_rows.extend(generation_result.droppedRows)
        else:
            prompt = read_text(prompt_path)
            try:
                raw_markdown = call_openai_compatible_chat(
                    prompt=prompt,
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    timeout=llm_timeout,
                )
            except RuntimeError as exc:
                if progress:
                    progress(
                        {
                            "step": "generate",
                            "status": "running",
                            "message": f"完整检索超时，切换为小批量联网搜索：{exc}",
                        }
                    )
                generation_result = call_batched_policy_generation(
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    timeout=llm_timeout,
                    progress=progress,
                )
                raw_markdown = generation_result.markdown
                generation_dropped_rows.extend(generation_result.droppedRows)
        if progress:
            progress({"step": "generate", "status": "done", "message": "内容生成完成，开始解析政策数据"})
    elif progress:
        progress({"step": "generate", "status": "done", "message": "已读取现有模型输出，进入解析阶段"})

    raw_path = output_dir / f"raw_policy_output_{timestamp}.md"
    raw_path.write_text(raw_markdown, encoding="utf-8")

    parsed_rows = parse_policy_tables(raw_markdown)
    if not parsed_rows:
        raise RuntimeError("No policy table rows parsed from model output.")
    total_parsed_rows = len(parsed_rows)

    parsed_rows, personal_opinion_dropped_rows = filter_national_policy_rows(parsed_rows, output_dir)
    if progress:
        progress({"step": "clean", "status": "running", "message": f"已解析并过滤后保留 {len(parsed_rows)} 条政策，正在进行死链清洗"})
    clean_rows, dropped_rows = clean_dead_links(parsed_rows, timeout=link_timeout, retries=retries)
    if personal_opinion_dropped_rows:
        dropped_rows = personal_opinion_dropped_rows + dropped_rows
    if generation_dropped_rows:
        dropped_rows = generation_dropped_rows + dropped_rows
    stale_rows = [row for row in clean_rows if not is_recent_policy_row(row)]
    if stale_rows:
        dropped_rows.extend(
            dropped_row_payload(
                row,
                "date_too_old",
                [
                    LinkCheck(
                        url=url,
                        ok=False,
                        status=check.status,
                        finalUrl=check.finalUrl,
                        reason=f"policy publishDate is older than {POLICY_RECENT_YEAR_MIN}-01-01",
                        category="date_too_old",
                        elapsedMs=check.elapsedMs,
                        errorMessage=f"policy publishDate is older than {POLICY_RECENT_YEAR_MIN}-01-01",
                    )
                    for url, check in zip(row.urls, row.linkChecks, strict=False)
                ],
            )
            for row in stale_rows
        )
        clean_rows = [row for row in clean_rows if is_recent_policy_row(row)]
    if not clean_rows:
        raise RuntimeError(f"未获得 {POLICY_RECENT_YEAR_MIN} 年以来且链接可访问的政策，请确认模型服务具备联网搜索能力")
    if progress:
        progress(
            {
                "step": "clean",
                "status": "done",
                "message": f"死链与时效清洗完成，保留 {len(clean_rows)} 条，剔除 {len(dropped_rows)} 条",
                "keptRows": len(clean_rows),
                "droppedRows": len(dropped_rows),
            }
        )
    clean_json_path = output_dir / f"clean_policy_rows_{timestamp}.json"
    dropped_json_path = output_dir / f"dropped_policy_rows_{timestamp}.json"
    clean_md_path = output_dir / f"clean_policy_tables_{timestamp}.md"

    clean_json_path.write_text(
        json.dumps([asdict(row) for row in clean_rows], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    dropped_json_path.write_text(json.dumps(dropped_rows, ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown(clean_md_path, clean_rows)
    drop_stats_line = append_drop_stats_log(output_dir, total_parsed_rows + len(generation_dropped_rows), len(clean_rows), dropped_rows)

    if progress:
        progress({"step": "layout", "status": "running", "message": "正在按报告正文结构整理排版数据"})
    with workflow_file_lock(output_dir / DEFAULT_WORKFLOW_LOCK.name):
        stored_rows = merge_policy_store(store_path, clean_rows)
    payload = build_macro_background_payload(stored_rows, display_limit=POLICY_DISPLAY_ROWS_PER_CATEGORY_LIMIT)
    payload["audit"] = {
        "parsedRows": total_parsed_rows,
        "keptRows": len(clean_rows),
        "droppedRows": len(dropped_rows),
        "storedRows": len(stored_rows),
        "storePath": str(store_path),
        "rawMarkdown": str(raw_path),
        "cleanJson": str(clean_json_path),
        "droppedJson": str(dropped_json_path),
        "cleanMarkdown": str(clean_md_path),
        "dropStats": drop_stats_line,
    }
    if progress:
        progress({"step": "layout", "status": "done", "message": "排版数据整理完成，准备呈现到页面"})
    return payload


def write_markdown(path: Path, rows: list[CleanPolicyRow]) -> None:
    tables = group_tables(rows)
    lines: list[str] = []
    for table in tables:
        lines.append(f"## {table['title']}")
        lines.append("")
        lines.append("| 发布时间 | 政策名称 | 主要内容 |")
        lines.append("| :--- | :--- | :--- |")
        for row in table["rows"]:
            lines.append(f"| {row['publishDate']} | {row['title']} | {row['content']} |")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate policy content for the talent demand report page.")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT_PATH, help="Markdown prompt path.")
    parser.add_argument("--base-url", default=os.getenv("POLICY_LLM_BASE_URL", DEFAULT_BASE_URL))
    parser.add_argument("--model", default=os.getenv("POLICY_LLM_MODEL", DEFAULT_MODEL))
    parser.add_argument("--api-key-env", default="POLICY_LLM_API_KEY")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--ts-output", default=str(DEFAULT_TS_OUTPUT))
    parser.add_argument("--llm-timeout", type=int, default=180)
    parser.add_argument("--link-timeout", type=int, default=12)
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--skip-llm", action="store_true", help="Reuse --raw-markdown instead of calling the model.")
    parser.add_argument("--raw-markdown", help="Existing model output markdown path.")
    args = parser.parse_args()

    prompt_path = Path(args.prompt)
    output_dir = Path(args.output_dir)
    ts_output = Path(args.ts_output)
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if args.skip_llm:
        if not args.raw_markdown:
            raise SystemExit("--skip-llm requires --raw-markdown")
        raw_markdown = read_text(Path(args.raw_markdown))
    else:
        api_key = os.getenv(args.api_key_env)
        if not api_key:
            raise SystemExit(f"Missing API key. Set environment variable {args.api_key_env}.")
        raw_markdown = None

    payload = run_policy_generation(
        prompt_path=prompt_path,
        base_url=args.base_url,
        api_key=os.getenv(args.api_key_env, ""),
        model=args.model,
        output_dir=output_dir,
        llm_timeout=args.llm_timeout,
        link_timeout=args.link_timeout,
        retries=args.retries,
        raw_markdown=raw_markdown,
    )
    payload_rows = [
        CleanPolicyRow(
            publishDate=row["publishDate"],
            title=row["title"],
            content=row["content"],
            urls=[str(url) for url in row.get("urls", [])],
            tableTitle=table["title"],
            linkChecks=[],
        )
        for table in payload["policyTables"]
        for row in table["rows"]
    ]
    with workflow_file_lock(output_dir / DEFAULT_WORKFLOW_LOCK.name):
        store_path = output_dir / DEFAULT_POLICY_STORE.name
        clean_rows = rows_from_store_payload(json.loads(read_text(store_path))) if store_path.exists() else payload_rows
        write_ts_module(ts_output, clean_rows)

    audit = payload["audit"]
    print(f"Parsed rows: {audit['parsedRows']}")
    print(f"Kept rows: {audit['keptRows']}")
    print(f"Dropped rows: {audit['droppedRows']}")
    print(f"Raw markdown: {audit['rawMarkdown']}")
    print(f"Clean JSON: {audit['cleanJson']}")
    print(f"Dropped JSON: {audit['droppedJson']}")
    print(f"Clean Markdown: {audit['cleanMarkdown']}")
    print(f"Vue content module: {ts_output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

