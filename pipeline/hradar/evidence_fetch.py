"""取证：给入选候选簇抓原文全文，作为写作与核验的唯一证据（写作阶段之前运行）。

为什么需要：抓取阶段拿到的只是 RSS 片段，Google News 条目更是只有“标题 + 媒体名”。
模型拿着标题写摘要和深读，必然靠猜——“未披露”、国家写错、旧闻当新闻都来自这里。

做法（只对打分选出的约 20 个候选簇做，不全量抓）：
1. 每簇挑最多 ``max_items`` 条素材，直连信源优先；
2. Google News 跳转链接联网换成原文 URL（``gnews.resolve_online``，跨日缓存，被限流即熔断）；
3. 抓网页、用 trafilatura 抽正文与发布日期；页面标题与素材标题对不上（付费墙落地页、
   首页、视频）就不当全文用；
4. 每篇原文落一份快照（URL、抓取时间、sha256、全文）到 ``.state/evidence/<版次>/``，
   供核验与事后追溯。

产出写回素材条目：``full_text`` / ``text_status``（full|snippet）/ ``article_date`` /
``resolved_url``；簇上写 ``evidence_status``（full|lead）与 ``stale_article``。
任何网络错误都只让该条降级为 snippet，不抛异常。
"""

from __future__ import annotations

import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from . import config, jaccard, tokenize
from . import gnews
from .gnews import UA, is_google_news, resolve_online

FULL_MIN_CHARS = 600          # 抽出的正文少于这个长度不算全文
TEXT_CAP = 12000              # 单篇证据保存上限
STALE_DAYS = 10               # 所有原文发布日期都早于版次这么多天：判为旧闻
SNAPSHOT_DAYS = 90           # 原文快照保留天数（与版次归档一致）
TITLE_MATCH_MIN = 0.25        # 抓到页面的标题与素材标题的词元重合下限
SKIP_HOSTS = ("youtube.com", "youtu.be", "t.co", "twitter.com", "x.com", "facebook.com", "instagram.com",
              "tiktok.com", "linkedin.com")
_log = lambda msg: print(msg, file=sys.stderr, flush=True)  # noqa: E731


def _host(url: str) -> str:
    try:
        return urlsplit(url).netloc.lower()
    except ValueError:
        return ""


def _skippable(url: str) -> bool:
    host = _host(url)
    return not host or is_google_news(url) or any(host == h or host.endswith("." + h) for h in SKIP_HOSTS)


# 先以如实标明身份的爬虫请求；部分站点（如 Hotel Dive）会拦“自称浏览器却不像浏览器”的请求，
# 也有站点只放行浏览器 UA，所以 403 时再换一次。仍被拦（如 Hospitality Net）就只用 RSS 片段。
HEADER_PROFILES = (
    {"User-Agent": "Mozilla/5.0 (compatible; NewsEvidenceBot/1.0)", "Accept": "*/*"},
    {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.8,zh-CN;q=0.6"},
)


def http_html(url: str, timeout: float) -> str | None:
    last: Exception | None = None
    for headers in HEADER_PROFILES:
        req = urllib.request.Request(url, headers={**headers, "Accept-Encoding": "gzip"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - 只抓入选素材的原文
                if "html" not in (resp.headers.get("Content-Type") or "html"):
                    return None
                raw = resp.read(4_000_000)
                if resp.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                charset = resp.headers.get_content_charset() or "utf-8"
            return raw.decode(charset, "replace")
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code not in (403, 406, 429):
                break
    # 部分站点按 TLS 指纹拦 Python 客户端但放行 curl；系统有 curl 时再试一次
    if isinstance(last, urllib.error.HTTPError) and last.code in (403, 406) and shutil.which("curl"):
        done = subprocess.run(["curl", "-sSL", "--compressed", "--max-filesize", "4000000", "-m", str(int(timeout)),
                               "-A", HEADER_PROFILES[0]["User-Agent"], "-w", "\n%{http_code}", url],
                              capture_output=True, timeout=timeout + 5, check=False)
        body, _, code = done.stdout.decode("utf-8", "replace").rpartition("\n")
        if done.returncode == 0 and code.strip() == "200":
            return body
    if last:
        raise last
    return None


def extract_article(html: str, url: str) -> dict:
    """trafilatura 抽正文；返回 {text, title, date}，缺库或抽取失败返回空 dict。"""
    try:
        import trafilatura
    except ImportError:  # 依赖缺失时退化为只用片段，不中断流水线
        return {}
    try:
        raw = trafilatura.extract(html, url=url, output_format="json", with_metadata=True,
                                  include_comments=False, include_tables=True, favor_precision=True)
    except Exception:  # noqa: BLE001
        return {}
    data = json.loads(raw) if raw else {}
    return {"text": (data.get("text") or "").strip(), "title": data.get("title") or "", "date": data.get("date")}


def _title_matches(item_title: str, page_title: str, text: str) -> bool:
    want = set(tokenize(item_title))
    if not want:
        return True
    got = set(tokenize(page_title)) | set(tokenize(text[:600]))
    return jaccard(want, want & got) >= TITLE_MATCH_MIN if got else False


def _pick(cluster: dict, max_items: int) -> list[dict]:
    rank = {"T1": 0, "T2": 1, "T3": 2}
    items = [it for it in cluster.get("items") or [] if isinstance(it, dict) and it.get("url")]
    items.sort(key=lambda it: (0 if it.get("link_status") != "aggregator" else 1, rank.get(it.get("tier"), 3)))
    return items[:max_items]


def _load_cache(path: Path) -> dict[str, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _snapshot(dir_: Path, item: dict, text: str, fetched_at: str) -> str:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    name = snapshot_name(item["url"])
    dir_.mkdir(parents=True, exist_ok=True)
    (dir_ / f"{name}.json").write_text(json.dumps({
        "url": item["url"], "aggregator_url": item.get("aggregator_url"), "title": item.get("title"),
        "article_date": item.get("article_date"), "fetched_at": fetched_at, "sha256": digest,
        "kind": "full" if item.get("full_text") else "snippet", "text": text,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return digest


def _fetch_one(item: dict, timeout: float) -> None:
    url = item["url"]
    if _skippable(url):
        item["fetch_miss"] = "聚合器" if is_google_news(url) else "跳过"
        return
    try:
        html = http_html(url, timeout)
    except Exception as exc:  # noqa: BLE001 - 付费墙、反爬、超时都只降级
        item["fetch_miss"] = f"HTTP {exc.code}" if isinstance(exc, urllib.error.HTTPError) else type(exc).__name__
        return
    art = extract_article(html or "", url) if html else {}
    text = art.get("text") or ""
    if len(text) < FULL_MIN_CHARS or not _title_matches(item.get("title") or "", art.get("title") or "", text):
        item["fetch_miss"] = "正文过短" if len(text) < FULL_MIN_CHARS else "标题不符"
        return
    item["full_text"] = text[:TEXT_CAP]
    item["article_date"] = (art.get("date") or "")[:10] or None


def _parse_day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def gather_evidence(clusters: list[dict], *, edition_date: str, state_dir: str | Path | None = None,
                    max_items: int = 3, max_resolve: int = 40, timeout: float = 12.0,
                    resolve: bool = True, fetch: bool = True) -> dict:
    """就地给候选簇补全文证据，返回统计。``resolve``/``fetch`` 关掉时只做标记（离线测试用）。"""
    state = Path(state_dir or config.STATE_DIR)
    cache_path = state / "gnews_resolved.json"
    cache = _load_cache(cache_path)
    chosen = [(cluster, _pick(cluster, max_items)) for cluster in clusters]

    stats = {"clusters": len(clusters), "items": sum(len(items) for _c, items in chosen),
             "resolved": 0, "full": 0, "lead_clusters": 0, "stale": 0}
    if resolve:
        # 已有直连全文候选的簇不必再解 Google News；按簇排名顺序解，限总量
        urls = [it["url"] for cluster, items in chosen for it in items
                if it.get("link_status") == "aggregator" and is_google_news(it["url"])][:max_resolve]
        mapping = resolve_online(urls, cache) if urls else {}
        stats["gn_links"], stats["throttled"] = len(urls), gnews.STATS["throttled"]
        for _cluster, items in chosen:
            for it in items:
                original = mapping.get(it["url"])
                if original:
                    it.update(aggregator_url=it["url"], url=original, link_status="resolved")
                    stats["resolved"] += 1
        for cluster, _items in chosen:
            for src in cluster.get("sources") or []:
                original = mapping.get(src.get("url"))
                if original:
                    src.update(url=original, link_status="resolved")
        try:
            state.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    if fetch:
        todo = [it for _c, items in chosen for it in items]
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(lambda it: _fetch_one(it, timeout), todo))

    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    snap_dir = state / "evidence" / edition_date
    anchor = _parse_day(edition_date)
    _prune_snapshots(state / "evidence", anchor)
    for cluster, items in chosen:
        full = [it for it in items if it.get("full_text")]
        for it in items:  # 片段也存快照：事后抽检要能还原写作时模型看到的全部原文
            it["text_status"] = "full" if it.get("full_text") else "snippet"
            body = it.get("full_text") or "\n".join(str(it.get(k) or "") for k in ("title", "summary"))
            it["evidence_sha256"] = _snapshot(snap_dir, it, body, fetched_at)
        cluster["evidence_items"] = items
        cluster["evidence_status"] = "full" if full else "lead"
        stats["full"] += len(full)
        stats["lead_clusters"] += 0 if full else 1
        days = [d for d in (_parse_day(it.get("article_date")) for it in items) if d]
        cluster["stale_article"] = bool(anchor and days and max(days) < anchor - timedelta(days=STALE_DAYS))
        stats["stale"] += int(cluster["stale_article"])
    misses = Counter(f"{urlsplit(it['url']).netloc.removeprefix('www.')} {it['fetch_miss']}"
                     for _c, items in chosen for it in items if it.get("fetch_miss"))
    stats["misses"] = "，".join(f"{k}×{n}" for k, n in misses.most_common(6))
    return stats


def evidence_text_full(cluster: dict) -> str:
    """簇的全部可核验文本：标题 + 片段 + 全文（核验引文用）。"""
    parts = [str(cluster.get("title") or ""), str(cluster.get("summary") or "")]
    for item in cluster.get("evidence_items") or cluster.get("items") or []:
        if isinstance(item, dict):
            parts += [str(item.get("title") or ""), str(item.get("summary") or ""), str(item.get("full_text") or "")]
    return "\n".join(p for p in parts if p)


def _prune_snapshots(root: Path, anchor: date | None, keep_days: int = SNAPSHOT_DAYS) -> None:
    """快照与版次归档同样保留 90 天（更正、抽检都要回看当天原文）。"""
    if not anchor or not root.is_dir():
        return
    for day_dir in root.iterdir():
        day = _parse_day(day_dir.name)
        if day_dir.is_dir() and day and day < anchor - timedelta(days=keep_days):
            shutil.rmtree(day_dir, ignore_errors=True)


def snapshot_name(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


__all__ = ["gather_evidence", "evidence_text_full", "extract_article", "snapshot_name", "FULL_MIN_CHARS"]
