"""Google News 跳转链接的离线解析（不联网）。

Google News RSS 的条目链接是 ``news.google.com/rss/articles/<id>`` 跳转页，不直接给
原始媒体与原文 URL。旧格式 id 是把原文 URL 用 protobuf 包一层后 base64 编码，可以
离线解出；新格式（``AU_yqL`` 开头）需要访问 Google 接口才能换出原文：抓取阶段只做离线
解析，解不出就标记 ``link_status=aggregator``；取证阶段（``evidence_fetch``）再对入选候选
调用 ``resolve_online`` 联网换出原文。该接口不是公开 API，失败时一律保持 aggregator，
下游据此把证据等级压到 weak，不会产生错误数据。

RSS 条目里的 ``<source url="https://媒体首页">媒体名</source>`` 总是可得，保留为
``publisher`` / ``publisher_url``，至少让读者知道原始媒体是谁。
"""

from __future__ import annotations

import base64
import binascii
import gzip
import json
import re
import time
import urllib.error
import urllib.request
from urllib.parse import parse_qs, quote, urlsplit

_URL_RE = re.compile(rb"https?://[\x21-\x7e]+")
_ARTICLE_RE = re.compile(r"/(?:rss/)?articles/([A-Za-z0-9_\-]+)")


def is_google_news(url: str | None) -> bool:
    try:
        host = urlsplit(str(url or "")).netloc.lower()
    except ValueError:
        return False
    return host == "news.google.com" or host.endswith(".news.google.com")


def decode_google_news_url(url: str | None) -> str | None:
    """能离线解出原文 URL 时返回原文 URL，否则返回 None。"""
    if not is_google_news(url):
        return None
    match = _ARTICLE_RE.search(urlsplit(str(url)).path)
    if not match:
        return None
    token = match.group(1)
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
    except (binascii.Error, ValueError):
        return None
    found = _URL_RE.search(raw)
    if not found:
        return None
    candidate = found.group(0).decode("ascii", "ignore")
    # protobuf 尾部可能跟着长度字节/AMP 版本，截到第一个非 URL 安全字符
    candidate = re.split(r"[\x00-\x20\"<>\\^`{|}\xd2]", candidate)[0]
    host = urlsplit(candidate).netloc.lower()
    if not host or "google." in host:
        return None
    return candidate


def link_fields(url: str | None, publisher: str | None = None, publisher_url: str | None = None) -> dict:
    """给 fetch 条目补充的链接溯源字段。"""
    if not is_google_news(url):
        return {"link_status": "direct", "aggregator_url": None,
                "publisher_url": publisher_url or None}
    original = decode_google_news_url(url)
    return {
        "link_status": "resolved" if original else "aggregator",
        "aggregator_url": url,
        "resolved_url": original,
        "publisher_url": publisher_url or None,
        "via": "Google News",
        "publisher": publisher or None,
    }


# --- 联网解析（取证阶段使用）---------------------------------------------------

_SG_RE = re.compile(r'data-n-a-sg="([^"]+)"')
_TS_RE = re.compile(r'data-n-a-ts="([^"]+)"')
BATCH_URL = "https://news.google.com/_/DotsSplashUi/data/batchexecute"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
_CTX = [["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None, None, None, 0, 1],
        "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0]


def _article_id(url: str) -> str | None:
    match = _ARTICLE_RE.search(urlsplit(str(url)).path) if is_google_news(url) else None
    return match.group(1) if match else None


def _signature(art_id: str, url: str, timeout: float) -> tuple[str, str] | None:
    qs = parse_qs(urlsplit(url).query)
    ceid = (qs.get("ceid") or ["US:en"])[0]
    hl, gl = (qs.get("hl") or ["en-US"])[0], (qs.get("gl") or ["US"])[0]
    page = f"https://news.google.com/rss/articles/{art_id}?hl={quote(hl)}&gl={quote(gl)}&ceid={quote(ceid)}"
    req = urllib.request.Request(page, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - 固定 Google 域名
        raw = resp.read(3_000_000)
        if resp.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    html = raw.decode("utf-8", "replace")  # 签名在约 600KB 页面的末尾，只能整页读
    sg, ts = _SG_RE.search(html), _TS_RE.search(html)
    return (sg.group(1), ts.group(1)) if sg and ts else None


def _parse_batch(text: str) -> dict[str, str]:
    """batchexecute 响应 → {请求序号: 原文 URL}。"""
    body = text.split("\n\n", 1)[1] if "\n\n" in text else text
    body = body.lstrip()
    if body.startswith(")]}'"):
        body = body.split("\n", 1)[1] if "\n" in body else body[4:]
    found: dict[str, str] = {}
    for row in json.loads(body):
        if not (isinstance(row, list) and len(row) >= 3 and row[0] == "wrb.fr" and isinstance(row[2], str)):
            continue
        payload = json.loads(row[2])
        if isinstance(payload, list) and len(payload) > 1 and payload[0] == "garturlres":
            req_id = next((str(cell) for cell in reversed(row[3:]) if cell is not None), str(len(found)))
            found[req_id] = payload[1]
    return found


STATS = {"throttled": False}  # 最近一次 resolve_online 是否被 Google 限流中断（写进日志）


def resolve_online(urls: list[str], cache: dict[str, str] | None = None, *, timeout: float = 10.0,
                   interval: float = 0.6, batch: int = 20, backoff: float = 20.0) -> dict[str, str]:
    """把 Google News 跳转链接换成原文 URL，返回 {跳转链接: 原文 URL}；失败的链接不出现在结果里。

    ``cache`` 是跨日持久化的已解析映射（同一跳转链接不重复请求）；``interval`` 控制取签名页的
    节奏，避免 429。任何网络或解析错误都只跳过该链接。
    """
    STATS["throttled"] = False
    cache = cache if cache is not None else {}
    out = {url: cache[url] for url in urls if url in cache}
    pending: list[tuple[str, str, str, str]] = []
    for url in urls:
        art_id = _article_id(url)
        if url in out or not art_id:
            continue
        offline = decode_google_news_url(url)
        if offline:
            out[url] = cache[url] = offline
            continue
        sig = None
        for attempt in range(2):
            try:
                sig = _signature(art_id, url, timeout)
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt == 0:  # 被限流：退避一次再试
                    time.sleep(backoff)
                    continue
                if exc.code == 429:  # 仍被限流：本轮停止解析，剩余链接保持 aggregator
                    STATS["throttled"] = True
                    break
            except Exception:  # noqa: BLE001 - 单条失败不影响其他链接
                pass
            break
        if STATS["throttled"]:
            break
        if sig:
            pending.append((url, art_id, sig[1], sig[0]))
        time.sleep(interval)
    for start in range(0, len(pending), batch):
        chunk = pending[start:start + batch]
        envelopes = [["Fbv4je", json.dumps(["garturlreq", _CTX, art_id, int(ts) if ts.isdigit() else ts, sg],
                                           separators=(",", ":")), None, str(i)]
                     for i, (_url, art_id, ts, sg) in enumerate(chunk)]
        data = f"f.req={quote(json.dumps([envelopes], separators=(',', ':')))}".encode()
        req = urllib.request.Request(BATCH_URL, data=data, headers={
            "User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
        try:
            with urllib.request.urlopen(req, timeout=timeout * 2) as resp:  # noqa: S310
                found = _parse_batch(resp.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001
            continue
        for i, (url, *_rest) in enumerate(chunk):
            original = found.get(str(i))
            if original and urlsplit(original).scheme in ("http", "https") and not is_google_news(original):
                out[url] = cache[url] = original
    return out
