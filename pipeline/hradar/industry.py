"""行业配置读取与实体识别：sources / taxonomy / catalog_seed / prompts。

实体识别（集团、品牌、城市坐标）全部走确定性字典匹配，不交给大模型推理。
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from . import config

_JSON_CACHE: dict[str, tuple[float, object]] = {}
_CJK_RE = re.compile(r"[\u3400-\u9fff]")
_ASCII_ALIAS_RE: dict[str, re.Pattern[str]] = {}

_UNKNOWN_CITY_KEYS = {"", "n/a", "na", "none", "null", "undefined", "未知", "不详", "-"}


# --- 基础读取 ---------------------------------------------------------------

def _load_json(path: Path) -> dict:
    stat = path.stat()
    cached = _JSON_CACHE.get(str(path))
    if cached and cached[0] == stat.st_mtime:
        return cached[1]  # type: ignore[return-value]
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    _JSON_CACHE[str(path)] = (stat.st_mtime, payload)
    return payload


def load_sources() -> list[dict]:
    """读取全部信息源（含 enabled=false 的），字段补默认值。"""
    payload = _load_json(config.INDUSTRY_DIR / "sources.json")
    raw = payload.get("sources", []) if isinstance(payload, dict) else payload
    sources: list[dict] = []
    for entry in raw:
        if not isinstance(entry, dict) or not entry.get("url"):
            continue
        sources.append(
            {
                "id": str(entry.get("id") or entry["url"]),
                "name": str(entry.get("name") or entry.get("id") or entry["url"]),
                "kind": str(entry.get("kind") or "rss"),
                "url": str(entry["url"]).strip(),
                "tier": str(entry.get("tier") or "T2").upper(),
                "lang": str(entry.get("lang") or "en"),
                "owner_entity": str(entry.get("owner_entity") or ""),
                "focus": str(entry.get("focus") or ""),
                "enabled": bool(entry.get("enabled", True)),
            }
        )
    return sources


def load_taxonomy() -> dict:
    """读取行业实体底库（groups / cities / countries / factors 等）。"""
    return _load_json(config.INDUSTRY_DIR / "taxonomy.json")


def load_catalog_seed() -> dict:
    """读取集团规模与品牌矩阵底库种子。"""
    return _load_json(config.INDUSTRY_DIR / "catalog_seed.json")


def load_prompt(name: str) -> tuple[str, str]:
    """读取提示词正文与 sha256 前 12 位，供版次留痕。name 可带或不带 .md。"""
    stem = name[:-3] if name.endswith(".md") else name
    if not stem or "/" in stem or "\\" in stem:
        raise ValueError(f"非法提示词名: {name!r}")
    path = config.PROMPTS_DIR / f"{stem}.md"
    if not path.is_file():
        raise FileNotFoundError(f"提示词不存在: {path}")
    text = path.read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    return text, digest


# --- 文本处理 ---------------------------------------------------------------

def _norm(text: str) -> str:
    """NFKC 归一 + 小写 + 压缩空白，去掉常见分隔噪声。"""
    value = unicodedata.normalize("NFKC", str(text or "")).lower()
    value = value.replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", value).strip()


def _alias_pattern(alias: str) -> re.Pattern[str]:
    pattern = _ASCII_ALIAS_RE.get(alias)
    if pattern is None:
        pattern = re.compile(r"(?<![0-9a-z])" + re.escape(alias) + r"(?![0-9a-z])")
        _ASCII_ALIAS_RE[alias] = pattern
    return pattern


def _find_alias(haystack: str, alias: str) -> int:
    """返回别名在已归一文本中最先出现的位置；未命中返回 -1。

    中文用子串匹配；拉丁字母要求两侧不是字母数字，避免 minor/ministry、
    hyatt/hyatts 之类的误命中。
    """
    alias = _norm(alias)
    if not alias:
        return -1
    if _CJK_RE.search(alias):
        return haystack.find(alias)
    match = _alias_pattern(alias).search(haystack)
    return match.start() if match else -1


# --- 城市坐标 ---------------------------------------------------------------

def _city_names(entry: dict) -> list[str]:
    names = [entry.get("name", ""), entry.get("name_zh", "")]
    names.extend(entry.get("aliases") or [])
    return [name for name in names if isinstance(name, str) and name.strip()]


def _city_index(taxonomy: dict) -> tuple[dict[str, tuple[float, float]], list[tuple[str, float, float]]]:
    exact: dict[str, tuple[float, float]] = {}
    fuzzy: list[tuple[str, float, float]] = []
    for entry in taxonomy.get("cities", []):
        try:
            lat = float(entry["lat"])
            lng = float(entry["lng"])
        except (KeyError, TypeError, ValueError):
            continue
        for name in _city_names(entry):
            key = _norm(name)
            if key in _UNKNOWN_CITY_KEYS:
                continue
            exact.setdefault(key, (lat, lng))
            fuzzy.append((key, lat, lng))
    fuzzy.sort(key=lambda item: len(item[0]), reverse=True)
    return exact, fuzzy


def _country_index(taxonomy: dict) -> dict[str, tuple[float, float]]:
    index: dict[str, tuple[float, float]] = {}
    for entry in taxonomy.get("countries", []):
        try:
            index[str(entry["iso"]).upper()] = (float(entry["lat"]), float(entry["lng"]))
        except (KeyError, TypeError, ValueError):
            continue
    return index


def resolve_city_coords(
    country_iso: str | None,
    city: str | None,
    taxonomy: dict | None = None,
) -> tuple[float | None, float | None]:
    """把「国家 ISO + 城市名」解析成坐标。

    先按城市别名精确匹配，再按最长别名做子串匹配（可吞掉
    "Bangkok, Thailand" 这类复合串），最后退到国家质心。都没有则 (None, None)。
    """
    tax = taxonomy if taxonomy is not None else load_taxonomy()
    iso = (country_iso or "").strip().upper() or None

    city_key = _norm(city or "")
    if city_key and city_key not in _UNKNOWN_CITY_KEYS:
        exact, fuzzy = _city_index(tax)
        hit = exact.get(city_key)
        if hit is None:
            for alias, lat, lng in fuzzy:
                if len(alias) < (2 if _CJK_RE.search(alias) else 4):
                    continue
                if alias in city_key:
                    hit = (lat, lng)
                    break
        if hit is not None:
            return hit[0], hit[1]

    if iso:
        hit = _country_index(tax).get(iso)
        if hit is not None:
            return hit[0], hit[1]
    return None, None


# --- 集团与品牌识别 ---------------------------------------------------------

def match_group_and_brands(
    text: str,
    taxonomy: dict | None = None,
) -> tuple[list[str], list[str]]:
    """从标题/正文中识别集团 id 与品牌名。

    返回 (group_ids, brand_names)，均按首次出现位置排序；group_ids 已去重，
    brand_names 为底库中的规范名（英文优先，中文品牌用规范中文名）。

    宁可漏判也不错判：别名表刻意不含 minor、archipelago、central 这类
    常用英文词/易混主体，避免把「Ministry of Tourism」记成美诺。
    """
    tax = taxonomy if taxonomy is not None else load_taxonomy()
    haystack = _norm(text)
    if not haystack:
        return [], []

    group_hits: dict[str, int] = {}
    for group in tax.get("groups", []):
        gid = group.get("id")
        if not gid:
            continue
        positions = [_find_alias(haystack, alias) for alias in group.get("aliases", [])]
        found = [pos for pos in positions if pos >= 0]
        if found:
            group_hits[str(gid)] = min(found)

    brand_hits: dict[str, tuple[int, str]] = {}
    for group in tax.get("groups", []):
        gid = str(group.get("id") or "")
        for brand in group.get("brands", []) or []:
            bid = str(brand.get("id") or "")
            if not bid:
                continue
            aliases = list(brand.get("aliases") or [])
            aliases.extend([brand.get("name", ""), brand.get("name_zh", "")])
            found = [pos for pos in (_find_alias(haystack, alias) for alias in aliases) if pos >= 0]
            if not found:
                continue
            pos = min(found)
            name = str(brand.get("name") or brand.get("name_zh") or bid)
            if bid not in brand_hits or pos < brand_hits[bid][0]:
                brand_hits[bid] = (pos, name)
            if gid and gid not in group_hits:
                group_hits[gid] = pos
            elif gid and gid in group_hits:
                group_hits[gid] = min(group_hits[gid], pos)

    groups = [gid for gid, _ in sorted(group_hits.items(), key=lambda item: item[1])]
    brands = [name for _, name in sorted(brand_hits.values(), key=lambda item: item[0])]
    return groups, brands
