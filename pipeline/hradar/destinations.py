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

ASEAN_CORE: tuple[dict[str, str], ...] = (
    {"iso": "CHN", "zh": "中国内地", "hub_code": "SZX·SHA", "hub_city": "深圳 / 上海", "fx_code": "CNY",
     "default_note": "国内酒管大本营与出海母港：ADR 承压倒逼品质升级与存量整合，加速向东南亚输出供应链与轻资产模型"},
    {"iso": "VNM", "zh": "越南", "hub_code": "PQC·SGN", "hub_city": "富国岛 / 胡志明", "fx_code": "VND",
     "default_note": "头部本土财团主导海岛度假大单，工业带中端商旅供给存在结构性缺口"},
    {"iso": "THA", "zh": "泰国", "hub_code": "BKK·HKT", "hub_city": "曼谷 / 普吉", "fx_code": "THB",
     "default_note": "中泰免签与冬春航季托举客流，翻牌改造与生活方式潮牌竞争加剧"},
    {"iso": "MYS", "zh": "马来西亚", "hub_code": "KUL·PEN", "hub_city": "吉隆坡 / 槟城", "fx_code": "MYR",
     "default_note": "华人商旅与中资产业外溢强，成为中国连锁酒管合资轻资产出海首选门户"},
    {"iso": "IDN", "zh": "印度尼西亚", "hub_code": "CGK·DPS", "hub_city": "雅加达 / 巴厘岛", "fx_code": "IDR",
     "default_note": "东南亚最大单一开发市场，雅高与本土群岛集团双强领跑中端与经济型"},
    {"iso": "SGP", "zh": "新加坡", "hub_code": "SIN", "hub_city": "新加坡", "fx_code": "SGD",
     "default_note": "高 ADR 与亚太品牌溢价标杆门户，区域集团借旗舰店建立全东南亚背书"},
    {"iso": "PHL", "zh": "菲律宾", "hub_code": "MNL·CEB", "hub_city": "马尼拉 / 宿务", "fx_code": "PHP",
     "default_note": "本土商旅与海岛休闲并行，国际精选服务品牌借会员体系加速翻牌渗透"},
)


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
