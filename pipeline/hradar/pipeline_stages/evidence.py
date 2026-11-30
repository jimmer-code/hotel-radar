"""证据等级与“未披露”措辞的确定性规则（写作阶段使用）。

- 证据等级只按可直达原文的来源计算；Google News 跳转链接未解析出原文时
  不算可直达来源，整簇只剩跳转链接时证据等级一律为 weak。
- “未披露”是对外部事实的断言：只有原始素材里明确写了 undisclosed / 未披露
  等字样才保留；素材没提到时属于抽取不到，应省略而不是写成“未披露”。
"""

from __future__ import annotations

import re
from typing import Any, Iterable
from urllib.parse import urlsplit

AGGREGATOR_HOSTS = ("news.google.com",)
UNDISCLOSED_RE = re.compile(r"未(?:披露|公开|透露|公布|说明|提及)|不详|口径不明")
DISCLOSED_NEGATION_RE = re.compile(
    r"undisclosed|not disclosed|did not disclose|didn't disclose|declined to (?:disclose|reveal|comment)"
    r"|not (?:been )?(?:revealed|made public|announced)|without disclosing|未披露|未公开|未透露|未公布|不予披露|暂未公布",
    re.I,
)
_CLAUSE_RE = re.compile(r"[^，,；;。！!？?]+[，,；;。！!？?]?")


def is_aggregator_url(url: Any) -> bool:
    try:
        host = urlsplit(str(url or "")).netloc.lower()
    except ValueError:
        return False
    return any(host == h or host.endswith("." + h) for h in AGGREGATOR_HOSTS)


def is_direct_item(item: dict) -> bool:
    """条目能否直达原文：非聚合链接，或聚合链接已解析出原文 URL。"""
    if item.get("link_status") == "resolved":
        return True
    return not is_aggregator_url(item.get("url"))


def evidence_level(cluster: dict) -> str:
    items = [it for it in cluster.get("items") or [] if isinstance(it, dict)]
    direct = [it for it in items if is_direct_item(it)]
    if items and not direct:
        return "weak"
    pool = direct or items
    tiers = {str(it.get("tier") or "") for it in pool} or set((cluster.get("tier_counts") or {}).keys())
    names = {str(it.get("source_name") or "") for it in pool}
    count = len(names) if pool else int(cluster.get("source_count") or 0)
    long_text = len(cluster.get("summary") or "") >= 500 or any(len(it.get("summary") or "") >= 350 for it in pool)
    if "T1" in tiers and (count >= 2 or long_text):
        return "strong"
    if "T1" in tiers or ("T2" in tiers and count >= 2) or count >= 4:
        return "moderate"
    return "weak"


def evidence_text(cluster: dict) -> str:
    parts = [str(cluster.get("title") or ""), str(cluster.get("summary") or "")]
    for item in cluster.get("items") or []:
        if isinstance(item, dict):
            parts.extend([str(item.get("title") or ""), str(item.get("summary") or "")])
    return " ".join(parts)


def undisclosed_supported(evidence: str) -> bool:
    return bool(DISCLOSED_NEGATION_RE.search(evidence or ""))


def strip_unsupported_undisclosed(text: Any, evidence: str) -> str:
    """删掉素材不支持的“X 未披露”分句；素材明确写了未披露时原样返回。"""
    value = str(text or "")
    if not value or not UNDISCLOSED_RE.search(value) or undisclosed_supported(evidence):
        return value
    clauses = [c for c in _CLAUSE_RE.findall(value) if c.strip()]
    kept = [c for c in clauses if not UNDISCLOSED_RE.search(c)]
    if not kept:
        return value
    out = "".join(kept).strip()
    if out and out[-1] in "，,；;" and value.rstrip()[-1:] in "。.":
        out = out[:-1] + "。"
    elif out and out[-1] in "，,；;":
        out = out[:-1]
    return out


def clean_fact_list(values: Iterable[Any], evidence: str) -> list[str]:
    out: list[str] = []
    for value in values or []:
        text = str(value or "").strip()
        if not text:
            continue
        if UNDISCLOSED_RE.search(text) and not undisclosed_supported(evidence):
            cleaned = strip_unsupported_undisclosed(text, evidence)
            if cleaned == text or not cleaned:
                continue
            text = cleaned
        out.append(text)
    return out
