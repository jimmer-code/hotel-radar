"""标题地理归属的客源国识别。

“越南、中国客源占入境游客过半”“Vietnam, China account for over half of tourist
arrivals”里出现的国家是**客源国**，不是事件发生地。原先按别名表顺序取第一个
国家，会把柬埔寨入境旅游报道误标成越南。这里先识别客源国提及，再决定能否从
标题确定事件地；确定不了就返回“无法判断”，交给正文或留空，不猜。
"""

from __future__ import annotations

import re
from typing import Any

from . import clean_text

# 国家名后紧跟这些词时，该国是客源/来源市场
_SOURCE_FOLLOW_RE = re.compile(
    r"^(?:tourists?|visitors?|travell?ers?|holidaymakers?|guests?|markets?|nationals?"
    r"|account(?:s|ed)?\s+for|make\s+up|made\s+up|客源|游客|旅客|市场|占)",
    re.I,
)
_JOINER_RE = re.compile(r"^(?:\s|,|，|、|与|和|及|and|&|/)+", re.I)


def country_mentions(text: str, view: Any) -> list[tuple[int, int, str]]:
    """返回标题中所有国家提及 ``(start, end, iso)``，重叠时保留更长的别名。"""
    body = clean_text(text).lower()
    found: list[tuple[int, int, str]] = []
    for alias, iso in getattr(view, "_country_aliases", []) or []:
        if not alias:
            continue
        for match in re.finditer(re.escape(alias), body):
            found.append((match.start(), match.end(), iso))
    found.sort(key=lambda m: (m[0], -(m[1] - m[0])))
    kept: list[tuple[int, int, str]] = []
    for mention in found:
        if kept and mention[0] < kept[-1][1]:
            continue
        kept.append(mention)
    return kept


def _is_source_mention(body: str, end: int, mentions: list[tuple[int, int, str]]) -> bool:
    tail = body[end:end + 40]
    for _ in range(4):  # 跳过连接词与并列的其他国家名，如“越南与中国客源”
        tail = _JOINER_RE.sub("", tail)
        nxt = next((m for m in mentions if body[m[0]:m[1]] and tail.startswith(body[m[0]:m[1]])), None)
        if not nxt:
            break
        tail = tail[nxt[1] - nxt[0]:]
    return bool(_SOURCE_FOLLOW_RE.match(tail.lstrip()))


def title_destination(title: str, view: Any) -> tuple[set[str], str | None]:
    """返回 ``(标题中的客源国集合, 可确定的事件国 ISO 或 None)``；无客源国表述时集合为空。"""
    body = clean_text(title).lower()
    mentions = country_mentions(title, view)
    sources = {iso for _start, end, iso in mentions if _is_source_mention(body, end, mentions)}
    if not sources:
        return set(), None
    destinations = {iso for _s, _e, iso in mentions} - sources
    return sources, (next(iter(destinations)) if len(destinations) == 1 else None)
