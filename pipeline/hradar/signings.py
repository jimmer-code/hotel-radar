"""签约台账的收录范围与事件级去重（纯函数：不读写文件、不联网、不调 LLM）。

收录范围（见 docs/data-contract.md §3）：
- 只收东南亚 11 国（东盟 10 国 + 东帝汶）的项目；
- 只收单个、具体的签约 / 开业 / 翻牌 / 合资 / 交易事件；集团组合规模、
  年度开业计划、战略表述、股权挂牌、多城市打包口径都不是离散事件。

事件去重：同一酒店/同一交易会被不同媒体、不同日期、不同 Google News 跳转链接
反复报道。去重不看记录 id，而看事件指纹：国家、城市、集团、品牌、酒店名、
房量、事件类型、日期邻近性；``canonical_id`` 可人工指定同一事件，
``event_key``（14 天事件记忆）相同也视为同一事件。
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Iterable
from urllib.parse import urlsplit

SEA_ISOS = frozenset({"BRN", "KHM", "IDN", "LAO", "MYS", "MMR", "PHL", "SGP", "THA", "TLS", "VNM"})
LEDGER_ACTIONS = frozenset({"signing", "opening", "conversion", "jv", "acquisition"})
DUP_WINDOW_DAYS = 21
ROOM_TOLERANCE = 0.03
PLACEHOLDERS = frozenset({"", "未披露", "待核实", "品牌待核实", "未知", "unknown", "n/a", "none", "null", "—", "-"})
MULTI_CITY_MARKERS = ("/", "／", "及", "、", "多城", "全国", "各地", "一二线", "多国")
# 组合规模、计划清单、股权挂牌：天然不是“一家酒店的一次签约/开业”
PORTFOLIO_RE = re.compile(
    r"(?:运营|在营|拥有|旗下|管理)(?:超过|逾|约|近)?\s*\d[\d,]*\s*家"
    r"|开业计划|开业规划|开业清单|年度计划|储备项目|\bpipeline of\b|\bportfolio of\b|opening plans?"
    r"|挂牌|股权转让|拟出售|寻求出售|公开招标|\d+\s*个国家",
    re.I,
)
# 战略表述：没有房量、也不是单一物业时才判为非离散事件
STRATEGY_RE = re.compile(r"战略|布局|推进|发力|加速|持续签约|拓展|下沉|统筹|轻改|焕新|扩张计划")
ACTION_FAMILY = {"signing": "deal", "jv": "deal", "opening": "opening", "conversion": "conversion",
                 "acquisition": "acquisition"}
_BRAND_STOP = {"by", "the", "and", "of", "hotel", "hotels", "resort", "resorts", "collection", "group",
               "hilton", "marriott", "hyatt", "accor", "ihg", "wyndham", "international", "&"}
_TEXT_STOP = {"酒店", "开业", "签约", "客房", "集团", "品牌", "项目", "新开", "首家", "首店", "宣布", "正式",
              "间客", "共有", "合计", "落地", "旗下", "店在", "在当", "当地"}
_LATIN_RE = re.compile(r"[a-z][a-z0-9'’\-]{2,}")
_BRAND_WORD_RE = re.compile(r"[a-z][a-z0-9'’\-]+")  # 品牌词允许两字母（JW、SO）
_CJK_RE = re.compile(r"[一-鿿]+")


def _text(value: Any) -> str:
    return str(value or "").strip()


def load_overrides(path: Any = None) -> list[dict]:
    """读取 industry/signing_overrides.json；文件缺失或损坏时返回空表（不阻断流水线）。"""
    import json
    from pathlib import Path

    if path is None:
        from . import config
        path = config.INDUSTRY_DIR / "signing_overrides.json"
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = payload.get("overrides") if isinstance(payload, dict) else None
    return [row for row in rows or [] if isinstance(row, dict)]


def is_placeholder(value: Any) -> bool:
    return _text(value).lower() in PLACEHOLDERS


def _iso(row: dict) -> str:
    return _text(row.get("country_iso")).upper()


def _day(row: dict) -> date | None:
    try:
        return date.fromisoformat(_text(row.get("date"))[:10])
    except ValueError:
        return None


def _rooms(row: dict) -> int | None:
    value = row.get("rooms")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        return None
    return int(value)


def _group(row: dict) -> str | None:
    gid = _text(row.get("group_id")).lower()
    return None if is_placeholder(gid) else gid


def _norm_city(value: Any) -> str:
    return re.sub(r"[\s·•・,，()（）]+", "", _text(value).lower())


def is_multi_city(city: Any) -> bool:
    text = _text(city)
    return bool(text) and any(marker in text for marker in MULTI_CITY_MARKERS)


def ledger_rejection(row: dict) -> str | None:
    """返回不收录的原因；可收录时返回 None。"""
    if not isinstance(row, dict):
        return "不是对象"
    iso = _iso(row)
    if iso not in SEA_ISOS:
        return f"非东南亚项目（{iso or '国家缺失'}）"
    action = _text(row.get("action")).lower()
    if action not in LEDGER_ACTIONS:
        return f"事件类型 {action or '缺失'} 不在签约/开业/翻牌/合资/交易范围"
    if is_multi_city(row.get("city")):
        return f"城市口径 {row.get('city')!r} 是多城市/全国汇总，不是单一事件"
    body = " ".join(_text(row.get(k)) for k in ("summary", "hotel_name", "brand"))
    if PORTFOLIO_RE.search(body):
        return "组合规模、开业计划或股权挂牌，不是离散签约/开业事件"
    props = row.get("properties_count")
    props = int(props) if isinstance(props, (int, float)) and not isinstance(props, bool) and props > 0 else None
    if action == "opening" and props and props > 3:
        return f"单条开业记录涉及 {props} 家物业，疑似把组合规模当成开业"
    rooms = _rooms(row)
    if rooms and props and rooms / props < 15:
        return f"房量 {rooms} 与物业数 {props} 不匹配，疑似错抽"
    if STRATEGY_RE.search(body) and not rooms and props != 1:
        return "战略/布局表述，缺少具体项目与房量"
    return None


def _brand_tokens(row: dict) -> set[str]:
    raw = _text(row.get("brand"))
    if is_placeholder(raw):
        return set()
    tokens: set[str] = set()
    for part in re.split(r"[/／、,，;；|]+", raw.lower()):
        words = {w for w in _BRAND_WORD_RE.findall(part) if w not in _BRAND_STOP}
        tokens |= words
        cjk = "".join(_CJK_RE.findall(part))
        if len(cjk) >= 2:
            tokens.add(cjk)
    return tokens


def _bigrams(text: str, cities: Iterable[str]) -> set[str]:
    for city in cities:
        if city:
            text = text.replace(city, " ")
    grams: set[str] = set()
    for run in _CJK_RE.findall(text):
        grams.update(run[i:i + 2] for i in range(len(run) - 1))
    grams.update(w for w in _LATIN_RE.findall(text.lower()) if w not in _BRAND_STOP)
    return grams - _TEXT_STOP


def _name_overlap(a: dict, b: dict) -> float:
    cities = [_text(a.get("city")), _text(b.get("city")), _text(a.get("country_zh")), _text(b.get("country_zh"))]
    ga = _bigrams(" ".join(_text(a.get(k)) for k in ("hotel_name", "summary")), cities)
    gb = _bigrams(" ".join(_text(b.get(k)) for k in ("hotel_name", "summary")), cities)
    common = ga & gb
    if len(common) < 3:
        return 0.0
    return len(common) / max(1, min(len(ga), len(gb)))


def _city_compatible(a: dict, b: dict) -> bool:
    ca, cb = _norm_city(a.get("city")), _norm_city(b.get("city"))
    return not ca or not cb or ca in cb or cb in ca


def _action_compatible(a: dict, b: dict) -> bool:
    fa = ACTION_FAMILY.get(_text(a.get("action")).lower(), "other")
    fb = ACTION_FAMILY.get(_text(b.get("action")).lower(), "other")
    if fa == fb:
        return True
    ra, rb = _rooms(a), _rooms(b)
    return {fa, fb} == {"opening", "conversion"} and bool(ra and rb and ra == rb)


def event_fingerprint(row: dict) -> str:
    """可读的事件指纹（国家|城市|集团|品牌|事件类型|房量），用于日志与人工复核。"""
    brand = "+".join(sorted(_brand_tokens(row))) or "-"
    family = ACTION_FAMILY.get(_text(row.get("action")).lower(), "other")
    return "|".join([_iso(row) or "-", _norm_city(row.get("city")) or "-", _group(row) or "-", brand,
                     family, str(_rooms(row) or "-")])


def same_event(a: dict, b: dict, window_days: int = DUP_WINDOW_DAYS) -> bool:
    """判断两条签约记录是否同一事件；不确定时宁可判为不同事件。"""
    ca, cb = _text(a.get("canonical_id")), _text(b.get("canonical_id"))
    if ca and cb:
        return ca == cb
    if _text(a.get("id")) and _text(a.get("id")) == _text(b.get("id")):
        return True
    if _text(a.get("event_key")) and _text(a.get("event_key")) == _text(b.get("event_key")):
        return True
    if not _iso(a) or _iso(a) != _iso(b):
        return False
    da, db = _day(a), _day(b)
    if da and db and abs((da - db).days) > window_days:
        return False
    if not _city_compatible(a, b) or not _action_compatible(a, b):
        return False
    ra, rb = _rooms(a), _rooms(b)
    if ra and rb and abs(ra - rb) / max(ra, rb) > ROOM_TOLERANCE:
        return False
    ga, gb = _group(a), _group(b)
    if ga and gb and ga != gb:
        return False
    ba, bb = _brand_tokens(a), _brand_tokens(b)
    if ba and bb and not ba & bb:
        return False
    if (ra and rb) or (ga and gb) or (ba & bb):
        return True
    return _name_overlap(a, b) >= 0.5


def source_quality(row: dict) -> int:
    """来源可追溯度：官方新闻室 3 > 具体文章 2 > 媒体首页 1 > 聚合跳转/缺失 0。"""
    url = _text(row.get("source_url"))
    try:
        parts = urlsplit(url)
    except ValueError:
        return 0
    host = parts.netloc.lower()
    if not host or host.endswith("news.google.com"):
        return 0
    if len(parts.path.strip("/")) < 8:
        return 1
    if host.startswith(("stories.", "newsroom.", "news.", "investor.", "ir.")) or "press" in parts.path.lower():
        return 3
    return 2


def merge_event_rows(rows: list[dict]) -> dict:
    """把同一事件的多条记录合成一条：id/date 取最早一条，字段取最可追溯来源的非空值。"""
    by_date = sorted(rows, key=lambda r: (_day(r) or date.max, _text(r.get("id"))))
    earliest = by_date[0]
    # 来源质量相同时，列表中靠后（更新一轮写入或人工更正）的记录优先
    order = {id(r): pos for pos, r in enumerate(rows)}
    ranked = sorted(rows, key=lambda r: (-source_quality(r), -order[id(r)]))
    merged: dict = {}
    for row in reversed(ranked):  # 质量低的先写，质量高的覆盖
        for key, value in row.items():
            if value in (None, "", [], {}) or (isinstance(value, str) and is_placeholder(value)):
                merged.setdefault(key, value)
                continue
            merged[key] = value
    for key in ("id", "date", "story_id"):
        if earliest.get(key) is not None:
            merged[key] = earliest[key]
    best = ranked[0]
    merged["source_name"], merged["source_url"] = best.get("source_name"), best.get("source_url")
    dates = sorted({d for r in rows for d in ([_text(r.get("date"))[:10]] + list(r.get("report_dates") or [])) if d})
    if len(dates) > 1 or earliest.get("report_dates"):
        merged["report_dates"] = dates
    others = sorted({_text(r.get("id")) for r in rows} | {str(x) for r in rows for x in r.get("merged_ids") or []})
    others = [x for x in others if x and x != _text(merged.get("id"))]
    if others:
        merged["merged_ids"] = others
    rooms = _rooms(merged)
    if rooms:
        merged["rooms_text"] = f"约{rooms:,}间"
    return merged


def dedupe_events(rows: list[dict], window_days: int = DUP_WINDOW_DAYS) -> list[dict]:
    """按事件指纹归并；同一事件只留一条。"""
    groups: list[list[dict]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        hits = [g for g in groups if any(same_event(row, old, window_days) for old in g)]
        if not hits:
            groups.append([row])
            continue
        # 一条记录同时命中多组（如同 id 旧记录与同指纹记录）时把这些组并成一个事件
        merged = [old for g in hits for old in g] + [row]
        groups = [g for g in groups if not any(g is h for h in hits)] + [merged]
    return [merge_event_rows(group) if len(group) > 1 else dict(group[0]) for group in groups]


def apply_overrides(rows: list[dict], overrides: list[dict] | None) -> list[dict]:
    """按 id（含 merged_ids）套用人工核实的更正；``set`` 里的字段整体覆盖。"""
    rules = [o for o in overrides or [] if isinstance(o, dict) and isinstance(o.get("set"), dict)]
    if not rules:
        return rows
    out: list[dict] = []
    for row in rows:
        ids = {_text(row.get("id"))} | {str(x) for x in row.get("merged_ids") or []}
        patched = dict(row)
        for rule in rules:
            if ids & {str(x) for x in rule.get("match_ids") or []}:
                patched.update(rule["set"])
        out.append(patched)
    return out


def _pending_wording(row: dict) -> dict:
    """抽取不到的字段写“待核实”，不写成“未披露”（后者是对公开事实的断言）。"""
    row = dict(row)
    if not _rooms(row) and (not row.get("rooms_text") or row.get("rooms_text") == "未披露"):
        row["rooms_text"] = "房量待核实"
    if row.get("deal_model_label") == "未披露":
        row["deal_model_label"] = "模式待核实"
    if row.get("brand") == "未披露":
        row["brand"] = "品牌待核实"
    if is_placeholder(row.get("group_name")) and row.get("group_name") is not None:
        row["group_name"] = "集团待核实"
    return row


def clean_ledger(rows: list[dict], anchor: date | None = None, window_days: int = 90,
                 overrides: list[dict] | None = None) -> tuple[list[dict], list[dict]]:
    """返回 ``(收录记录, 剔除记录)``；剔除记录附 ``_reject_reason`` 便于日志与复核。

    overrides 在过滤前、去重后各套用一次：前一次让人工更正参与范围判断，后一次覆盖
    去重时可能被同事件其他报道带回来的旧值。
    """
    kept: list[dict] = []
    rejected: list[dict] = []
    rows = apply_overrides([r for r in rows if isinstance(r, dict)], overrides)
    for row in rows:
        if not isinstance(row, dict):
            continue
        reason = ledger_rejection(row)
        if reason:
            rejected.append({**row, "_reject_reason": reason})
        else:
            kept.append(row)
    merged = [_pending_wording(row) for row in apply_overrides(dedupe_events(kept), overrides)]
    if anchor is not None:
        cutoff = anchor - timedelta(days=window_days)
        merged = [row for row in merged if (_day(row) or anchor) >= cutoff]
    merged.sort(key=lambda r: (_day(r) or date.min, _text(r.get("id"))), reverse=True)
    return merged, rejected


def clean_edition_signings(
    edition: dict,
    existing: list[dict],
    anchor: date,
    prev_state: dict | None,
    window_days: int = 90,
) -> tuple[list[dict], list[dict]]:
    """清洗当日签约并返回（当日新增, 当日全部有效记录）。

    - 先按台账收录范围与事件指纹清洗（``clean_ledger``）；
    - 再把“此前已报道过的事件”从 ``signings_today`` 去掉，避免同一开业/签约
      连续多天被算成“今日新增”；
    - 同日重跑时保留已发布的当日记录，只补充真正的新事件。
    """
    raw = [row for row in edition.get("signings_today") or [] if isinstance(row, dict)]
    cleaned, _rejected = clean_ledger(raw, anchor=anchor, window_days=window_days, overrides=load_overrides())
    edition_id = str(edition.get("edition") or "")
    same_day = isinstance(prev_state, dict) and str(prev_state.get("edition") or "") == edition_id
    if same_day:
        today = anchor.isoformat()
        prior = [row for row in existing if str(row.get("date") or "")[:10] != today]
        prev_today = [row for row in prev_state.get("signings_today") or [] if isinstance(row, dict)]
    else:
        prior = list(existing)
        prev_today = []
    fresh = [row for row in cleaned if not any(same_event(row, old) for old in prior)]
    if same_day:
        fresh = dedupe_events([*prev_today, *fresh])
    return fresh, cleaned
