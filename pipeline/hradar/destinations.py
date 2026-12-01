"""东南亚六国目的地航站板（destinations）与 IATA 城市三字码确定性映射。"""

from __future__ import annotations

from collections import Counter
from typing import Any, Mapping

CITY_IATA: dict[str, str] = {
    "富国岛": "PQC", "phu quoc": "PQC",
    "胡志明": "SGN", "西贡": "SGN", "ho chi minh": "SGN", "saigon": "SGN",
    "河内": "HAN", "hanoi": "HAN",
    "岘港": "DAD", "da nang": "DAD", "danang": "DAD",
    "芽庄": "CXR", "nha trang": "CXR",
    "曼谷": "BKK", "bangkok": "BKK",
    "普吉": "HKT", "phuket": "HKT",
    "清迈": "CNX", "chiang mai": "CNX",
    "芭堤雅": "UTP", "pattaya": "UTP",
    "新加坡": "SIN", "singapore": "SIN",
    "雅加达": "CGK", "jakarta": "CGK",
    "巴厘岛": "DPS", "bali": "DPS", "denpasar": "DPS",
    "日惹": "YIA", "yogyakarta": "YIA",
    "泗水": "SUB", "surabaya": "SUB",
    "吉隆坡": "KUL", "kuala lumpur": "KUL",
    "槟城": "PEN", "penang": "PEN",
    "兰卡威": "LGK", "langkawi": "LGK",
    "马尼拉": "MNL", "manila": "MNL",
    "宿务": "CEB", "cebu": "CEB",
    "新山": "JHB", "johor bahru": "JHB", "迪沙鲁": "JHB", "desaru": "JHB",
    "亚庇": "BKI", "kota kinabalu": "BKI", "沙巴": "BKI", "sabah": "BKI",
    "梳邦": "SZB", "subang": "SZB",
    "合艾": "HDY", "hat yai": "HDY",
    "苏梅岛": "USM", "koh samui": "USM",
    "民丹岛": "TNJ", "bintan": "TNJ",
    "棉兰": "KNO", "medan": "KNO",
    "三宝垄": "SRG", "semarang": "SRG",
    "芝卡朗": "CGK", "cikarang": "CGK",
    "长滩岛": "MPH", "boracay": "MPH",
    "金边": "PNH", "phnom penh": "PNH",
    "暹粒": "SAI", "siem reap": "SAI",
    "万象": "VTE", "vientiane": "VTE",
    "琅勃拉邦": "LPQ", "luang prabang": "LPQ",
    "上海": "SHA", "shanghai": "SHA",
    "北京": "BJS", "beijing": "BJS",
    "广州": "CAN", "guangzhou": "CAN",
    "深圳": "SZX", "shenzhen": "SZX",
    "香港": "HKG", "hong kong": "HKG",
    "伦敦": "LON", "london": "LON",
    "巴黎": "PAR", "paris": "PAR",
    "东京": "TYO", "tokyo": "TYO",
}

COUNTRY_IATA: dict[str, str] = {
    "THA": "BKK", "VNM": "SGN", "IDN": "CGK", "MYS": "KUL",
    "SGP": "SIN", "PHL": "MNL", "KHM": "PNH", "LAO": "VTE",
    "MMR": "RGN", "CHN": "SHA", "USA": "USA", "GBR": "LON",
    "FRA": "PAR", "JPN": "TYO", "KOR": "SEL",
}

# 底库 taxonomy.cities 尚未收录、但锦江东南亚拓展高频出现的城市坐标（城市中心近似值）。
CITY_COORDS: dict[str, tuple[float, float]] = {
    "迪沙鲁": (1.5330, 104.2500), "desaru": (1.5330, 104.2500),
    "梳邦": (3.0567, 101.5851), "subang": (3.0567, 101.5851),
    "合艾": (7.0084, 100.4767), "hat yai": (7.0084, 100.4767),
    "民丹岛": (1.0500, 104.4800), "bintan": (1.0500, 104.4800),
    "棉兰": (3.5952, 98.6722), "medan": (3.5952, 98.6722),
    "三宝垄": (-6.9932, 110.4203), "semarang": (-6.9932, 110.4203),
    "芝卡朗": (-6.2550, 107.1480), "cikarang": (-6.2550, 107.1480),
}

ASEAN_CORE: tuple[dict[str, str], ...] = (
    {"iso": "CHN", "zh": "中国内地", "hub_code": "SZX·SHA", "hub_city": "深圳 / 上海", "fx_code": "CNY",
     "default_note": "国内酒管大本营与出海母港：中端房价承压、存量翻牌加速，供应链与轻资产模型向东南亚外溢"},
    {"iso": "VNM", "zh": "越南", "hub_code": "PQC·SGN", "hub_city": "富国岛 / 胡志明", "fx_code": "VND",
     "default_note": "本土财团主导海岛度假签约，胡志明与工业带中端商旅供给不足，翻牌与管理合同空间大"},
    {"iso": "THA", "zh": "泰国", "hub_code": "BKK·HKT", "hub_city": "曼谷 / 普吉", "fx_code": "THB",
     "default_note": "免签与冬春航季托举客流，曼谷外府翻牌竞争加剧，泰南洪涝与用工成本是运营变量"},
    {"iso": "MYS", "zh": "马来西亚", "hub_code": "KUL·PEN", "hub_city": "吉隆坡 / 槟城", "fx_code": "MYR",
     "default_note": "华人商旅与中资产业外溢强，新山—柔佛与吉隆坡中端供给缺口适合合资轻资产切入"},
    {"iso": "IDN", "zh": "印度尼西亚", "hub_code": "CGK·DPS", "hub_city": "雅加达 / 巴厘岛", "fx_code": "IDR",
     "default_note": "东南亚最大单一开发市场，雅加达与二线城市中端供给不足，本土群岛与国际品牌双强"},
    {"iso": "SGP", "zh": "新加坡", "hub_code": "SIN", "hub_city": "新加坡", "fx_code": "SGD",
     "default_note": "高 ADR 与品牌溢价标杆门户，酒店资产交易活跃，承担区域总部与旗舰店背书功能"},
    {"iso": "PHL", "zh": "菲律宾", "hub_code": "MNL·CEB", "hub_city": "马尼拉 / 宿务", "fx_code": "PHP",
     "default_note": "本土商旅与海岛休闲并行，马尼拉外溢城市与长滩岛存在翻牌机会，受机场容量与岛屿物流成本约束"},
)


def city_coords(city: str | None) -> tuple[float, float] | None:
    """补底库未收录城市的坐标，未命中返回 None，交由调用方回退。"""
    text = (city or "").strip().lower()
    if text:
        for token, coords in CITY_COORDS.items():
            if token in text:
                return coords
    return None


def resolve_iata_code(country_iso: str | None, city: str | None = None) -> str:
    """按城市名优先匹配机场三字码，未命中则回退国家门户代码。"""
    text = (city or "").strip().lower()
    if text:
        for token, code in CITY_IATA.items():
            if token in text:
                return code
    iso = (country_iso or "").strip().upper()
    return COUNTRY_IATA.get(iso, iso or "SEA")


def build_destinations(
    stories: list[dict],
    signings: list[dict],
    macro: Mapping[str, Any] | None = None,
) -> list[dict]:
    """确定性汇总东南亚六国目的地航站板数据，驱动前端六国护照条与联动筛选。"""
    fx_by_code = {
        str(row.get("code") or "").upper(): row
        for row in ((macro or {}).get("fx") or [])
        if isinstance(row, Mapping)
    }
    out: list[dict] = []
    for meta in ASEAN_CORE:
        iso = meta["iso"]
        c_stories = [s for s in stories if str(s.get("country_iso") or "").upper() == iso]
        c_signings = [s for s in signings if str(s.get("country_iso") or "").upper() == iso]
        new_rooms = sum(int(s["rooms"]) for s in c_signings if isinstance(s.get("rooms"), int) and s["rooms"] > 0)
        heat = max((int(float(s.get("heat") or 0)) for s in c_stories), default=0)
        groups = Counter(
            g for s in c_stories for g in (s.get("group_names") or []) if isinstance(g, str) and g
        )
        for sg in c_signings:
            gname = sg.get("group_name")
            if isinstance(gname, str) and gname:
                groups[gname] += 1
        top_groups = [name for name, _ in groups.most_common(3)]

        fx_row = fx_by_code.get(meta["fx_code"], {})
        fx_val = fx_row.get("cny_to_local")
        fx_7d = fx_row.get("change_7d_pct")

        if iso == "CHN":
            pulse_label, pulse_signal = ("母港大盘与出海双线", "positive") if c_stories else ("国内大盘跟踪", "neutral")
        elif c_signings and new_rooms >= 500:
            pulse_label, pulse_signal = "大单签约升温", "positive"
        elif any(s.get("category") == "outbound" for s in c_stories):
            pulse_label, pulse_signal = "中资出海活跃", "positive"
        elif c_signings:
            pulse_label, pulse_signal = "签约翻牌活跃", "positive"
        elif any(s.get("factor") in ("cost_fx", "policy_labor") for s in c_stories):
            pulse_label, pulse_signal = "成本要素承压", "mixed"
        elif c_stories:
            pulse_label, pulse_signal = "客流与运营关注", "neutral"
        else:
            pulse_label, pulse_signal = "平稳跟踪", "neutral"

        out.append({
            "iso": iso,
            "zh": meta["zh"],
            "hub_code": meta["hub_code"],
            "hub_city": meta["hub_city"],
            "stories_count": len(c_stories),
            "signings_count": len(c_signings),
            "new_rooms": new_rooms,
            "heat": heat,
            "fx_code": meta["fx_code"],
            "fx_cny_to_local": fx_val,
            "fx_7d_pct": fx_7d,
            "pulse_label": pulse_label,
            "pulse_signal": pulse_signal,
            "top_groups": top_groups,
            "market_note": meta["default_note"],
        })
    return out


def build_country_stats(stories: list[dict], signings: list[dict]) -> dict[str, dict]:
    """按国家汇总故事/签约数与最高热度，供地图国家点与发布回填共用。"""
    stats: dict[str, dict] = {}
    sign_counts = Counter(s.get("country_iso") for s in signings if s.get("country_iso"))
    for story in stories:
        iso = story.get("country_iso")
        if not iso or story.get("is_roundup"):
            continue
        entry = stats.setdefault(iso, {"stories": 0, "signings": 0, "heat": 0})
        entry["stories"] += 1
        entry["signings"] = int(sign_counts.get(iso, 0))
        entry["heat"] = max(entry["heat"], int(float(story.get("heat") or 0)))
    for iso, count in sign_counts.items():
        if iso and iso not in stats:
            stats[iso] = {"stories": 0, "signings": int(count), "heat": 0}
    return stats
