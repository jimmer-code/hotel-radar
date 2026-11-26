"""旅界雷达（hotel-radar）每日情报流水线。

确定性数据（汇率、签约计数、地图坐标、热度趋势）一律在 Python 侧算好，
LLM 只负责选题判断与简体中文写作。

本模块还提供跨阶段共用的纯函数与行业底库视图（文本清洗、双语分词、
TF-IDF 用的日期工具、`TaxonomyView`），保持零第三方依赖。
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

__version__ = "0.1.0"

SEA_ISO = {"THA", "VNM", "IDN", "MYS", "SGP", "PHL", "KHM", "LAO", "MMR", "BRN", "TLS"}
TIER_WEIGHT = {"T1": 3.0, "T2": 2.0, "T3": 1.0}
STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "will", "has", "have",
    "its", "new", "says", "said", "after", "over", "more", "than", "amid", "about",
    "hotel", "hotels", "hospitality", "group", "groups", "brand", "brands", "report",
    "news", "week", "year", "today", "their", "they", "are", "was", "were", "been",
}
_WORD_RE = re.compile(r"[a-z][a-z0-9&'\-]*", re.I)
_CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
_TAG_RE = re.compile(r"<[^>]+>")


# ---------- 文本与日期 ----------
def clean_text(text: Any) -> str:
    body = _TAG_RE.sub(" ", html.unescape(str(text or "")))
    return re.sub(r"\s+", " ", body).strip()


def first_value(data: Mapping, keys: Iterable[str], default: Any = None) -> Any:
    for key in keys:
        value = data.get(key)
        if value not in (None, "", [], {}):
            return value
    return default


def as_list(value: Any, key_field: str = "id") -> list:
    """把 dict / list / 标量统一成列表；dict 映射转成带 id 的记录。"""
    if isinstance(value, Mapping):
        out = []
        for key, val in value.items():
            if isinstance(val, Mapping):
                item = dict(val)
                item.setdefault(key_field, key)
                out.append(item)
            else:
                out.append({key_field: key, "name": val})
        return out
    return list(value) if isinstance(value, (list, tuple)) else []


def slugify(text: str, fallback: str = "item") -> str:
    part = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return part[:48] or fallback


def tokenize(text: str) -> list[str]:
    """英文词元 + 中文双字词元，去掉停用词与过短噪音；轻量去复数。"""
    body = clean_text(text).lower()
    words = [
        w[:-1] if len(w) > 4 and w.endswith("s") else w
        for w in _WORD_RE.findall(body) if len(w) > 2 and w not in STOPWORDS
    ]
    for run in _CJK_RE.findall(body):
        words.append(run) if len(run) <= 2 else words.extend(run[i:i + 2] for i in range(len(run) - 1))
    return words


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def parse_ts(value: Any) -> datetime | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        parsed = None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d %b %Y %H:%M"):
            try:
                parsed = datetime.strptime(raw, fmt)
                break
            except ValueError:
                continue
    return parsed if parsed is None or parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def iso_utc(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z") if dt else None


def number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# ---------- 行业底库视图 ----------
class TaxonomyView:
    """对 industry/taxonomy.json 的容错只读视图（字段命名不完全确定也能跑）。"""

    def __init__(self, taxonomy: Any = None):
        raw = taxonomy if isinstance(taxonomy, Mapping) else {}
        self.raw = raw
        self.countries = [c for c in (self._country(d) for d in as_list(
            first_value(raw, ("countries", "markets", "country_list", "destinations")), "iso"
        ) if isinstance(d, Mapping)) if c]
        self.cities = [c for c in (self._city(d) for d in as_list(
            first_value(raw, ("cities", "key_cities", "destinations")), "name"
        ) if isinstance(d, Mapping)) if c]
        group_rows = [d for d in as_list(first_value(raw, ("groups", "hotel_groups", "chains")), "id")
                      if isinstance(d, Mapping)]
        self.groups = []
        brands = []
        for row in group_rows:
            group = self._entity(row)
            if not group:
                continue
            self.groups.append(group)
            for brand_row in as_list(row.get("brands")):
                if isinstance(brand_row, Mapping):
                    brand = self._entity(brand_row)
                    if brand:
                        brand["group_id"] = group["id"]
                        brands.append(brand)
        for brand_row in as_list(first_value(raw, ("brands", "hotel_brands"))):
            if isinstance(brand_row, Mapping):
                brand = self._entity(brand_row)
                if brand:
                    brands.append(brand)
        self.brands = brands
        self._country_ix = {c["iso"]: c for c in self.countries}
        self._group_ix = {g["id"]: g for g in self.groups}
        self._brand_ix = {b["id"]: b for b in self.brands}
        self._build_aliases()

    @staticmethod
    def _city(d: Mapping, fallback_iso: str | None = None) -> dict | None:
        name = first_value(d, ("name_zh", "zh", "name", "city", "en", "name_en"))
        if not name:
            return None
        aliases = {str(name)} | {
            str(d[k]) for k in ("name_zh", "zh", "name", "city", "en", "name_en") if d.get(k)
        }
        aliases.update(str(alias) for alias in as_list(d.get("aliases")) if isinstance(alias, str))
        return {
            "iso": str(first_value(d, ("iso", "country_iso", "country"), fallback_iso or "")).upper() or None,
            "name": str(name), "aliases": sorted(aliases),
            "lat": number(first_value(d, ("lat", "latitude"))),
            "lng": number(first_value(d, ("lng", "lon", "longitude"))),
        }

    @staticmethod
    def _country(d: Mapping) -> dict | None:
        iso = str(first_value(d, ("iso", "iso3", "code", "country_iso"), "")).upper()
        if len(iso) != 3:
            return None
        cities = [c for c in (TaxonomyView._city(raw, iso) for raw in as_list(
            first_value(d, ("cities", "key_cities"), [])
        ) if isinstance(raw, (Mapping, str))) if c]
        region = str(d.get("region") or "").lower()
        zh = str(first_value(d, ("zh", "name_zh", "name", "label"), iso))
        en = str(first_value(d, ("en", "name_en", "english_name"), ""))
        aliases = {zh, en} | {str(alias) for alias in as_list(d.get("aliases")) if isinstance(alias, str)}
        return {
            "iso": iso, "zh": zh, "en": en,
            "sea": bool(d.get("sea")) or iso in SEA_ISO or region in {"sea", "southeast_asia", "asean"},
            "cities": cities, "aliases": sorted(alias for alias in aliases if alias),
            "lat": number(first_value(d, ("lat", "latitude", "centroid_lat"))),
            "lng": number(first_value(d, ("lng", "lon", "longitude", "centroid_lng"))),
        }

    @staticmethod
    def _entity(d: Mapping) -> dict | None:
        name_zh = first_value(d, ("name_zh", "zh", "label", "name"))
        name_en = first_value(d, ("name_en", "en", "english_name", "name"))
        eid = first_value(d, ("id", "key", "slug", "code")) or slugify(str(name_en or name_zh or ""), "")
        if not eid:
            return None
        aliases: set = set()
        for value in (eid, name_zh, name_en, d.get("aliases"), d.get("alias")):
            for alias in value if isinstance(value, (list, tuple)) else [value]:
                if isinstance(alias, str) and alias.strip():
                    aliases.add(alias.strip())
                    stripped = re.sub(r"(国际|集团|酒店集团|酒店管理|酒店)$", "", alias.strip())
                    if len(stripped) >= 2:
                        aliases.add(stripped)
        return {
            "id": str(eid).lower(), "name_zh": str(name_zh or name_en or eid),
            "name_en": str(name_en or name_zh or eid), "camp": d.get("camp"), "tier": d.get("tier"),
            "hq_iso": str(first_value(d, ("hq_iso", "hq_country_iso", "origin_iso", "hq_country"), "") or "").upper() or None,
            "group_id": str(d.get("group_id") or "").lower() or None, "aliases": sorted(aliases),
        }

    def _build_aliases(self) -> None:
        self._name_aliases, self._city_aliases, self._country_aliases = [], [], []
        for kind, entries in (("group", self.groups), ("brand", self.brands)):
            for entry in entries:
                for alias in entry["aliases"]:
                    key = alias.lower()
                    if len(key) >= 2 and (len(key) >= 4 or _CJK_RE.search(key)):
                        self._name_aliases.append((key, kind, entry["id"]))
        for country in self.countries:
            for city in country["cities"]:
                for alias in city["aliases"]:
                    key = alias.lower()
                    if len(key) >= 2 and (len(key) >= 4 or _CJK_RE.search(key)):
                        self._city_aliases.append((key, country["iso"], city["name"], city["lat"], city["lng"]))
            for alias in country.get("aliases") or (country["zh"], country["en"]):
                if alias:
                    self._country_aliases.append((alias.lower(), country["iso"]))
        for city in self.cities:
            for alias in city["aliases"]:
                key = alias.lower()
                if len(key) >= 2 and (len(key) >= 4 or _CJK_RE.search(key)):
                    self._city_aliases.append((key, city["iso"], city["name"], city["lat"], city["lng"]))
        for rows in (self._name_aliases, self._city_aliases, self._country_aliases):
            rows.sort(key=lambda row: -len(row[0]))

    def country_zh(self, iso: str | None) -> str | None:
        entry = self._country_ix.get(str(iso or "").upper())
        return entry["zh"] if entry else None

    def is_sea(self, iso: str | None) -> bool:
        code = str(iso or "").upper()
        entry = self._country_ix.get(code)
        return bool(entry["sea"]) if entry else code in SEA_ISO

    def country_coords(self, iso: str | None) -> tuple[float | None, float | None]:
        entry = self._country_ix.get(str(iso or "").upper())
        return (entry["lat"], entry["lng"]) if entry else (None, None)

    def group(self, gid: str | None) -> dict | None:
        return self._group_ix.get(str(gid or "").lower())

    def brand(self, bid: str | None) -> dict | None:
        return self._brand_ix.get(str(bid or "").lower())

    def scan_names(self, text: str) -> tuple[set, set]:
        body = clean_text(text).lower()
        groups = {eid for alias, kind, eid in self._name_aliases if kind == "group" and alias in body}
        brands = {eid for alias, kind, eid in self._name_aliases if kind == "brand" and alias in body}
        return groups, brands

    def find_city(self, text: str) -> tuple[str | None, str | None, float | None, float | None]:
        body = clean_text(text).lower()
        for alias, iso, name, lat, lng in self._city_aliases:
            if alias in body:
                return iso, name, lat, lng
        return None, None, None, None

    def find_country(self, text: str) -> str | None:
        body = clean_text(text).lower()
        return next((iso for alias, iso in self._country_aliases if alias in body), None)

    def canonical(self, kind: str, value: Any) -> str | None:
        raw = str(value or "").strip().lower()
        if not raw:
            return None
        index = self._group_ix if kind == "group" else self._brand_ix
        if raw in index:
            return raw
        return next((eid for alias, k, eid in self._name_aliases if k == kind and alias == raw), raw)


def unpack_matches(result: Any) -> tuple[set, set]:
    """兼容 industry.match_group_and_brands 的多种返回形状。"""
    groups: list = []
    brands: list = []

    def add(bucket: list, value: Any) -> None:
        if isinstance(value, Mapping):
            value = first_value(value, ("id", "key", "slug", "name"))
        if isinstance(value, str) and value.strip():
            bucket.append(value.strip().lower())

    if isinstance(result, Mapping):
        for key in ("groups", "group_ids", "group", "matched_groups"):
            for value in as_list(result.get(key)):
                add(groups, value)
        for key in ("brands", "brand_ids", "brand", "matched_brands"):
            for value in as_list(result.get(key)):
                add(brands, value)
    elif isinstance(result, (tuple, list)):
        if len(result) == 2 and all(isinstance(x, (list, tuple, set)) for x in result):
            for value in result[0]:
                add(groups, value)
            for value in result[1]:
                add(brands, value)
        else:
            for value in result:
                add(groups, value)
    return set(groups), set(brands)


__all__ = [
    "__version__", "SEA_ISO", "TIER_WEIGHT", "clean_text", "first_value", "as_list",
    "slugify", "tokenize", "jaccard", "parse_ts", "iso_utc", "number",
    "TaxonomyView", "unpack_matches",
]
