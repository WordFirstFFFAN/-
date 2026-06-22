#!/usr/bin/env python3
"""Ask DeepSeek a question with live web context (a tiny "codex-style" loop).

The model itself cannot browse. This script gives it that ability the same way
agent frameworks do: the script searches the web, opens the result pages,
strips them to plain text, feeds those snippets to DeepSeek as context, and
asks DeepSeek to answer using only that context with inline citations.

Pipeline:
1. derive search queries from the question (optionally let the model rewrite it)
2. search Bing / DuckDuckGo and collect candidate result URLs
3. fetch each page and strip it to readable text
4. send question + numbered sources to DeepSeek's OpenAI-compatible API
5. print the answer with a sources list

The DeepSeek API is OpenAI-compatible, so call_deepseek_chat speaks the same
/chat/completions shape used elsewhere in this repo. API keys are read from the
environment and never written to disk.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, quote_plus, unquote, urlparse
from urllib.request import Request, urlopen
import ssl

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_API_KEY_ENV = "DEEPSEEK_API_KEY"

# A browser-like UA keeps most public pages from refusing the bare request.
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
)

DEFAULT_RESULTS_PER_QUERY = 10
DEFAULT_MAX_SOURCES = 10
DEFAULT_PER_SOURCE_CHARS = 2500
DEFAULT_FETCH_WORKERS = 8

# Search backends. "searxng" calls a local SearXNG JSON API (recommended: clean
# results, no rate limits, self-hosted). "scrape" is the legacy free Bing/DDG
# HTML scrape, kept as a no-dependency fallback but unreliable in practice.
DEFAULT_SEARCH_BACKEND = "searxng"
DEFAULT_SEARXNG_URL = "http://127.0.0.1:8888"

# Hosts that add noise rather than answers; skipped during URL collection.
SEARCH_ENGINE_HOSTS = (
    "bing.com",
    "duckduckgo.com",
    "google.com",
    "go.microsoft.com",
    "microsofttranslator.com",
    "msn.com",
)


@dataclass
class WebSource:
    """One fetched web page reduced to plain text the model can read."""

    url: str
    title: str
    text: str


def load_env_file(path: Path) -> None:
    """Load KEY=VALUE lines from a .env file without overriding real env vars."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def strip_html_tags(text: str) -> str:
    """Turn an HTML document into readable plain text."""
    text = re.sub(r"(?is)<(script|style|noscript|svg|head).*?</\1>", " ", text)
    text = re.sub(r"(?is)<br\s*/?>", "\n", text)
    text = re.sub(r"(?is)</p\s*>|</div\s*>|</li\s*>|</h[1-6]\s*>", "\n", text)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def extract_page_title(html_text: str) -> str:
    """Pull a human-readable title from common HTML title sources."""
    patterns = (
        r"(?is)<meta\s+property=[\"']og:title[\"']\s+content=[\"']([^\"']+)",
        r"(?is)<title[^>]*>(.*?)</title>",
        r"(?is)<h1[^>]*>(.*?)</h1>",
    )
    for pattern in patterns:
        match = re.search(pattern, html_text)
        if match:
            title = strip_html_tags(match.group(1)).strip()
            if title:
                return title
    return ""


def decode_response_body(raw: bytes, content_type: str = "") -> str:
    """Decode bytes using the declared charset, then fall back to common ones."""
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


def fetch_url_text(url: str, timeout: int = 20, max_bytes: int = 600000, insecure_ssl: bool = False) -> str:
    """Download a URL and return its decoded body, retrying once without TLS verify."""
    request = Request(
        url,
        method="GET",
        headers={
            "User-Agent": BROWSER_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
    )
    context = ssl._create_unverified_context() if insecure_ssl else None
    try:
        with urlopen(request, timeout=timeout, context=context) as response:
            raw = response.read(max_bytes)
            return decode_response_body(raw, response.headers.get("Content-Type", ""))
    except Exception as exc:  # noqa: BLE001 - decide retry based on the message.
        if not insecure_ssl and "CERTIFICATE_VERIFY_FAILED" in str(exc):
            return fetch_url_text(url, timeout=timeout, max_bytes=max_bytes, insecure_ssl=True)
        raise


def canonical_search_url(url: str) -> str:
    """Unwrap Bing/DuckDuckGo redirect URLs back to the real destination."""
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
                except Exception:  # noqa: BLE001 - fall through to plain unquote.
                    pass
                decoded = unquote(candidate)
                if decoded.startswith(("http://", "https://")):
                    return decoded
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        values = parse_qs(parsed.query)
        if values.get("uddg"):
            return unquote(values["uddg"][0])
    return url


def is_usable_result_url(url: str) -> bool:
    """Keep only real http(s) content pages, dropping search-engine chrome."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    host = parsed.netloc.lower()
    return not any(engine in host for engine in SEARCH_ENGINE_HOSTS)


def normalize_url(url: str) -> str:
    """Lowercase scheme/host and drop trailing slash for dedupe comparisons."""
    parsed = urlparse(url.strip())
    path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{path}"


def search_result_urls(query: str, timeout: int, results_per_query: int) -> list[str]:
    """Search Bing (RSS + HTML) and DuckDuckGo and return candidate result URLs."""
    encoded_query = quote_plus(query)
    search_urls = [
        "https://www.bing.com/search?format=rss&q=" + encoded_query,
        "https://www.bing.com/search?q=" + encoded_query,
        "https://duckduckgo.com/html/?q=" + encoded_query,
    ]

    found: list[str] = []
    errors: list[str] = []
    for search_url in search_urls:
        try:
            html_text = fetch_url_text(search_url, timeout=timeout, max_bytes=400000)
        except Exception as exc:  # noqa: BLE001 - one engine failing is non-fatal.
            errors.append(f"{urlparse(search_url).netloc}: {exc}")
            continue
        for match in re.finditer(r"(?is)<link>(?P<url>https?://.*?)</link>", html_text):
            found.append(canonical_search_url(match.group("url")))
        for match in re.finditer(r"""href=(["'])(?P<url>.*?)\1""", html_text, re.I):
            raw_url = html.unescape(match.group("url"))
            if raw_url.startswith("/ck/a"):
                raw_url = "https://www.bing.com" + raw_url
            elif raw_url.startswith("/l/"):
                raw_url = "https://duckduckgo.com" + raw_url
            if raw_url.startswith(("http://", "https://")):
                found.append(canonical_search_url(raw_url))

    if not found and errors:
        raise RuntimeError("搜索引擎请求全部失败：" + "；".join(errors))

    deduped: list[str] = []
    seen: set[str] = set()
    for url in found:
        url = url.rstrip(".,;，。；")
        if not is_usable_result_url(url):
            continue
        key = normalize_url(url)
        if key not in seen:
            seen.add(key)
            deduped.append(url)
    return deduped[:results_per_query]


def searxng_result_urls(
    query: str,
    *,
    searxng_url: str,
    timeout: int,
    results_per_query: int,
) -> list[str]:
    """Query a local SearXNG JSON API and return result URLs in rank order.

    SearXNG returns already-deduped, relevance-ranked results as clean JSON,
    which avoids the noise of scraping a search engine's HTML page.
    """
    endpoint = searxng_url.rstrip("/") + "/search?" + "&".join(
        [
            "q=" + quote_plus(query),
            "format=json",
            "language=zh-CN",
            "safesearch=0",
        ]
    )
    request = Request(endpoint, headers={"User-Agent": BROWSER_USER_AGENT, "Accept": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", errors="ignore"))
    except HTTPError as exc:
        if exc.code == 403:
            raise RuntimeError(
                "SearXNG 拒绝 JSON 请求（HTTP 403）。请确认 settings.yml 的 search.formats 已包含 json 并重启容器。"
            ) from exc
        raise RuntimeError(f"SearXNG 请求失败 HTTP {exc.code}") from exc
    except Exception as exc:  # noqa: BLE001 - surface connection problems clearly.
        raise RuntimeError(
            f"无法连接本地 SearXNG（{searxng_url}）：{exc}。请先启动：source/scripts/searxng/start_searxng.ps1"
        ) from exc

    urls: list[str] = []
    seen: set[str] = set()
    for item in payload.get("results", []):
        url = str(item.get("url", "")).strip()
        if not is_usable_result_url(url):
            continue
        key = normalize_url(url)
        if key not in seen:
            seen.add(key)
            urls.append(url)
    return urls[:results_per_query]


def collect_result_urls(
    query: str,
    *,
    search_backend: str,
    searxng_url: str,
    timeout: int,
    results_per_query: int,
) -> list[str]:
    """Dispatch a single query to the configured search backend."""
    if search_backend == "searxng":
        return searxng_result_urls(
            query,
            searxng_url=searxng_url,
            timeout=timeout,
            results_per_query=results_per_query,
        )
    return search_result_urls(query, timeout=timeout, results_per_query=results_per_query)


def fetch_web_source(url: str, timeout: int, per_source_chars: int) -> WebSource | None:
    """Fetch a single URL and reduce it to a titled plain-text source."""
    try:
        html_text = fetch_url_text(url, timeout=timeout)
    except Exception:  # noqa: BLE001 - a dead link should not abort the batch.
        return None
    plain_text = strip_html_tags(html_text)
    if len(plain_text) < 120:
        return None
    title = extract_page_title(html_text) or urlparse(url).netloc
    return WebSource(url=url, title=title, text=plain_text[:per_source_chars])


def collect_web_sources(
    queries: list[str],
    *,
    search_backend: str,
    searxng_url: str,
    timeout: int,
    results_per_query: int,
    max_sources: int,
    per_source_chars: int,
    fetch_workers: int,
    verbose: bool,
) -> list[WebSource]:
    """Run every query, gather unique URLs, then fetch pages concurrently."""
    candidate_urls: list[str] = []
    seen: set[str] = set()
    for query in queries:
        try:
            urls = collect_result_urls(
                query,
                search_backend=search_backend,
                searxng_url=searxng_url,
                timeout=timeout,
                results_per_query=results_per_query,
            )
        except Exception as exc:  # noqa: BLE001 - keep going on partial failures.
            if verbose:
                print(f"[search] 关键词失败，跳过：{query} / {exc}", file=sys.stderr)
            continue
        if verbose:
            print(f"[search] {query} -> {len(urls)} 条结果", file=sys.stderr)
        for url in urls:
            key = normalize_url(url)
            if key not in seen:
                seen.add(key)
                candidate_urls.append(url)

    sources: list[WebSource] = []
    with ThreadPoolExecutor(max_workers=fetch_workers) as executor:
        futures = {
            executor.submit(fetch_web_source, url, timeout, per_source_chars): url
            for url in candidate_urls
        }
        for future in as_completed(futures):
            source = future.result()
            if source is not None:
                sources.append(source)
                if verbose:
                    print(f"[fetch] OK {source.url}", file=sys.stderr)

    # Preserve search ranking: order sources by their position in candidate_urls.
    order = {normalize_url(url): index for index, url in enumerate(candidate_urls)}
    sources.sort(key=lambda item: order.get(normalize_url(item.url), 1_000_000))
    return sources[:max_sources]


def call_deepseek_chat(
    messages: list[dict[str, str]],
    *,
    base_url: str,
    api_key: str,
    model: str,
    timeout: int,
    temperature: float = 0.3,
    attempts: int = 3,
) -> str:
    """Call DeepSeek's OpenAI-compatible /chat/completions endpoint with retries."""
    endpoint = base_url.rstrip("/") + "/chat/completions"
    body = {"model": model, "messages": messages, "temperature": temperature}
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
    max_attempts = max(1, int(attempts or 1))
    for attempt in range(max_attempts):
        try:
            with urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return payload["choices"][0]["message"]["content"]
        except HTTPError as exc:
            last_error = exc
            detail = exc.read().decode("utf-8", errors="ignore") if hasattr(exc, "read") else ""
            if exc.code in (429, 500, 502, 503, 524) and attempt < max_attempts - 1:
                time.sleep(2 + attempt * 2)
                continue
            raise RuntimeError(f"DeepSeek 接口返回 HTTP {exc.code}：{detail[:300]}") from exc
        except Exception as exc:  # noqa: BLE001 - retry transient network errors.
            last_error = exc
            if attempt == max_attempts - 1:
                raise RuntimeError(f"DeepSeek 接口调用失败：{exc}") from exc
            time.sleep(2 + attempt * 2)
    raise RuntimeError(f"DeepSeek 接口调用失败：{last_error}")


def build_search_queries(
    question: str,
    *,
    base_url: str,
    api_key: str,
    model: str,
    timeout: int,
    use_model_rewrite: bool,
    verbose: bool,
) -> list[str]:
    """Produce search queries from the question, optionally via the model."""
    queries = [question.strip()]
    if not use_model_rewrite:
        return queries

    rewrite_prompt = (
        "你是搜索查询规划助手。把下面这个问题改写成 1-3 条精炼的中文/英文搜索引擎查询，"
        "便于检索最新、权威的网页。只输出一个 JSON 字符串数组，不要解释。\n\n"
        f"问题：{question.strip()}"
    )
    try:
        content = call_deepseek_chat(
            [{"role": "user", "content": rewrite_prompt}],
            base_url=base_url,
            api_key=api_key,
            model=model,
            timeout=timeout,
        )
        stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.I | re.S)
        start, end = stripped.find("["), stripped.rfind("]")
        if start != -1 and end > start:
            parsed = json.loads(stripped[start : end + 1])
            model_queries = [str(item).strip() for item in parsed if str(item).strip()]
            if model_queries:
                if verbose:
                    print(f"[plan] 模型改写查询：{model_queries}", file=sys.stderr)
                return model_queries[:3]
    except Exception as exc:  # noqa: BLE001 - fall back to the raw question.
        if verbose:
            print(f"[plan] 查询改写失败，使用原问题：{exc}", file=sys.stderr)
    return queries


SYSTEM_PROMPT = (
    "你是具备联网检索能力的中文助理。每轮对话会给你若干编号网页资料，"
    "请优先依据这些资料回答用户问题，并结合此前的对话上下文。"
    "引用信息时在句末用 [1]、[2] 标注来源编号；"
    "若资料不足以回答，请直接说明资料不足，不要编造。回答用简洁中文。"
)


def format_sources_block(sources: list[WebSource]) -> str:
    """Render numbered web sources for inclusion in a user message."""
    if not sources:
        return "（本轮没有可用的联网资料，请基于已有知识谨慎回答并说明。）"
    blocks = [
        f"[{index}] 标题：{source.title}\n网址：{source.url}\n正文摘录：\n{source.text}"
        for index, source in enumerate(sources, start=1)
    ]
    return "\n\n".join(blocks)


def build_turn_user_message(question: str, sources: list[WebSource]) -> str:
    """Build one user turn that pairs the question with its web sources."""
    return (
        f"用户问题：{question.strip()}\n\n"
        f"以下是联网检索到的网页资料：\n\n{format_sources_block(sources)}\n\n"
        "请基于以上资料并结合上下文回答，并在结尾附『参考来源』列出用到的编号与网址。"
    )


def build_answer_messages(
    question: str,
    sources: list[WebSource],
    history: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    """Assemble system + prior history + current user turn for the model."""
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": build_turn_user_message(question, sources)})
    return messages


def answer_with_web(
    question: str,
    *,
    base_url: str,
    api_key: str,
    model: str,
    llm_timeout: int,
    fetch_timeout: int,
    results_per_query: int,
    max_sources: int,
    per_source_chars: int,
    fetch_workers: int,
    use_model_rewrite: bool,
    no_web: bool,
    verbose: bool,
    search_backend: str = DEFAULT_SEARCH_BACKEND,
    searxng_url: str = DEFAULT_SEARXNG_URL,
    history: list[dict[str, str]] | None = None,
    search_query: str | None = None,
) -> dict[str, object]:
    """Run the full search -> fetch -> answer loop and return answer + sources.

    history carries prior user/assistant turns for multi-turn context.
    search_query, when given, overrides what gets sent to the search engine
    (the answer is still about ``question``).
    """
    if no_web:
        if verbose:
            print("[mode] 已禁用联网，直接询问 DeepSeek", file=sys.stderr)
        messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": question.strip()})
        answer = call_deepseek_chat(
            messages,
            base_url=base_url,
            api_key=api_key,
            model=model,
            timeout=llm_timeout,
        )
        return {"answer": answer, "sources": []}

    if search_query and search_query.strip():
        queries = [search_query.strip()]
        if verbose:
            print(f"[plan] 使用自定义查询：{queries}", file=sys.stderr)
    else:
        queries = build_search_queries(
            question,
            base_url=base_url,
            api_key=api_key,
            model=model,
            timeout=llm_timeout,
            use_model_rewrite=use_model_rewrite,
            verbose=verbose,
        )
    sources = collect_web_sources(
        queries,
        search_backend=search_backend,
        searxng_url=searxng_url,
        timeout=fetch_timeout,
        results_per_query=results_per_query,
        max_sources=max_sources,
        per_source_chars=per_source_chars,
        fetch_workers=fetch_workers,
        verbose=verbose,
    )
    if not sources:
        raise RuntimeError("联网检索未获得任何可用网页，请检查网络/代理或更换问题关键词。")

    answer = call_deepseek_chat(
        build_answer_messages(question, sources, history=history),
        base_url=base_url,
        api_key=api_key,
        model=model,
        timeout=llm_timeout,
    )
    return {
        "answer": answer,
        "sources": [{"index": i, "title": s.title, "url": s.url} for i, s in enumerate(sources, start=1)],
    }


INTERACTIVE_HELP = (
    "交互命令：\n"
    "  /search <关键词>   下一轮用自定义关键词联网检索（答案仍针对你的问题）\n"
    "  /web on|off        开/关本轮起的联网检索\n"
    "  /sources           显示上一轮用到的来源\n"
    "  /reset             清空对话历史\n"
    "  /help              显示本帮助\n"
    "  /exit 或 /quit     退出"
)


def print_answer(result: dict[str, object]) -> None:
    """Print an answer block plus its sources to stdout."""
    print(f"\n{result['answer']}")
    sources = result["sources"]
    if sources:
        print("\n参考来源：")
        for source in sources:
            print(f"  [{source['index']}] {source['title']} - {source['url']}")


def run_interactive(args: argparse.Namespace, api_key: str) -> int:
    """Drive a multi-turn REPL that keeps conversation history across turns."""
    print("DeepSeek 联网对话（多轮）。输入 /help 查看命令，/exit 退出。")
    print(f"模型：{args.model} | 联网：{'否' if args.no_web else '是'} | 最多来源：{args.max_sources}")

    history: list[dict[str, str]] = []
    last_sources: list[dict[str, object]] = []
    web_enabled = not args.no_web
    pending_query: str | None = None

    while True:
        try:
            line = input("\n你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见。")
            return 0

        if not line:
            continue

        if line in ("/exit", "/quit"):
            print("再见。")
            return 0
        if line == "/help":
            print(INTERACTIVE_HELP)
            continue
        if line == "/reset":
            history.clear()
            last_sources = []
            pending_query = None
            print("已清空对话历史。")
            continue
        if line == "/sources":
            if last_sources:
                for source in last_sources:
                    print(f"  [{source['index']}] {source['title']} - {source['url']}")
            else:
                print("（暂无来源记录）")
            continue
        if line.startswith("/web"):
            value = line[len("/web"):].strip().lower()
            if value in ("on", "off"):
                web_enabled = value == "on"
                print(f"联网检索已{'开启' if web_enabled else '关闭'}。")
            else:
                print("用法：/web on 或 /web off")
            continue
        if line.startswith("/search"):
            pending_query = line[len("/search"):].strip() or None
            if pending_query:
                print(f"下一轮将用自定义查询检索：{pending_query}")
            else:
                print("用法：/search <关键词>")
            continue

        try:
            result = answer_with_web(
                line,
                base_url=args.base_url,
                api_key=api_key,
                model=args.model,
                llm_timeout=args.llm_timeout,
                fetch_timeout=args.fetch_timeout,
                results_per_query=args.results_per_query,
                max_sources=args.max_sources,
                per_source_chars=args.per_source_chars,
                fetch_workers=args.fetch_workers,
                use_model_rewrite=args.rewrite_queries,
                no_web=not web_enabled,
                verbose=args.verbose,
                search_backend=args.search_backend,
                searxng_url=args.searxng_url,
                history=history,
                search_query=pending_query,
            )
        except Exception as exc:  # noqa: BLE001 - keep the REPL alive on errors.
            print(f"运行失败：{exc}", file=sys.stderr)
            pending_query = None
            continue

        print_answer(result)
        # Store a compact turn: the raw question, not the bulky source payload.
        history.append({"role": "user", "content": line})
        history.append({"role": "assistant", "content": str(result["answer"])})
        last_sources = list(result["sources"])
        pending_query = None


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="用 DeepSeek + 联网检索回答问题（自带搜索/抓取的迷你 agent）。",
    )
    parser.add_argument("question", nargs="?", help="要问的问题。省略则从标准输入读取。")
    parser.add_argument("--base-url", default=os.getenv("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL))
    parser.add_argument("--model", default=os.getenv("DEEPSEEK_MODEL", DEFAULT_MODEL))
    parser.add_argument("--api-key-env", default=DEFAULT_API_KEY_ENV, help="存放 API key 的环境变量名。")
    parser.add_argument(
        "--search-backend",
        choices=("searxng", "scrape"),
        default=os.getenv("DEEPSEEK_SEARCH_BACKEND", DEFAULT_SEARCH_BACKEND),
        help="搜索后端：searxng=本地 SearXNG JSON API（推荐）；scrape=免费裸爬 Bing/DDG（不稳定）。",
    )
    parser.add_argument(
        "--searxng-url",
        default=os.getenv("SEARXNG_URL", DEFAULT_SEARXNG_URL),
        help="本地 SearXNG 地址。",
    )
    parser.add_argument("--max-sources", type=int, default=DEFAULT_MAX_SOURCES, help="最多喂给模型的网页数。")
    parser.add_argument("--results-per-query", type=int, default=DEFAULT_RESULTS_PER_QUERY)
    parser.add_argument("--per-source-chars", type=int, default=DEFAULT_PER_SOURCE_CHARS, help="每个网页保留的正文字数。")
    parser.add_argument("--fetch-workers", type=int, default=DEFAULT_FETCH_WORKERS)
    parser.add_argument("--llm-timeout", type=int, default=120)
    parser.add_argument("--fetch-timeout", type=int, default=20)
    parser.add_argument("--rewrite-queries", action="store_true", help="先让模型把问题改写成搜索查询。")
    parser.add_argument("--no-web", action="store_true", help="跳过联网，直接问 DeepSeek。")
    parser.add_argument("-i", "--interactive", action="store_true", help="进入多轮交互对话模式。")
    parser.add_argument("--json", action="store_true", help="输出 JSON（answer + sources）。")
    parser.add_argument("--verbose", action="store_true", help="把检索过程打到 stderr。")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    load_env_file(Path(__file__).resolve().parent / ".env")
    load_env_file(Path.cwd() / ".env")
    args = parse_args(argv)

    api_key = os.getenv(args.api_key_env, "")
    if not api_key:
        print(f"错误：缺少 API key，请设置环境变量 {args.api_key_env}。", file=sys.stderr)
        return 2

    # Enter the REPL when asked, or when no question was given on an interactive TTY.
    if args.interactive or (not args.question and sys.stdin.isatty()):
        return run_interactive(args, api_key)

    question = args.question or sys.stdin.read()
    question = (question or "").strip()
    if not question:
        print("错误：没有提供问题。用法：deepseek_web_chat.py \"你的问题\"（或 -i 进入交互模式）", file=sys.stderr)
        return 2

    try:
        result = answer_with_web(
            question,
            base_url=args.base_url,
            api_key=api_key,
            model=args.model,
            llm_timeout=args.llm_timeout,
            fetch_timeout=args.fetch_timeout,
            results_per_query=args.results_per_query,
            max_sources=args.max_sources,
            per_source_chars=args.per_source_chars,
            fetch_workers=args.fetch_workers,
            use_model_rewrite=args.rewrite_queries,
            no_web=args.no_web,
            verbose=args.verbose,
            search_backend=args.search_backend,
            searxng_url=args.searxng_url,
        )
    except Exception as exc:  # noqa: BLE001 - surface a clean message to the CLI.
        print(f"运行失败：{exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    print_answer(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
