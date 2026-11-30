"""Google News 跳转链接的离线解析（不联网）。

Google News RSS 的条目链接是 ``news.google.com/rss/articles/<id>`` 跳转页，不直接给
原始媒体与原文 URL。旧格式 id 是把原文 URL 用 protobuf 包一层后 base64 编码，可以
离线解出；新格式（``AU_yqL`` 开头）需要访问 Google 接口才能换出原文，这里**不做**
网络解析——解不出就标记 ``link_status=aggregator``，下游据此把证据等级压到 weak。

RSS 条目里的 ``<source url="https://媒体首页">媒体名</source>`` 总是可得，保留为
``publisher`` / ``publisher_url``，至少让读者知道原始媒体是谁。
"""

from __future__ import annotations

import base64
import binascii
import re
from urllib.parse import urlsplit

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
