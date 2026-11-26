"""把 industry/catalog_seed.json 生成为 web/data/catalog.json 契约结构。

底库只存人工核过的原始事实（规模、品牌归属、档次），派生字段
（camp_label、tier_label、pipeline_ratio_pct、brand_count 兜底）一律在此计算，
保证前端拿到的形状稳定、来源可追溯。
"""

from __future__ import annotations

from collections import Counter

from . import config, industry

CAMPS = {"global": "国际巨头", "sea_local": "东南亚主力", "china": "中国出海"}
REQUIRED_TIERS = ("luxury", "upper_upscale", "upscale", "midscale", "economy", "lifestyle", "serviced_apt")
DEFAULT_DATA_NOTE = (
    "规模数据综合各上市集团最新公开年报/季报及 HOTELS Magazine、MKG 公开行业榜单口径，"
    "按财报季复核更新；非上市集团采用官方披露约数并标注。"
)

TIER_LABELS_FALLBACK = {
    "luxury": "奢华",
    "upper_upscale": "高端",
    "upscale": "中高端",
    "midscale": "中端",
    "economy": "经济型",
    "lifestyle": "生活方式",
    "serviced_apt": "服务式公寓",
}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(f"catalog_seed 校验失败：{message}")


def _as_int(value: object) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(round(float(value)))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _clean_iso_list(values: object) -> list[str]:
    result: list[str] = []
    for value in values or []:  # type: ignore[union-attr]
        text = str(value or "").strip().upper()
        if len(text) == 3 and text.isalpha() and text not in result:
            result.append(text)
    return result


def _build_tiers(raw_tiers: list[dict]) -> list[dict]:
    tiers: list[dict] = []
    seen: set[str] = set()
    for index, entry in enumerate(raw_tiers, start=1):
        key = str(entry.get("key") or "").strip()
        _require(bool(key), f"第 {index} 个档次缺少 key")
        _require(key not in seen, f"档次 key 重复：{key}")
        seen.add(key)
        order = _as_int(entry.get("order")) or index
        tiers.append(
            {
                "key": key,
                "label": str(entry.get("label") or TIER_LABELS_FALLBACK.get(key, key)),
                "order": order,
                "adr_band_usd": str(entry.get("adr_band_usd") or ""),
            }
        )
    missing = [key for key in REQUIRED_TIERS if key not in seen]
    _require(not missing, f"缺少品牌档次 {missing}")
    tiers.sort(key=lambda item: item["order"])
    return tiers


def _build_groups(raw_groups: list[dict]) -> list[dict]:
    groups: list[dict] = []
    seen: set[str] = set()
    for entry in raw_groups:
        gid = str(entry.get("id") or "").strip()
        _require(bool(gid), "集团缺少 id")
        _require(gid not in seen, f"集团 id 重复：{gid}")
        seen.add(gid)
        camp = str(entry.get("camp") or "global").strip()
        _require(camp in CAMPS, f"集团 {gid} 的 camp 非法：{camp}")
        rooms = _as_int(entry.get("global_rooms"))
        pipeline = _as_int(entry.get("pipeline_rooms"))
        ratio = entry.get("pipeline_ratio_pct")
        if ratio is None and rooms and pipeline is not None:
            ratio = round(pipeline / rooms * 100.0, 1)
        groups.append(
            {
                "id": gid,
                "name_zh": str(entry.get("name_zh") or gid),
                "name_en": str(entry.get("name_en") or gid),
                "camp": camp,
                "camp_label": CAMPS[camp],
                "hq_country": str(entry.get("hq_country") or ""),
                "hq_iso": str(entry.get("hq_iso") or "").upper(),
                "ticker": str(entry.get("ticker") or "私有"),
                "global_properties": _as_int(entry.get("global_properties")),
                "global_rooms": rooms,
                "pipeline_rooms": pipeline,
                "pipeline_ratio_pct": ratio,
                "sea_presence": str(entry.get("sea_presence") or ""),
                "sea_focus_countries": _clean_iso_list(entry.get("sea_focus_countries")),
                "expansion_model": str(entry.get("expansion_model") or ""),
                "as_of": str(entry.get("as_of") or ""),
                "source": str(entry.get("source") or ""),
                "brand_count": _as_int(entry.get("brand_count")) or 0,
            }
        )
    return groups


def _build_brands(raw_brands: list[dict], groups: list[dict], tiers: list[dict]) -> list[dict]:
    group_map = {group["id"]: group for group in groups}
    tier_map = {tier["key"]: tier for tier in tiers}
    brands: list[dict] = []
    seen: set[str] = set()
    for entry in raw_brands:
        bid = str(entry.get("id") or "").strip()
        _require(bool(bid), "品牌缺少 id")
        _require(bid not in seen, f"品牌 id 重复：{bid}")
        seen.add(bid)
        gid = str(entry.get("group_id") or "").strip()
        _require(gid in group_map, f"品牌 {bid} 指向不存在的集团 {gid!r}")
        tier = str(entry.get("tier") or "").strip()
        _require(tier in tier_map, f"品牌 {bid} 的 tier 非法：{tier!r}")
        group = group_map[gid]
        brands.append(
            {
                "id": bid,
                "name_zh": str(entry.get("name_zh") or entry.get("name_en") or bid),
                "name_en": str(entry.get("name_en") or entry.get("name_zh") or bid),
                "group_id": gid,
                "group_name": group["name_zh"],
                "camp": group["camp"],
                "tier": tier,
                "tier_label": tier_map[tier]["label"],
                "positioning": str(entry.get("positioning") or ""),
                "sea_countries": _clean_iso_list(entry.get("sea_countries")),
                "sea_note": str(entry.get("sea_note") or ""),
            }
        )
    return brands


def build_catalog(seed: dict | None = None, updated_at: str | None = None) -> dict:
    """生成 catalog.json。seed 缺省读 industry/catalog_seed.json。"""
    source = seed if seed is not None else industry.load_catalog_seed()
    _require(isinstance(source, dict), "种子文件必须是 JSON 对象")

    tiers = _build_tiers(source.get("tiers") or [])
    groups = _build_groups(source.get("groups") or [])
    _require(len(groups) >= 16, f"集团数量不足 16 个（当前 {len(groups)}）")
    brands = _build_brands(source.get("brands") or [], groups, tiers)
    _require(len(brands) >= 30, f"品牌数量不足 30 个（当前 {len(brands)}）")

    per_group = Counter(brand["group_id"] for brand in brands)
    for group in groups:
        if not group["brand_count"]:
            group["brand_count"] = per_group.get(group["id"], 0)

    return {
        "schema_version": 1,
        "updated_at": updated_at or str(source.get("updated_at") or "") or config.edition_date_today(),
        "data_note": str(source.get("data_note") or DEFAULT_DATA_NOTE),
        "tiers": tiers,
        "groups": groups,
        "brands": brands,
    }
