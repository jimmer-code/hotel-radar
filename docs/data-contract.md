# hotel-radar 数据契约（Pipeline ↔ Web）

本文件是 `pipeline/hradar` 输出与 `web/` 前端消费的**唯一数据契约**。所有静态数据文件位于 `web/data/` 下，UTF-8 JSON，原子写入。

---

## 1. `web/data/latest.json`（及历史归档 `web/data/editions/YYYY-MM-DD.json`）

每日主版次文件，结构完全一致。

```json
{
  "schema_version": 1,
  "edition": "2026-11-26",
  "generated_at": "2026-11-26T00:05:00Z",
  "window_hours": 24,
  "summary": {
    "headline": "一句话概括今日东南亚与全球酒店市场核心动向（<=36字）",
    "overview": "2-3句编辑部导语，客观概括今日签约、竞品和经营要素主线。",
    "metrics": {
      "stories_count": 16,
      "sea_stories_count": 11,
      "new_signings_count": 5,
      "operating_signals_count": 4,
      "sources_ok": 14,
      "sources_total": 16
    }
  },
  "stories": [
    {
      "id": "st-20261126-01",
      "event_key": "hilton-sungroup-phuquoc-2026",
      "title": "希尔顿与太阳集团在越南富国岛签下4家新酒店（超2360间客房）",
      "summary": "2-4句精炼事实摘要，数字与主体必须可溯源至 sources。",
      "category": "signing",
      "category_label": "签约与开业",
      "factor": null,
      "importance": 92,
      "heat": 88,
      "heat_trend": "new",
      "sea_relevance": 96,
      "is_deep": true,
      "evidence_level": "strong",
      "country_iso": "VNM",
      "country_zh": "越南",
      "city": "富国岛",
      "lat": 10.2899,
      "lng": 103.9840,
      "origin_iso": "USA",
      "origin_city": "美国总部",
      "origin_lat": 38.9072,
      "origin_lng": -77.0369,
      "groups": ["hilton"],
      "group_names": ["希尔顿"],
      "brands": ["Signia by Hilton", "Canopy by Hilton", "Tapestry Collection"],
      "tier": "luxury_upscale",
      "published_at": "2026-11-25T14:20:00Z",
      "first_seen_date": "2026-11-26",
      "day_span": 1,
      "key_facts": [
        "合作方为越南大型综合开发商 Sun Group，合计新增超过 2360 间客房",
        "Signia by Hilton 首次进入东南亚市场"
      ],
      "outbound_angle": "对出海酒管启示：绑定越南头部本土综合体开发商，通过多品牌打包签约可快速拿到核心海岛地段。",
      "iata_code": "PQC",
      "deep_analysis": {
        "read_minutes": 3,
        "lede": "一句话定调：为什么这条动态值得东南亚酒店 BD 与投资人精读。",
        "deal_structure": "交易与商业结构拆解（业主背景、HMA/特许/合资/翻牌、单房与造价逻辑）",
        "competitive_impact": "对当地竞品格局与三阵营（国际巨头/东南亚本土/中国出海）的传导影响",
        "china_playbook": "对中国酒管与投资方出海东南亚的具体可执行打法",
        "risk_redlines": "必须规避的选址、合规、造价或运营风险红线",
        "evidence_points": [
          { "claim": "可溯源关键事实或数字", "source_name": "Hospitality Net", "tier": "T1" }
        ]
      },
      "sources": [
        {
          "name": "Hospitality Net",
          "tier": "T1",
          "title": "Hilton Expands Strategic Partnership with Sun Group in Vietnam",
          "url": "https://www.hospitalitynet.org/...",
          "published_at": "2026-11-25T14:20:00Z"
        },
        {
          "name": "Khmer Times",
          "tier": "T2",
          "title": "…",
          "url": "https://news.google.com/rss/articles/…",
          "via": "Google News",
          "link_status": "aggregator"
        }
      ]
    }
  ],
  "signings_today": [
    {
      "id": "sg-20261126-01",
      "date": "2026-11-26",
      "story_id": "st-20261126-01",
      "group_id": "hilton",
      "group_name": "希尔顿",
      "group_camp": "global",
      "brand": "Signia by Hilton / Canopy / Tapestry",
      "tier": "upscale",
      "tier_label": "高端与奢华",
      "action": "signing",
      "action_label": "新签约",
      "deal_model": "partnership",
      "deal_model_label": "多品牌战略合作",
      "country_iso": "VNM",
      "country_zh": "越南",
      "city": "富国岛",
      "lat": 10.2899,
      "lng": 103.9840,
      "origin_iso": "USA",
      "origin_code": "USA",
      "iata_code": "PQC",
      "origin_lat": 38.9072,
      "origin_lng": -77.0369,
      "rooms": 2360,
      "rooms_text": "约2,360间",
      "properties_count": 4,
      "expected_open": "2027-2029",
      "partner": "Sun Group",
      "summary": "一句话说明项目要点",
      "hotel_name": "可选：单体项目的酒店名，用于事件去重",
      "event_key": "可选：同一事件的稳定键",
      "source_name": "Hospitality Net",
      "source_url": "https://www.hospitalitynet.org/..."
    }
  ],
  "operating_factors": {
    "overview": "今日影响东南亚酒店经营业绩的关键变量一句话综述。",
    "factors": [
      {
        "key": "visa_demand",
        "label": "客流与签证",
        "signal": "positive",
        "signal_label": "偏利好",
        "summary": "基于今日新闻的简明归纳",
        "story_ids": ["st-20261126-04"]
      }
    ],
    "macro": {
      "asof": "2026-11-26T00:00:00Z",
      "fx_base": "CNY",
      "fx": [
        {
          "code": "THB",
          "name": "泰铢",
          "country_iso": "THA",
          "country_zh": "泰国",
          "usd_rate": 34.42,
          "cny_to_local": 4.75,
          "change_7d_pct": -0.62,
          "change_7d_from": "2026-11-19",
          "change_7d_to": "2026-11-26",
          "change_7d_source": "ECB（Frankfurter）",
          "note": "泰铢近7日（11/19→11/26，ECB 同源）小幅走弱，利好中国赴泰旅游性价比"
        }
      ],
      "commodities": [
        {
          "code": "BRENT",
          "name": "布伦特原油",
          "price": 73.4,
          "unit": "美元/桶",
          "change_pct": -1.1,
          "asof": "2026-11-24",
          "lag_days": 2,
          "source": "FRED",
          "is_realtime": false,
          "note": "航油成本参考；截至 2026-11-24 的参考值（非实时报价，滞后 2 天）"
        }
      ]
    }
  },
  "outbound_insights": [
    {
      "id": "ins-01",
      "title": "翻牌转换与本土合资正成为切入东南亚二线旅游城市的主流路径",
      "thesis": "2-3句基于今日事件的实操判断，不空谈。",
      "action_for_china": "给中国酒管/投资方的具体可执行建议。",
      "risk_watch": "需要警惕的本地化或合规风险。",
      "anchored_story_ids": ["st-20261126-01", "st-20261126-02"],
      "countries": ["VNM", "MYS"]
    }
  ],
  "destinations": [
    {
      "iso": "VNM",
      "zh": "越南",
      "hub_code": "PQC·SGN",
      "hub_city": "富国岛 / 胡志明",
      "stories_count": 1,
      "signings_count": 1,
      "new_rooms": 2360,
      "heat": 95,
      "fx_code": "VND",
      "fx_cny_to_local": 3860,
      "fx_7d_pct": -0.13,
      "pulse_label": "大单签约升温",
      "pulse_signal": "positive",
      "top_groups": ["希尔顿"],
      "market_note": "头部本土财团主导海岛度假大单，工业带中端商旅供给存在结构性缺口"
    }
  ],
  "map_highlights": {
    "corridors": [
      {
        "id": "cor-01",
        "from_label": "中国·上海",
        "from_lat": 31.2304,
        "from_lng": 121.4737,
        "to_label": "马来西亚·吉隆坡",
        "to_iso": "MYS",
        "to_lat": 3.1390,
        "to_lng": 101.6869,
        "group_camp": "china",
        "label": "锦江轻资产出海",
        "story_id": "st-20261126-02"
      }
    ],
    "country_stats": {
      "THA": { "stories": 3, "signings": 1, "heat": 82 },
      "VNM": { "stories": 2, "signings": 1, "heat": 90 }
    }
  },
  "source_health": {
    "ok": 14,
    "failed": 2,
    "total": 16,
    "items_fetched": 184,
    "comparable_sources": 14
  }
}
```

`summary.metrics.sea_stories_count` 只统计 `country_iso` 属于东南亚 11 国的故事；`sea_relevance` 不参与该计数。

### 枚举约定
- `story.category`:
  - `signing`（签约与开业）
  - `competitor`（竞品大事件）
  - `operating`（经营要素）
  - `outbound`（中国酒管出海）
  - `market_data`（行业与业绩数据）
- `story.heat_trend`: `"up" | "down" | "flat" | "new" | "unknown"`
- `story.evidence_level`: `"strong" | "moderate" | "weak"`
  - 证据等级只按可直达原文的来源计算。Google News 跳转链接（`news.google.com/rss/articles/…`）未解析出原文时不算可直达来源；一条报道的来源全是这类链接时，`evidence_level` 一律为 `weak`（写作阶段与校验闸门各做一次）。
- `story.sources[]` 可选字段：`via`（经由的聚合器，目前只有 `"Google News"`）、`link_status`：`"direct"`（原文链接）| `"resolved"`（聚合链接已离线解出原文，`url` 即原文）| `"aggregator"`（只有聚合跳转链接）。`via` 存在时 `name` 是原始媒体名，不再写 “Google News”。
- `story.sources[].link_status = "resolved"` 也包括取证阶段联网换出的原文（`gnews.resolve_online`）。

### 事实核验（取证 + 引文，2026-12 起）
- **取证**（`hradar/evidence_fetch.py`，打分之后、写作之前）：只给入选候选抓原文全文（Google News 跳转链接先联网换成原文 URL，被限流先退避 20 秒重试一次，仍限流则本轮停止解析）；页面标题与素材标题对不上、正文不足 600 字的不算全文。每篇素材（全文或片段）都落快照到 `pipeline/.state/evidence/<版次>/<sha1(url)[:16]>.json`（URL、抓取时间、sha256、`kind: full|snippet`、正文），保留 90 天。候选上标 `evidence_status`：`full`（至少一篇全文）| `lead`（只有标题/片段）；全部原文发布日期早于版次 10 天以上的候选判为旧闻，不发。
- **引文核验**（`hradar/grounding.py` + `pipeline_stages/grounded.py`）：写作模型每条事实、地点、签约字段都要给原文逐字引文；程序逐条核验——引文须逐字出现在证据里（≥12 个英文字符或 ≥6 个汉字），事实里的数字须出现在自己的引文里（支持千分位、万/亿/million/billion、百分比、英文数词序数、月份名、Q1–Q4）。
  - 一条事实都核验不了的故事整条不发；标题、摘要、启示、深读逐句检查，含无引文支撑数字的句子删除；
  - 地点须由引文支撑（引文含国名且不是“越南游客”式客源国表述，或含底库城市）；地点引文不过时，取第一条只点名一个目的地国家的已核验事实引文；都不行 `country_iso`/`city` 为 `null`，不回退到标题猜测；
  - 标题含无引文支撑的数字时，只删掉那个分句（按逗号/分号切）；剩余不足 8 个字才改用第一条事实；
  - `deep_analysis` 只在 `evidence_status = full` 时保留，`evidence_points` 用核验通过的事实；
  - 签约记录：`action` 须有含动作原话的引文，否则不入台账；`rooms`/`properties_count`/`expected_open`/`partner`/`brand`/`hotel_name`/`event_date` 逐项核验，不过置 `null`，不再用正则从整簇文本里猜；`date` 取核验过的 `event_date`，否则为版次日期。
- `story.claims[]`（新增，前端不展示）：`{text, quote, url}`，每条核验通过的事实及其原文引文与出处，供追溯与自动抽样审计。
- `story.update_of`（可选）：`{edition, story_id}`。同一事件近 14 天已上版、但本次带来了新数字时保留并标注；没有新事实的重复报道不再上版（`hradar/repeats.py`：`event_key` 相同、签约 `same_event`、或标题高度相似）。
- `edition.corrections[]`（可选）：本期被人工更正的公开记录 `{target: story|summary, story_id?, action: drop|set, reason, verified}`，由 `hradar rebuild` 按 `industry/corrections.json` 写入。

### 更正、重建与一致性闸门（2026-12 起）
- **更正只写一处**：历史数据有错，写进 `industry/corrections.json`（签约台账字段仍用 `signing_overrides.json`），不手改任何 JSON。格式：
  `{"corrections": [{"edition": "YYYY-MM-DD", "target": "story", "story_id": "st-…", "action": "drop", "reason": "…", "verified": "YYYY-MM-DD"}, {"edition": "…", "target": "story", "story_id": "…", "action": "set", "set": {"title": "…"}, "reason": "…"}, {"edition": "…", "target": "summary", "action": "set", "set": {"headline": "…"}, "reason": "…"}]}`
- **重建**：`python -m hradar rebuild --data web/data [--dry-run]` 按更正表重算每期归档（含计数、目的地、国家统计）、`latest.json`（= 最新一期归档）、`index.json`（每行由归档生成）、`signings.json`（`clean_ledger` + 删掉被删故事带出的签约）、`feed.xml`、`llms.txt`。幂等；闸门不过时不写任何文件。每日 `run-remote.sh` 在 `run` 之后自动执行一次。
- **一致性闸门**（`hradar/rebuild.py: consistency_issues`，`rebuild` 与 `check` 共用，任何一条不满足即拒绝发布）：
  - `latest.json` 与最新一期 `editions/*.json` 内容完全相同；`index.latest` 指向最新一期；
  - `index.editions` 与 `editions/` 目录一一对应，每行 `headline`/`stories_count`/`new_signings_count`/`path` 与归档一致；
  - 汇率 `change_7d_pct` 非空时必须带 `change_7d_from`/`change_7d_to`/`change_7d_source`，窗口 5–10 天（ECB 遇周末/假日取前一工作日）；
  - 带 `claims` 的故事，标题与摘要中的每个数字都要出现在其引文里。
- **上线**：`rsync --delay-updates` 整批替换；推送后本地与线上逐文件比对 sha256，并检查每个 `.gz` 解压后与原文件相同；不一致即 ntfy 告警并以失败退出。

### 每日抽样审计（2026-12 起）
- `python -m hradar audit --data web/data` 在上线后运行，不改数据、不阻断发布。抽样：有签约的故事全抽，再取头版前两条，其余以版次日期为种子随机补足 6 条（仅带 `claims` 的新格式故事）。
- 两层检查：① 每条 `claims[].quote` 仍能在快照原文里逐字找到；② 独立模型调用（温度 0，可用 `HR_AUDIT_MODEL` 换模型，提示词 `industry/prompts/audit.md`）把标题、摘要逐句、要点、签约字段拆成单条陈述，对照快照判 `supported`/`contradicted`/`not_found`。
- 结果写 `pipeline/.state/audit/<版次>.json`。不符 + 引文缺失占比 > 15%，或原文未提及占比 > 35%，命令返回 3，`run-remote.sh` 推 ntfy（与 jimmy-world 同一 `NTFY_TOPIC`）。处理方式：核实后写进更正表，`rebuild` 一次修正全部文件。
- “未披露”是对外部事实的断言：只有原始素材明确写了 undisclosed / not disclosed / 未披露 等字样才可使用；素材没提到属于抽取不到，正文省略该项，结构化字段写 `null`，展示文案写“房量待核实”“模式待核实”“品牌待核实”“集团待核实”。
- `signing.action`: `"signing" | "opening" | "conversion" | "jv" | "acquisition"`
- `signing.deal_model`: `"new_build" | "conversion" | "franchise" | "management" | "jv" | "partnership" | "undisclosed"`（`undisclosed` 的展示标签为“模式待核实”）
- `signing.tier` / `brand.tier`: `"luxury" | "upper_upscale" | "upscale" | "midscale" | "economy" | "lifestyle" | "serviced_apt"`
- `group_camp`: `"global" | "sea_local" | "china"`
- `operating_factors.factors[].key`（固定 6 大经营因子）:
  1. `visa_demand`（客流与签证）
  2. `aviation`（航空运力）
  3. `revpar_pricing`（RevPAR与房价）
  4. `cost_fx`（利率汇率与造价）
  5. `policy_labor`（政策税费与用工）
  6. `channel_tech`（OTA渠道与数智化）
- `operating_factors.factors[].signal`: `"positive" | "negative" | "mixed" | "neutral"`

---

## 2. `web/data/catalog.json`（慢变量底库：头部规模数据 + 品牌分类矩阵）

由 `industry/catalog_seed.json` 经校验生成，按季度随财报更新，明确标明数据期次与来源。

```json
{
  "schema_version": 1,
  "updated_at": "2026-11-26",
  "data_note": "规模数据来自各集团最新公开季报/年报及 HOTELS Magazine、MKG 公开口径，按季度复核更新。",
  "tiers": [
    { "key": "luxury", "label": "奢华", "order": 1, "adr_band_usd": "$350+" },
    { "key": "upper_upscale", "label": "高端", "order": 2, "adr_band_usd": "$180–350" },
    { "key": "upscale", "label": "中高端", "order": 3, "adr_band_usd": "$100–180" },
    { "key": "midscale", "label": "中端", "order": 4, "adr_band_usd": "$55–100" },
    { "key": "economy", "label": "经济型", "order": 5, "adr_band_usd": "$25–55" },
    { "key": "lifestyle", "label": "生活方式", "order": 6, "adr_band_usd": "跨档次精选" },
    { "key": "serviced_apt", "label": "服务式公寓", "order": 7, "adr_band_usd": "长短租复合" }
  ],
  "groups": [
    {
      "id": "marriott",
      "name_zh": "万豪国际",
      "name_en": "Marriott International",
      "camp": "global",
      "camp_label": "国际巨头",
      "hq_country": "美国",
      "hq_iso": "USA",
      "ticker": "NASDAQ: MAR",
      "global_properties": 9300,
      "global_rooms": 1706000,
      "pipeline_rooms": 577000,
      "pipeline_ratio_pct": 33.8,
      "sea_presence": "深耕东南亚奢华与中高端（泰国、印尼、越南、新加坡、马来西亚为主力）",
      "sea_focus_countries": ["THA", "IDN", "VNM", "SGP", "MYS", "PHL"],
      "expansion_model": "轻资产管理 + 翻牌转换（占比超三成）+ 会员 Bonvoy 导流",
      "as_of": "2025年报/2026公开口径",
      "source": "Marriott Investor Relations / HOTELS",
      "brand_count": 30
    }
  ],
  "brands": [
    {
      "id": "ritz-carlton",
      "name_zh": "丽思卡尔顿",
      "name_en": "The Ritz-Carlton",
      "group_id": "marriott",
      "group_name": "万豪国际",
      "camp": "global",
      "tier": "luxury",
      "tier_label": "奢华",
      "positioning": "经典奢华地标与度假村",
      "sea_countries": ["SGP", "IDN", "MYS", "THA"],
      "sea_note": "巴厘岛、新加坡、吉隆坡、曼谷标杆项目"
    }
  ]
}
```

- `groups[].as_of` 必须是单一统计期：`global_properties` / `global_rooms` / `pipeline_rooms` 取同一期财报口径（如 “2026Q3（截至2026-09-30；…）”）。同一行混用季报期数（Q1–Q4）与“年报/年末”时，`hradar check` 给出警告。数字来自 `industry/catalog_seed.json`，由 `build_catalog()` 生成，不手改 `catalog.json`。

---

## 3. `web/data/signings.json`（累计东南亚签约与开业台账）

跨日滚动累积（默认保留近 90 天去重记录），供「签约雷达」页筛选与统计。`latest.json.signings_today` 遵循同样的收录与去重规则（写作阶段先过滤一次，发布合并台账时再清洗一次）。

发布时，`publish_edition()` 会以已有 90 天台账为基线：`latest.signings_today` 只保留相对基线**真正新增**的事件，同一事件跨日重复不再计入 `new_signings_count`；同日重跑则保留已发布的当日记录并只补充新事件。

**收录范围**（`hradar/signings.py::ledger_rejection`，不满足即剔除）：

- 只收东南亚 11 国：`BRN KHM IDN LAO MYS MMR PHL SGP THA TLS VNM`；国家缺失也剔除。
- 只收离散事件：`action ∈ signing | opening | conversion | jv | acquisition`，且是具体项目。集团组合规模（“运营 85 家”“pipeline of …”）、开业计划、股权挂牌转让、多城市/全国汇总口径（城市含“/”“、”“及”“多城”“全国”“各地”“多国”等）、只有战略表述而无具体项目与房量的条目都不收。
- 结构性兜底：`action=opening` 且 `properties_count > 3`，或 `rooms / properties_count < 15`，视为错抽，剔除（如 `sg-20261127-04` 把“雅高在泰运营 85 家/1,400 间”当成了开业）。

**事件去重**（`same_event`，不确定时判为不同事件）：

- 人工指定 `canonical_id` 时只看它；`id` 或 `event_key` 相同直接视为同一事件。
- 否则要求：同国家；日期相差 ≤ 21 天；城市相容（一方缺失或互相包含）；事件类型同族（开业与翻牌在房量完全一致时视为同族）；房量相差 ≤ 3%；集团一致；品牌词有交集（集团母品牌词不计）。集团、品牌都缺失时用酒店名/摘要的中文双字与英文词重叠率 ≥ 0.5 判断。
- 合并：`id` / `date` 取最早一条；其他字段取来源最可追溯的一条（官方新闻室 > 具体文章 > 媒体首页 > Google News 跳转/缺失），“未披露”等占位值不覆盖真实值。合并后的记录带 `report_dates`（各次报道日期）与 `merged_ids`（被并入的 id）。

**人工更正**：`industry/signing_overrides.json` 的 `overrides[]` 按 `id` 或 `merged_ids` 命中，在清洗前与去重后各应用一次（可设 `canonical_id`、修正品牌/房量/城市/坐标等）。

**维护命令**：`python -m hradar ledger --data ../web/data [--anchor YYYY-MM-DD] [--dry-run]` 对已有台账重新清洗；`python -m hradar check` 会报告台账里的范围外条目、重复事件与 `total` 不一致。

```json
{
  "schema_version": 1,
  "updated_at": "2026-11-26T00:05:00Z",
  "window_days": 90,
  "total": 24,
  "items": [ /* 同 latest.json.signings_today 单条结构，另可带 canonical_id / report_dates / merged_ids */ ]
}
```

---

## 4. `web/data/index.json`（历史日报 + 周报 + 月度研报索引）

```json
{
  "schema_version": 2,
  "latest": "2026-11-26",
  "latest_monthly": "2026-11",
  "editions": [
    {
      "edition": "2026-11-26",
      "headline": "今日一句话总览",
      "stories_count": 16,
      "new_signings_count": 5,
      "path": "data/editions/2026-11-26.json"
    }
  ],
  "weekly": [
    {
      "week": "2026-W48",
      "date_range": "2026-11-23 ~ 2026-11-29",
      "headline": "本周东南亚酒店市场回顾",
      "path": "data/weekly/2026-W48.json"
    }
  ],
  "monthly": [
    {
      "month": "2026-11",
      "title": "东南亚市场洞察 · 2026年11月",
      "subtitle": "锦江酒店东南亚月度投研简报",
      "cutoff_date": "2026-11-26",
      "focus_trends": ["利率、汇率与年末需求", "新增高端酒店供应"],
      "markets": ["MYS", "IDN", "VNM", "THA", "SGP", "PHL"],
      "path": "data/monthly/2026-11.json"
    }
  ]
}
```

---

## 5. 标准订阅与 AI 友好输出（借鉴 AIHOT）
- `web/feed.xml`：标准 RSS 2.0，输出最新 20 条中文精选动态
- `web/llms.txt`：纯文本 Markdown 索引，列出今日摘要、重点签约、经营要素与出海启示，便于 AI Agent 直接读取

---

## 6. 锦江定制版月度投研数据层（Monthly Research & Ledgers）

面向 **锦江酒店（Jin Jiang Hotels）东南亚管理层、BD 开发与收益运营团队** 的月度深度研究契约。所有确定性统计（政策利率、汇率 90 日序列、年度目标进度、Price/Key 单房估值、城市新增房量）均由 Python 侧计算并附来源溯源。

### 6.1 `operating_factors.macro` 扩展字段（向后兼容）

在原有 `asof` / `fx_base` / `fx` / `commodities` 基础上，新增以下可选字段：

```json
{
  "policy_rates": [
    {
      "iso": "IDN",
      "country_zh": "印度尼西亚",
      "central_bank": "印尼央行（BI）",
      "rate_name": "BI-Rate",
      "rate_pct": 6.00,
      "prev_rate_pct": 5.75,
      "change_bps": 25,
      "decision_date": "2026-11-18",
      "next_meeting_date": "2026-12-16",
      "stance": "tightening",
      "source": "BIS / Bank Indonesia",
      "note": "加息 25 bps 稳汇率，推高本地项目融资成本"
    }
  ],
  "fx_history": {
    "base": "USD",
    "window_days": 90,
    "series": {
      "IDR": [{ "date": "2026-09-01", "usd_rate": 16210.0, "cny_to_local": 2270.0 }]
    }
  },
  "gdp_growth": [
    {
      "iso": "THA",
      "country_zh": "泰国",
      "actual_2025_pct": 2.44,
      "forecast_2026_pct": 2.4,
      "forecast_2027_pct": 2.1,
      "source": "World Bank / 泰国央行"
    }
  ]
}
```

`policy_rates[]` 默认取 BIS 月末口径；`industry/policy_rate_overrides.json` 的最新央行决议晚于 BIS 观察期时覆盖该行（决议日、利率、下次会议日以覆盖值为准），BIS 追上后自动失效。

`fx[]` 与 `commodities[]` 的口径字段（同样向后兼容）：

- `fx[].change_7d_pct` 的两端必须同源、同一对日期：主币种用 ECB（Frankfurter）最新可得日与其前 7 天；VND 等 ECB 不覆盖的币种用 currency-api 同一对日期的日快照。`change_7d_from` / `change_7d_to` / `change_7d_source` 记录实际窗口与来源，`usd_rate` 即期值可以来自另一来源，但不参与 7 日涨跌计算。
- `commodities[]` 中来自 FRED 等日频序列的 Brent、US10Y 是滞后参考值，带 `asof`（数据日期）、`lag_days`（相对生成日的滞后天数）、`source`、`is_realtime: false`，`note` 写明“截至 X 的参考值（非实时报价，滞后 N 天）”。前端在汇率备注里显示“口径 MM/DD→MM/DD”。

### 6.2 `web/data/watchlist.json`（开业与筹建项目月度滚动观察名单）

跨月持久化的项目级状态机，记录东南亚重点筹建与开业项目。

**来源必填（2026-12 起）**：观察名单与交易台账中，所属月份（月报月份、`highlight_month`、`last_verified` 取最晚）≥ 2026-12 的每条记录必须有 `http(s)` 开头的 `source_url` 和 `last_verified`（YYYY-MM-DD），否则 `check` / 月报闸门报 error（`validation/monthly_checks.py: check_sources`）。

```json
{
  "schema_version": 1,
  "updated_at": "2026-11-26T00:05:00Z",
  "cutoff_date": "2026-11-26",
  "note": "已公布开业日期均为预估；本月无新消息项目沿用上月口径并标注日期未重新确认。",
  "total": 15,
  "items": [
    {
      "id": "wl-kl-waldorf-astoria",
      "hotel_name": "吉隆坡华尔道夫酒店",
      "group_id": "hilton",
      "group_name": "希尔顿集团",
      "group_camp": "global",
      "brand": "Waldorf Astoria",
      "tier": "luxury",
      "country_iso": "MYS",
      "country_zh": "马来西亚",
      "city": "吉隆坡",
      "rooms": 268,
      "rooms_unit": "间套房",
      "floors": 23,
      "owner": null,
      "expected_open": "2026-10-30",
      "expected_open_label": "2026年10月30日",
      "status": "opened",
      "status_label": "已开业",
      "is_branded_residence": false,
      "is_conversion": false,
      "highlight_month": "2026-11",
      "progress_note": "2026年10月30日已开业",
      "source_name": "Hilton",
      "source_url": "https://stories.hilton.com/",
      "last_verified": "2026-11-26"
    }
  ]
}
```

- `watchlist.items[].status` 枚举：`"opened"`（已开业）| `"confirmed"`（已确认）| `"planned"`（计划中）| `"delayed"`（推迟）| `"tbd"`（日期待核实）| `"watching"`（观察中）
- 合并优先级：人工台账（种子与既有 watchlist）之间按 `last_verified` 取更新的一条为准，较新的人工更正可以把字段改成 `null`、把状态从 `confirmed` 降回 `planned`；`last_verified` 相同时沿用既有规则（优先级高者为准、状态取生命周期更靠后者）。签约台账派生的候选项不覆盖人工台账。
- 校验（`validation/monthly_checks.py`）：状态仍为未开业但开业日期早于 `cutoff_date`、或进度说明写明已开业 → `watchlist_stale_status`；品牌与酒店名不符（如品牌 Marriott、名称“万怡”）→ `watchlist_brand_name_mismatch`；品牌与集团不符（如 NoMad 归雅高）→ `watchlist_brand_group_mismatch`。

### 6.3 `web/data/transactions.json`（酒店大宗投资与物业交易台账）

```json
{
  "schema_version": 1,
  "updated_at": "2026-11-26T00:05:00Z",
  "note": "以上为公开披露的部分代表性交易案例，并非全市场交易总量统计。",
  "total": 4,
  "items": [
    {
      "id": "tx-202611-sgp-moxy-clarke-quay",
      "date": "2026-11",
      "property_name": "克拉码头 Moxy 酒店",
      "country_iso": "SGP",
      "country_zh": "新加坡",
      "city": "新加坡",
      "properties_count": 1,
      "rooms": 475,
      "currency": "SGD",
      "deal_value_local": 468800000,
      "deal_value_display": "4.688 亿新元",
      "deal_value_usd_m": 349.9,
      "price_per_key_local": 986947,
      "price_per_key_display": "约 98.69 万新元/间",
      "price_per_key_usd_k": 736.5,
      "deal_type": "acquisition",
      "deal_type_label": "资产收购",
      "buyer": "城市发展酒店信托（CDLHT）",
      "seller": null,
      "expected_close": "2027年第一季度",
      "conversion_lead": false,
      "fx_usd_rate": 1.34,
      "fx_rate_basis": "交易公告口径",
      "fx_note": "美元换算按 1 美元≈1.34 新元（交易公告口径）",
      "last_verified": "2026-11-30",
      "conversion_note": "新加坡门户核心资产定价锚，验证机构对高 ADR 城市的长期溢价认可",
      "summary": "CDLHT 将以每间客房约 98.69 万新元收购该 475 间房酒店，预计 2027Q1 完成交割。",
      "source_name": "城市发展酒店信托（新交所公告）",
      "source_url": "https://www.sgx.com/"
    }
  ]
}
```

- 换算规则：`fx_usd_rate` 为 1 美元兑本币（如 1.34 新元）。行内写了 `fx_usd_rate` 时固定用它，否则用生成时 `fx_snapshot` 的汇率并写回 `fx_usd_rate` / `fx_rate_basis`。`deal_value_usd_m = deal_value_local ÷ fx_usd_rate ÷ 10⁶`，`price_per_key_local = deal_value_local ÷ rooms`，`price_per_key_usd_k = price_per_key_local ÷ fx_usd_rate ÷ 10³`。`fx_note` 由程序生成，文案里出现的汇率必须与 `fx_usd_rate` 一致。
- 其他可选字段：`rooms_note`（多物业房量拆分或口径说明）、`signed_date` / `closed_date`（签约与交割时间，`date` 为签约/公告月份）、`last_verified`。
- 合并优先级：有 `id` 时只按 `id` 匹配；种子行 `last_verified` 更新时以种子为准（包括显式 `null`）。
- 校验：`transaction_fx_consistency`（文案汇率≠实际汇率）、`transaction_price_per_key`（单房价≠金额/房量）、`transaction_usd_arithmetic`（美元金额或美元单房价与本币÷汇率不符）。

### 6.4 `web/data/monthly/YYYY-MM.json`（锦江东南亚月度投研报告）

完整覆盖 8 大核心投研章节，供前端交互式月报、图表可视化、2027 预算/GOPPAR 压力测试与一键高清 PDF 导出消费。

```json
{
  "schema_version": 1,
  "month": "2026-11",
  "title": "东南亚市场洞察",
  "english_title": "SOUTHEAST ASIA MARKET INSIGHTS",
  "client_edition": "锦江酒店 · 东南亚定制版",
  "cutoff_date": "2026-11-26",
  "generated_at": "2026-11-30T09:00:00Z",
  "markets": ["MYS", "IDN", "VNM", "THA", "SGP", "PHL"],
  "focus_trends": ["利率、汇率与年末需求", "新增高端酒店供应"],
  "executive_summary": {
    "overview": "本期 2-3 句总领判断，串联客流分化、利率汇率成本压力、高端供应与锦江落地。",
    "key_highlights": [
      {
        "id": "hl-01",
        "index": "01",
        "tag": "宏观与成本",
        "title": "利率上调，货币走弱",
        "fact": "印尼央行于 11 月 18 日将基准利率上调至 6.00%，同期印尼盾创历史新低；菲律宾央行已上调至 5.50%。",
        "management_implication": "针对融资成本和汇率成本，对 2027 年预算进行压力测试。",
        "target_section": "macro_cost",
        "severity": "high",
        "sources": [{ "name": "印尼央行 / 菲律宾央行", "url": null, "date": "2026-11-18" }]
      }
    ]
  },
  "demand_performance": {
    "overview": "大多数市场入境游客仍在增长，但货币收紧、本币贬值与泰南洪水使年末表现出现分化。",
    "methodology_disclaimer": "以下各市场数据来自各国旅游局、中央统计局及 CoStar 公开口径，统计周期与样本不同，不构成直接排名。",
    "management_actions": ["围绕活动灵活定价", "按目的地细分客群", "监控取消订单", "仅与同期数据比较"],
    "markets": [
      {
        "iso": "SGP",
        "zh": "新加坡",
        "arrivals_ytd_m": 14.0,
        "arrivals_period": "2026年1–10月",
        "arrivals_yoy_pct": -2.0,
        "arrivals_target_m": 17.5,
        "target_progress_pct": 80.0,
        "china_arrivals_m": null,
        "china_yoy_pct": null,
        "china_share_pct": null,
        "hotel_metrics": {
          "period": "2026年10月",
          "scope": "全市场（CoStar 公开口径）",
          "currency": "SGD",
          "occupancy_pct": 85.0,
          "adr": 400.74,
          "adr_yoy_pct": 5.3,
          "revpar": 340.49,
          "revpar_yoy_pct": 8.1,
          "peak_note": "F1 周末平均房价峰值达 818.88 新元",
          "driver_type": "adr_led",
          "driver_label": "ADR 房价驱动"
        },
        "submarkets": [],
        "labor_cost_note": null,
        "policy_note": "10 月入境游客 140 万人次（+1%），平均房价与 RevPAR 双创历史新高。",
        "monthly_trend": [
          { "month": "2026-05", "arrivals_m": 1.35, "occupancy_pct": 79.2, "revpar": 265.0 }
        ],
        "sources": [{ "name": "新加坡旅游局 / CoStar", "date": "2026-11-17", "url": null }]
      }
    ]
  },
  "macro_cost": {
    "overview": "经济增长保持稳定，但印尼与菲律宾加息、印尼盾创历史低位及能源高企，正同时推高酒店运营与融资成本。",
    "asean_gdp_2026_pct": 4.7,
    "asean_gdp_source": "东盟秘书处（2026年11月14日上调）",
    "policy_rates": [],
    "gdp_growth": [],
    "fx_snapshot": [],
    "fx_history": {},
    "commodities": [],
    "cost_pressures": [
      {
        "key": "labor",
        "label": "人工",
        "severity": "high",
        "summary": "2027 年最低工资上调：马来西亚 2,000 令吉（+17.6%，6 月起）；雅加达 614 万印尼盾（+7.1%）。",
        "markets": ["MYS", "IDN"],
        "estimated_opex_impact_pct": 3.5
      }
    ],
    "stress_test_defaults": {
      "base_occupancy_pct": 68.0,
      "base_adr_usd": 78.0,
      "base_gop_margin_pct": 34.0,
      "labor_share_of_rev_pct": 24.0,
      "energy_share_of_rev_pct": 8.5,
      "import_fnb_share_of_rev_pct": 11.0,
      "debt_rate_pct": 6.0,
      "default_labor_hike_pct": 10.0,
      "default_energy_hike_pct": 12.0,
      "default_fx_depreciation_pct": 6.0,
      "default_rate_hike_bps": 50
    },
    "management_implications": [
      "按更高的人工和融资成本，重新测算 2027 年预算。",
      "审视管理费、采购及利润汇回中的汇率风险敞口。",
      "尽可能锁定能源和食材供应合同。",
      "优先布局增长和成本较为稳定的市场。"
    ]
  },
  "competitive_landscape": {
    "overview": "国际巨头借顶级奢华与大型综合体加速渗透马来西亚与越南，中资同行同步切入吉隆坡与新山中端赛道。",
    "spotlight_opening": {
      "hotel_name": "吉隆坡华尔道夫酒店",
      "group_name": "希尔顿集团",
      "city": "马来西亚吉隆坡",
      "rooms": 268,
      "rooms_unit": "间套房",
      "floors": 23,
      "opened_date": "2026-10-30",
      "narrative": "希尔顿旗下奢华品牌登陆吉隆坡，叠加康莱德与新山 JW 万豪，2027 年前马来西亚高端供应快速增加。",
      "jinjiang_implication": "在奢华酒店房价调整之际，坚持中端市场的性价比定位。"
    },
    "global_groups": [
      {
        "group_id": "marriott",
        "group_name": "万豪国际",
        "latest_moves": "与太阳集团（Sun Group）结盟，在越南合作 10 家酒店（约 4,500 间客房）；新山 JW 万豪酒店（410 间客房）将于 12 月 1 日开业。",
        "key_partners": ["Sun Group", "YTL 杨忠礼集团"],
        "markets": ["VNM", "MYS"]
      }
    ],
    "sea_local_groups": [],
    "china_peers": [
      {
        "group_id": "hworld",
        "group_name": "华住集团",
        "latest_moves": "吉隆坡市中心全季酒店（101 间客房）预计 2026Q4 开业；同时正在芭堤雅和老挝拓展。",
        "entry_model": "轻资产直营/加盟标杆",
        "markets": ["MYS", "THA", "LAO"]
      }
    ],
    "other_notable_moves": []
  },
  "supply_pipeline": {
    "overview": "马来西亚吉隆坡、新山与印尼雅加达/二线城市是 2026Q4–2027Q1 高端与中高端新开最密集区域。",
    "window_label": "2026年10月27日至11月26日",
    "month_highlights": [],
    "long_term_watch_note": "越南/太阳集团：万豪拟冠牌 10 家酒店（约 4,500 间客房），雅高涉及约 5,300 间客房，属较长期观察项目，并非已确认开业供应。",
    "watchlist_items": [],
    "city_supply_summary": [
      /* 只统计 watchlist_items 中 status≠opened 的未来供应，逐城项目数与房量须与观察名单一致（校验规则 city_supply_double_count） */
      { "city": "吉隆坡", "country_iso": "MYS", "country_zh": "马来西亚", "projects": 3, "rooms": 781, "dominant_tier": "奢华" }
    ],
    "structural_trends": {
      "branded_residences_note": "泰国与越南持续领跑亚太品牌公寓供应（C9 Hotelworks 口径），高端度假村普遍采用酒店+住宅双轮回款。",
      "conversion_note": "受融资利率与建造成本高企影响，存量翻牌（Conversion）成为国际与中资品牌切入东南亚的核心方式。"
    }
  },
  "investment_property": {
    "overview": "尽管利率上升，机构与本土财团仍在持续收购新加坡、曼谷与马来西亚门户城市酒店资产。",
    "disclaimer": "以上为公开披露的部分交易案例，并非交易总量统计。",
    "transactions": [],
    "investment_models": [
      { "key": "acquisition", "label": "资产收购", "desc": "收购门户城市的标志性资产，锁定高 ADR 长期现金流。" },
      { "key": "management", "label": "管理合同", "desc": "将本土业主物业资产与国际/中资运营商品牌及会员体系结合。" },
      { "key": "conversion", "label": "改造 / 换牌", "desc": "将现有存量酒店更换为新品牌并重新定位，规避新建周期与造价风险。" }
    ],
    "jinjiang_implication": "关注中型城市酒店的买家，将其视为改牌和管理合同的潜在合作伙伴；在测算业主回报时，充分考虑利率上升的影响。"
  },
  "risk_radar": {
    "overview": "季风洪水、中东能源冲击与本币贬值是年末主要运营风险，泰国出入境税费与多国加息需持续跟踪。",
    "disruptions": [
      {
        "id": "rk-01",
        "category": "disruption",
        "type_label": "洪水",
        "region": "泰国南部",
        "severity": "high",
        "summary": "11 月下旬泰南持续发布山洪预警；11/15–21 当周马来西亚赴泰游客下降 14.43%，合艾已在商场设立疏散点。",
        "action": "密切关注预警，提供灵活改期服务，泰南拓展项目提前完善防灾预案。",
        "source_name": "泰国气象厅 / 新海峡时报"
      }
    ],
    "regulatory": [
      {
        "id": "rk-04",
        "category": "regulatory",
        "type_label": "出境税",
        "region": "泰国",
        "severity": "medium",
        "effective_date": "待定（已暂缓）",
        "summary": "原定 1,000 泰铢（上限 5,000 泰铢）出境税已暂缓实施以保障 Q4 旅游业。",
        "action": "同步跟进 450 泰铢游客入境费（目标 2027 年实施）对入境成本的影响。",
        "source_name": "泰国财政部"
      }
    ],
    "management_priorities": ["每日跟踪预警", "完善应急预案", "关注泰国收费", "核查供应商成本"]
  },
  "events_calendar": {
    "overview": "各国旅游主管部门正将国际演唱会、峰会、体育赛事与无现金支付/旅游年打包结合，以拉长停留天数并提升 ADR。",
    "core_takeaway": "将客房套餐与各市场的演唱会、节庆活动及推广合作伙伴相结合，并提前规划旺季与未来 90 天档期。",
    "items": [
      {
        "id": "ev-202611-idn-bts",
        "title": "雅加达国际演唱会（Guns N' Roses / BTS）",
        "country_iso": "IDN",
        "country_zh": "印度尼西亚",
        "city": "雅加达",
        "category": "concert",
        "category_label": "演艺演唱会",
        "start_date": "2026-11-21",
        "end_date": "2026-12-29",
        "status": "upcoming",
        "expected_attendance": "单场 2.2 万+（含外籍观众）",
        "summary": "枪炮与玫瑰 11/21 登台 GBK Madya 体育场；防弹少年团（BTS）将于 12 月 26、27、29 日接档演出。",
        "opportunity": "推出与演唱会联动的客房套餐及高需求日动态溢价。",
        "source_name": "印尼旅游部 / Investortrust"
      }
    ]
  },
  "jinjiang_focus": {
    "overview": "锦江酒店在老挝开出东南亚首家锦江都城酒店，迪沙鲁 Renjoy 与雅加达 7 天优品持续推进；卢浮与丽笙在会员打通与门店扩容上同步发力。",
    "sea_six_brands": ["Ginco", "Renjoy", "锦江都城", "锦江之星", "麗枫", "7天优品"],
    "sea_projects": [
      {
        "hotel_name": "琅勃拉邦锦江都城酒店",
        "brand": "锦江都城",
        "country_iso": "LAO",
        "country_zh": "老挝",
        "city": "琅勃拉邦",
        "rooms": null,
        "status": "opened",
        "timeline": "2026年11月开业",
        "summary": "锦江都城在东南亚首家门店于 11 月中旬开业；品牌源自 1930 年代上海，全球已有 250+ 门店。"
      }
    ],
    "investor_activities": [
      {
        "date": "2026-11-17",
        "title": "Jin Jiang Hotels: Exclusive Roundtable, Laos Edition",
        "summary": "老挝专场投资者交流圆桌会举行，强化本地业主对接。"
      }
    ],
    "louvre_updates": [],
    "radisson_updates": [],
    "sea_team_playbook": "在与业主、合作伙伴及媒体的沟通中，充分利用老挝锦江都城开业、马来西亚 Renjoy 首店签约翻牌、Radisson Rewards 会员体系打通等三线协同成果作为谈判背书。",
    "sources": ["锦江酒店新闻稿（11月12日）", "The Edge Singapore", "Travel Weekly Asia", "HVS", "Republika", "卢浮酒店集团", "LoyaltyLobby", "丽笙酒店集团", "GlobeNewswire"]
  },
  "sources_index": [
    { "name": "各国央行（BI/BSP/BNM/BOT）", "category": "宏观与利率" }
  ]
}
```
