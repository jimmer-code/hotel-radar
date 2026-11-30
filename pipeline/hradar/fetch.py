"""免费 RSS/Atom 抓取：并发、清洗、UTC 归一、汇总稿隔离与源健康时钟。

纯标准库实现；单个源失败（403、超时、坏 XML）只记源健康，绝不中断整轮抓取。
"""

from __future__ import annotations

import gzip
import hashlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

from . import industry
from .gnews import link_fields

USER_AGENT = "Mozilla/5.0 (compatible; HotelRadarBot/0.1; +https://hotel.acity.me)"
ACCEPT = "application/rss+xml, application/atom+xml, application/xml;q=0.9, text/xml;q=0.8, */*;q=0.5"
MAX_BYTES, MAX_ITEMS_PER_SOURCE = 6 * 1024 * 1024, 80
MAX_SUMMARY_CHARS, DEFAULT_WORKERS = 2000, 8
ISO_FMT = "%Y-%m-%dT%H:%M:%SZ"

_BLOCK_TAGS = {"br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "section"}
_SKIP_TAGS = {"script", "style"}
_TRACKING_PARAMS = {"gclid", "fbclid", "mc_cid", "mc_eid", "igshid", "ref_src", "ref_url",
                    "at_medium", "at_campaign", "cmpid", "ocid", "spm", "from", "share"}
_DATE_FORMATS = ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d",
                 "%Y/%m/%d %H:%M:%S", "%d %b %Y %H:%M:%S", "%d %b %Y", "%a, %d %b %Y %H:%M:%S")


# --- HTML 清洗 --------------------------------------------------------------

class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        if tag in _SKIP_TAGS:
            self._skip += 1
        elif tag in _BLOCK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS and self._skip:
            self._skip -= 1
        elif tag in _BLOCK_TAGS:
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self._skip and data:
            self.parts.append(data)


def strip_html(text: str) -> str:
    """把 HTML 片段压成纯文本（块级标签补空格，去脚本样式，折叠空白）。"""
    raw = str(text or "")
    if "<" in raw and ">" in raw:
        parser = _TextExtractor()
        try:
            parser.feed(raw)
            parser.close()
            raw = "".join(parser.parts)
        except Exception:  # noqa: BLE001 - 坏 HTML 退回正则
            raw = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", raw.replace("\u00a0", " ").replace("\u200b", "")).strip()


# --- URL 归一 ---------------------------------------------------------------

def canonical_url(url: str) -> str:
    """去掉跟踪参数、片段与多余斜杠，统一主机名大小写，用于跨源去重。"""
    raw = (url or "").strip()
    try:
        parts = urllib.parse.urlsplit(raw)
    except ValueError:
        return raw
    if not parts.scheme or not parts.netloc:
        return raw.split("#", 1)[0]
    query = sorted(
        (key, value) for key, value in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in _TRACKING_PARAMS
    )
    return urllib.parse.urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/") or "/",
         urllib.parse.urlencode(query), "")
    )


# --- 时间归一 ---------------------------------------------------------------

def _to_utc_iso(moment: datetime) -> str:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).strftime(ISO_FMT)


def parse_date(value: str | None) -> str | None:
    """把 RSS/Atom 里五花八门的日期解析成 UTC ISO；解析不出返回 None。"""
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text:
        return None
    candidate = text.replace("GMT", "+0000").replace("UTC", "+0000")
    try:
        return _to_utc_iso(parsedate_to_datetime(candidate))
    except (TypeError, ValueError, IndexError):
        pass
    try:
        return _to_utc_iso(datetime.fromisoformat(candidate.replace("Z", "+00:00")))
    except ValueError:
        pass
    for fmt in _DATE_FORMATS:
        try:
            return _to_utc_iso(datetime.strptime(candidate, fmt))
        except ValueError:
            continue
    return None


# --- XML 取值 ---------------------------------------------------------------

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _text_of(element: ET.Element | None) -> str:
    if element is None:
        return ""
    return re.sub(r"\s+", " ", "".join(element.itertext())).strip()


def _first_child(entry: ET.Element, names: tuple[str, ...]) -> ET.Element | None:
    return next((child for child in entry if _local(child.tag) in names), None)


_BOILERPLATE = (
    re.compile(r"\s*The post .{0,200}? appeared first on .{0,80}?\.?\s*$", re.IGNORECASE),
    re.compile(r"\s*(Read more|Continue reading|Read the full (?:story|article))[^.]{0,160}\.?\s*$", re.IGNORECASE),
    re.compile(r"\s*(Subscribe|Sign up) (?:to|for) (?:our|the) [^.]{0,80}newsletter[^.]{0,60}\.?\s*$", re.IGNORECASE),
    re.compile(r"\s*(?:文章|全文|原文)(?:首发|来源)于[^。]{0,60}。?\s*$"),
)


def _summary_text(element: ET.Element | None) -> str:
    """条目正文转纯文本：先按 XML 序列化洗一遍，若仍残留标签再洗一遍。"""
    if element is None:
        return ""
    try:
        text = strip_html(ET.tostring(element, encoding="unicode", method="xml"))
    except (TypeError, ValueError):
        text = strip_html(_text_of(element))
    if re.search(r"</?(?:p|br|div|span|a|strong|em|li|ul|h[1-6])\b", text, re.IGNORECASE):
        text = strip_html(text)
    for pattern in _BOILERPLATE:
        text = pattern.sub("", text)
    return text.strip()


def _entry_link(entry: ET.Element) -> str:
    fallback = ""
    for child in entry:
        if _local(child.tag) != "link":
            continue
        href = (child.get("href") or "").strip()
        rel = (child.get("rel") or "alternate").strip().lower()
        if href and rel in ("alternate", ""):
            return href
        fallback = fallback or href or _text_of(child)
    if fallback:
        return fallback
    guid = _text_of(_first_child(entry, ("guid", "id")))
    return guid if guid.startswith("http") else ""


def _decode(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    match = re.search(rb'encoding=["\']([A-Za-z0-9_\-]+)["\']', raw[:400])
    declared = match.group(1).decode("ascii", "ignore") if match else "utf-8"
    for encoding in (declared, "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def _entries(root: ET.Element) -> list[ET.Element]:
    if _local(root.tag) == "feed":
        return [child for child in root if _local(child.tag) == "entry"]
    return [element for element in root.iter() if _local(element.tag) == "item"]

# --- 汇总稿识别 -------------------------------------------------------------

def compile_roundup_patterns(taxonomy: dict | None = None) -> list[re.Pattern[str]]:
    """把 taxonomy.roundup_patterns 编译成正则；坏表达式跳过而不是报错。"""
    tax = taxonomy if taxonomy is not None else industry.load_taxonomy()
    compiled: list[re.Pattern[str]] = []
    for pattern in tax.get("roundup_patterns", []) or []:
        try:
            compiled.append(re.compile(str(pattern)))
        except re.error:
            continue
    return compiled


def is_roundup(title: str, patterns: list[re.Pattern[str]] | None = None) -> bool:
    """判断是否为周报/盘点/速览类汇总稿（汇总稿不参与事件聚类）。"""
    if patterns is None:
        patterns = compile_roundup_patterns()
    return any(pattern.search(str(title or "")) for pattern in patterns)


# --- 单文档解析 -------------------------------------------------------------

def parse_feed(data: bytes, source: dict) -> list[dict]:
    """解析单个 RSS/Atom 文档为标准化条目列表（不做时间窗过滤）。"""
    root = ET.fromstring(_decode(data).lstrip("\ufeff").strip())
    patterns = compile_roundup_patterns()
    now_iso = datetime.now(tz=timezone.utc).strftime(ISO_FMT)
    items: list[dict] = []

    for entry in _entries(root):
        title = _text_of(_first_child(entry, ("title",)))
        if not title:
            continue
        source_el = _first_child(entry, ("source", "author"))
        publisher = _text_of(source_el)
        if publisher and title.endswith(" - " + publisher):
            title = title[: -(len(publisher) + 3)].strip()
        # Google News 跳转链接：能离线解出原文就用原文 URL，否则保留跳转链接并标记 aggregator
        links = link_fields(_entry_link(entry), publisher, source_el.get("url") if source_el is not None else None)
        url = links.get("resolved_url") or _entry_link(entry)
        canon = canonical_url(url)
        items.append(
            {
                "id": "raw-" + hashlib.sha1((canon or title).encode("utf-8")).hexdigest()[:16],
                "source_id": source.get("id", ""),
                "source_name": source.get("name", ""),
                "source_tier": str(source.get("tier") or "T2").upper(),
                "source_lang": source.get("lang") or "en",
                "focus": source.get("focus") or "",
                "publisher": publisher or source.get("name", ""),
                "title": title,
                "summary": _summary_text(
                    _first_child(entry, ("description", "summary", "content", "encoded"))
                )[:MAX_SUMMARY_CHARS],
                "url": url,
                "canonical_url": canon,
                "published_at": parse_date(
                    _text_of(_first_child(entry, ("pubdate", "published", "updated", "date", "created", "issued")))
                ),
                "fetched_at": now_iso,
                "is_roundup": is_roundup(title, patterns),
                **links,
            }
        )
    return items


# --- 抓取 -------------------------------------------------------------------

def _http_get(url: str, timeout: float) -> tuple[bytes, int]:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": ACCEPT,
                 "Accept-Language": "en,zh-CN;q=0.8,zh;q=0.7", "Cache-Control": "no-cache"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw, status = response.read(MAX_BYTES), int(getattr(response, "status", 200) or 200)
        encoding = (response.headers.get("Content-Encoding") or "").lower()
    if encoding == "gzip":
        try:
            raw = gzip.decompress(raw)
        except OSError:
            pass
    return raw, status


def _error_text(exc: BaseException) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, urllib.error.URLError):
        return f"URLError: {getattr(exc, 'reason', exc)}"[:200]
    return f"{type(exc).__name__}: {exc}"[:200]


def _blank_health(now_iso: str) -> dict:
    return {"status": "failed", "ok": False, "http_status": None, "items": 0, "kept": 0,
            "error": None, "fetched_at": now_iso, "latency_ms": 0}


def _fetch_source(source: dict, timeout: float) -> tuple[list[dict], dict]:
    started = time.monotonic()
    health, items = _blank_health(datetime.now(tz=timezone.utc).strftime(ISO_FMT)), []
    try:
        raw, status = _http_get(source["url"], timeout)
        health["http_status"] = status
        items = parse_feed(raw, source)
        health.update(status="ok", ok=True, items=len(items))
    except ET.ParseError as exc:
        health["error"] = f"ParseError: {exc}"[:200]
    except Exception as exc:  # noqa: BLE001 - 任何网络异常都只记健康状态
        if isinstance(exc, urllib.error.HTTPError):
            health["http_status"] = exc.code
        health["error"] = _error_text(exc)
    health["latency_ms"] = int((time.monotonic() - started) * 1000)
    return items, health


def _in_window(item: dict, cutoff: datetime) -> bool:
    published = item.get("published_at")
    if not published:
        return True  # 无日期条目保留，交给下游闸门判断
    try:
        moment = datetime.strptime(published, ISO_FMT).replace(tzinfo=timezone.utc)
    except ValueError:
        return True
    return moment >= cutoff


# --- 去重与排序 -------------------------------------------------------------

def _rank(item: dict) -> tuple[int, int]:
    return (1 if item.get("source_tier") == "T1" else 0, len(item.get("summary") or ""))


def _dedupe(items: list[dict]) -> list[dict]:
    """按 canonical URL 去重，同一报道保留 T1/信息更全的那份并记下同源。"""
    best: dict[str, dict] = {}
    for item in items:
        key = item["canonical_url"] or "title:" + item["title"].lower()
        current = best.get(key)
        if current is None:
            item["also_seen_in"] = []
            best[key] = item
            continue
        winner, loser = (item, current) if _rank(item) > _rank(current) else (current, item)
        merged = list(winner.get("also_seen_in") or [])
        for source_id in [loser.get("source_id")] + list(loser.get("also_seen_in") or []):
            if source_id and source_id != winner.get("source_id") and source_id not in merged:
                merged.append(source_id)
        winner["also_seen_in"] = merged
        best[key] = winner
    return list(best.values())


# --- 对外入口 ---------------------------------------------------------------

def fetch_all_sources(
    sources: list[dict] | None = None,
    window_hours: int = 48,
    timeout: float = 15.0,
) -> tuple[list[dict], dict]:
    """并发抓取全部启用的信息源，返回 (items, source_health)。

    items 已按时间窗过滤、按 canonical URL 去重、按发布时间倒序；无日期条目排在末尾。
    """
    selected = sources if sources is not None else industry.load_sources()
    selected = [source for source in selected if source.get("enabled", True) and source.get("url")]

    now = datetime.now(tz=timezone.utc)
    cutoff = now - timedelta(hours=max(1.0, float(window_hours)))
    collected: list[dict] = []
    source_status: dict[str, dict] = {}
    fetched_total = 0

    if selected:
        workers = max(1, min(DEFAULT_WORKERS, len(selected)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(_fetch_source, source, timeout): source for source in selected}
            for future in as_completed(futures):
                source = futures[future]
                try:
                    items, health = future.result()
                except Exception as exc:  # noqa: BLE001 - 单源异常不影响整体
                    items, health = [], _blank_health(now.strftime(ISO_FMT))
                    health["error"] = _error_text(exc)
                fetched_total += len(items)
                kept = sorted([item for item in items if _in_window(item, cutoff)],
                              key=lambda item: item.get("published_at") or "", reverse=True)
                kept = kept[:MAX_ITEMS_PER_SOURCE]
                health["kept"] = len(kept)
                source_status[str(source.get("id") or source["url"])] = health
                collected.extend(kept)

    items = sorted(_dedupe(collected), key=lambda item: item.get("published_at") or "", reverse=True)
    ok_count = sum(1 for health in source_status.values() if health.get("ok"))
    source_health = dict(
        ok=ok_count, failed=len(source_status) - ok_count, total=len(source_status),
        items_fetched=fetched_total, items_kept=len(items), comparable_sources=ok_count,
        window_hours=window_hours, asof=now.strftime(ISO_FMT), source_status=source_status,
    )
    return items, source_health
