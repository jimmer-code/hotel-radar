"""确定性事实核验：模型只能摘抄，不能编（写作阶段使用，纯函数、不联网）。

写作模型对每条事实、地点、签约字段都要给出原文逐字引文（``quote``），这里逐条核验：
- 引文必须能在该簇的证据文本（标题 + 片段 + 全文）里找到（大小写、引号、破折号、
  空白归一后逐字比对；省略号两侧分段比对）；
- 事实里的每个数字必须出现在它自己的引文里（支持千分位、万/亿/million/billion、
  百分比、英文数词与序数、月份名、Q1–Q4）；
- 标题、摘要、深读等成段文字逐句检查：句中每个数字都必须出现在**已核验引文**里，
  否则整句删除。

核验不过的字段置空（前端显示“待核实”），核验不过的句子删除；宁缺毋错。
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from . import clean_text

# --------------------------------------------------------------- 文本归一与引文匹配
_QUOTE_MAP = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "‑": "-",
                            " ": " ", "​": "", "，": ",", "：": ":", "（": "(", "）": ")"})
_ELLIPSIS_RE = re.compile(r"\s*(?:\.\.\.|…)+\s*")
MIN_QUOTE_CHARS, MIN_QUOTE_CJK = 12, 6


def norm(text: Any) -> str:
    value = clean_text(text).translate(_QUOTE_MAP).lower()
    return re.sub(r"\s+", " ", value).strip()


def quote_in(quote: Any, evidence_norm: str) -> bool:
    """引文是否逐字出现在（已归一的）证据里；省略号两侧各段须按顺序出现。"""
    q = norm(quote).strip(" \"'.,;:")
    cjk = len(re.findall(r"[\u4e00-\u9fff]", q))
    if (cjk < MIN_QUOTE_CJK) and len(q) < MIN_QUOTE_CHARS:  # 单个词到处都能找到，不构成证据
        return False
    pos = 0
    for part in (p.strip(" \"'.,;:") for p in _ELLIPSIS_RE.split(q)):
        if not part:
            continue
        found = evidence_norm.find(part, pos)
        if found < 0:
            return False
        pos = found + len(part)
    return True


# --------------------------------------------------------------- 数字抽取与比对
_EN_NUM = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve "
                                      "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
_EN_NUM.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
                "dozen": 12, "hundred": 100, "single": 1})
_EN_ORD = {w: i + 1 for i, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth "
                                          "eleventh twelfth".split())}
_MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september "
                                          "october november december".split())}
_MONTHS.update({m[:3]: i for m, i in list(_MONTHS.items())})
_MONTHS["sept"] = 9
_SCALE = {"万": 1e4, "亿": 1e8, "千": 1e3, "thousand": 1e3, "k": 1e3, "million": 1e6, "mn": 1e6, "m": 1e6,
          "billion": 1e9, "bn": 1e9, "b": 1e9, "trillion": 1e12, "万亿": 1e12}
_CN_DIGIT = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
# 中文数字只在后接量词时才算数字，避免“一线城市”“统一”“二线”误判
_CN_MEASURE = "家间个架座年月日号名人倍成项栋层晚天周位条款州国城季度期次所处轮批套"
# 量级词后面不能紧跟字母（"5 metres" 不是 5 million）；数字本身可以紧跟单位（"25,000sq m"）
_NUM_RE = re.compile(r"(?<![0-9_.])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?:\s*(万亿|万|亿|千|thousand|million|billion|trillion|mn|bn|k|m|b)(?![a-z]))?",
                     re.I)
_CN_NUM_RE = re.compile(rf"([零〇一二两三四五六七八九十百千]+)(?=[{_CN_MEASURE}]|万|亿)")
_WORD_RE = re.compile(r"[a-z]+")
_Q_RE = re.compile(r"(?<![A-Za-z0-9])q([1-4])(?![A-Za-z0-9])|(?<![A-Za-z0-9])([1-4])q(?![A-Za-z0-9])", re.I)


def _cn_to_int(text: str) -> int | None:
    total, section, digit = 0, 0, 0
    units = {"十": 10, "百": 100, "千": 1000}
    for ch in text:
        if ch in _CN_DIGIT:
            digit = _CN_DIGIT[ch]
        elif ch in units:
            section += (digit or 1) * units[ch]
            digit = 0
        else:
            return None
    return total + section + digit


def number_mentions(text: Any) -> list[set[float]]:
    """返回文本中的每处数字提及；每处是一组等价取值（如“53亿”= {53, 5.3e9}）。"""
    body = clean_text(text).translate(_QUOTE_MAP)
    out: list[set[float]] = []
    for whole, frac, scale in _NUM_RE.findall(body):
        value = float(whole.replace(",", "") + (f".{frac}" if frac else ""))
        values = {value}
        if scale:
            values.add(value * _SCALE[scale.lower()])
        out.append(values)
    for chars in _CN_NUM_RE.findall(body):
        n = _cn_to_int(chars)
        if n is not None:
            out.append({float(n)})
    for m in _Q_RE.finditer(body):
        out.append({float(m.group(1) or m.group(2))})
    return out


def _quote_values(text: Any) -> set[float]:
    """证据侧的全部数字取值，额外收录英文数词、序数与月份名。"""
    values: set[float] = set()
    for mention in number_mentions(text):
        values |= mention
    for word in _WORD_RE.findall(norm(text)):
        for table in (_EN_NUM, _EN_ORD, _MONTHS):
            if word in table:
                values.add(float(table[word]))
    return values


def _match(mention: set[float], pool: set[float]) -> bool:
    for want in mention:
        for have in pool:
            if want == have or (want > 0 and abs(want - have) / want <= 0.005):
                return True
    return False


def numbers_supported(text: Any, quotes: Iterable[Any]) -> bool:
    pool: set[float] = set()
    for quote in quotes:
        pool |= _quote_values(quote)
    return all(_match(m, pool) for m in number_mentions(text))


# --------------------------------------------------------------- 句子级过滤
_SENT_RE = re.compile(r"[^。！？!?；;\n]+[。！？!?；;]?")


def filter_sentences(text: Any, quotes: list[str]) -> tuple[str, list[str]]:
    """删掉含无引文支撑数字的句子，返回 (保留文本, 被删句子)。段落分隔保留。"""
    kept_paras, dropped = [], []
    for para in re.split(r"\n\s*\n", str(text or "")):
        kept = []
        for sent in _SENT_RE.findall(para):
            if not sent.strip():
                continue
            if numbers_supported(sent, quotes):
                kept.append(sent)
            else:
                dropped.append(sent.strip())
        if kept:
            kept_paras.append("".join(kept).strip())
    return "\n\n".join(kept_paras), dropped


# --------------------------------------------------------------- 结构化字段核验
def verify_facts(facts: Any, evidence_norm: str) -> tuple[list[dict], list[dict]]:
    """facts: [{text, quote}] → (通过的, 未通过的)。字符串形式（无引文）一律不通过。"""
    ok, bad = [], []
    for fact in facts if isinstance(facts, list) else []:
        if not isinstance(fact, dict):
            bad.append({"text": clean_text(fact), "reason": "无引文"})
            continue
        text, quote = clean_text(fact.get("text") or fact.get("fact")), clean_text(fact.get("quote"))
        if not text:
            continue
        if not quote_in(quote, evidence_norm):
            bad.append({"text": text, "quote": quote, "reason": "引文不在原文中"})
        elif not numbers_supported(text, [quote]):
            bad.append({"text": text, "quote": quote, "reason": "数字与引文不符"})
        else:
            ok.append({"text": text, "quote": quote, "src": fact.get("src")})
    return ok, bad


def verify_field(field: Any, evidence_norm: str, *, numeric: bool = False, name: bool = False) -> Any:
    """{value, quote} → 通过返回 value，否则 None。数字值须出现在引文里；名称须出现在引文里。"""
    if not isinstance(field, dict):
        return None
    value, quote = field.get("value"), clean_text(field.get("quote"))
    if value in (None, "", [], "null") or not quote_in(quote, evidence_norm):
        return None
    if numeric:
        return value if numbers_supported(str(value), [quote]) else None
    if name:
        source = clean_text(field.get("source") or value)
        return value if norm(source) and norm(source) in norm(quote) else None
    return value


ACTION_CUES = {
    "signing": ("sign", "agreement", "deal", "签约", "签署", "协议", "partner"),
    "opening": ("open", "debut", "launch", "welcom", "unveil", "开业", "开幕", "揭幕", "迎客", "亮相"),
    "conversion": ("rebrand", "convert", "conversion", "join", "翻牌", "改造", "加入"),
    "jv": ("joint venture", "jv", "合资"),
    "acquisition": ("acqui", "purchase", "buy", "bought", "sold", "sale", "收购", "购入", "出售", "转让"),
}


def verify_action(field: Any, evidence_norm: str) -> str | None:
    if not isinstance(field, dict):
        return None
    action, quote = str(field.get("value") or "").lower(), norm(field.get("quote"))
    if action not in ACTION_CUES or not quote_in(quote, evidence_norm):
        return None
    return action if any(cue in quote for cue in ACTION_CUES[action]) else None


def verify_location(loc: Any, evidence_norm: str, view: Any) -> tuple[str | None, str | None]:
    """返回核验通过的 (country_iso, city)。

    国家须由引文支撑：引文里出现该国名（且不是“越南游客”这类客源国表述），或引文里的
    城市在底库中属于该国；城市须以原文拼写出现在引文里。
    """
    from .geo_hints import title_destination

    if not isinstance(loc, dict):
        return None, None
    iso = str(loc.get("country_iso") or "").upper() or None
    quote = clean_text(loc.get("quote"))
    if not iso or not quote_in(quote, evidence_norm):
        return None, None
    city_iso, city_name, _lat, _lng = view.find_city(quote)
    sources, _dest = title_destination(quote, view)
    country_named = iso in {i for _s, _e, i in _mentions(quote, view)} and iso not in sources
    if not (country_named or city_iso == iso):
        return None, None
    city_src = clean_text(loc.get("city_source"))
    city = clean_text(loc.get("city")) or None
    if city_src and norm(city_src) in norm(quote):
        return iso, city
    if city_iso == iso and city_name:
        return iso, city_name
    return iso, None


def country_from_quotes(quotes: Iterable[Any], view: Any) -> str | None:
    """地点引文核验不过时的兜底：按顺序找第一条只点名一个目的地国家的已核验引文。"""
    from .geo_hints import title_destination

    for quote in quotes:
        sources, _dest = title_destination(clean_text(quote), view)
        named = {i for _s, _e, i in _mentions(clean_text(quote), view)} - set(sources)
        if len(named) == 1:
            return named.pop()
    return None


def _mentions(text: str, view: Any) -> list[tuple[int, int, str]]:
    from .geo_hints import country_mentions

    return country_mentions(text, view)


__all__ = ["norm", "quote_in", "number_mentions", "numbers_supported", "filter_sentences", "verify_facts",
           "verify_field", "verify_action", "verify_location", "country_from_quotes", "ACTION_CUES"]
