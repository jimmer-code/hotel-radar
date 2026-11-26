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
          "note": "泰铢近7日小幅走弱，利好中国赴泰旅游性价比"
        }
      ],
      "commodities": [
        {
          "code": "BRENT",
          "name": "布伦特原油",
          "price": 73.4,
          "unit": "美元/桶",
          "change_pct": -1.1,
          "note": "航油成本参考"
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

### 枚举约定
- `story.category`:
  - `signing`（签约与开业）
  - `competitor`（竞品大事件）
  - `operating`（经营要素）
  - `outbound`（中国酒管出海）
  - `market_data`（行业与业绩数据）
- `story.heat_trend`: `"up" | "down" | "flat" | "new" | "unknown"`
- `story.evidence_level`: `"strong" | "moderate" | "weak"`
- `signing.action`: `"signing" | "opening" | "conversion" | "jv" | "acquisition"`
- `signing.deal_model`: `"new_build" | "conversion" | "franchise" | "management" | "jv" | "partnership" | "undisclosed"`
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

---

## 3. `web/data/signings.json`（累计东南亚签约与开业台账）

跨日滚动累积（默认保留近 90 天去重记录），供「签约雷达」页筛选与统计。

```json
{
  "schema_version": 1,
  "updated_at": "2026-11-26T00:05:00Z",
  "window_days": 90,
  "total": 24,
  "items": [ /* 同 latest.json.signings_today 单条结构 */ ]
}
```

---

## 4. `web/data/index.json`（历史日报 + 周报索引）

```json
{
  "schema_version": 1,
  "latest": "2026-11-26",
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
  ]
}
```

---

## 5. 标准订阅与 AI 友好输出（借鉴 AIHOT）
- `web/feed.xml`：标准 RSS 2.0，输出最新 20 条中文精选动态
- `web/llms.txt`：纯文本 Markdown 索引，列出今日摘要、重点签约、经营要素与出海启示，便于 AI Agent 直接读取
