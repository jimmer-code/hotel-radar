# hotel-radar · 旅界雷达（东南亚与全球酒店行业每日情报）

面向东南亚酒店市场出海与竞品研究从业者的轻量每日情报站（线上拟用域名：`https://hotel.acity.me`）。吸收了 **AIHOT** 的配置解耦、盲评打分、14 天事件归组、强溯源防幻觉闸门、RSS/`llms.txt` 输出，以及 **jimmy-world** 的交互式亚洲地图舞台、确定性宏观数据层与零数据库纯静态发布架构。

## 核心架构

```text
[上游] 免费公开旅业 RSS（Hospitality Net / TTG Asia / TopHotel / Hotel Dive / Skift / 集团新闻室）
       + 中英双语 Google News 定向主题 RSS + 免费外汇/宏观源
   ├── 每日流水线（InstaBox cron，每天北京时间 07:30 跑一轮，零数据库）
   │     industry/ 配置 (sources/taxonomy/prompts/catalog_seed)
   │     → fetch.py (源健康时钟 + 汇总稿隔离 + 权威分级)
   │     → cluster.py (语义+实体聚类 + 14 天滚动事件归组)
   │     → pipeline_stages/ (盲评打分 → 中文写作与签约结构化抽取 → 每日合成与出海启示)
   │     → macro.py (东南亚汇率 + 油价确定性数据)
   │     → validation/ (契约校验 + 确定性修辞净化 + 数字/实体溯源防幻觉闸门)
   │     → edition.py (latest.json / editions/YYYY-MM-DD.json / signings.json / catalog.json / index.json / feed.xml / llms.txt)
   │     → rsync 到 tencent /var/www/hotel-radar/data/
   └── 前端（tencent 纯静态，零构建原生 ES Modules + 本地 d3/GeoJSON/字体）
         web/ (交互式亚洲与东南亚地图 + 今日速览/出海启示 + 签约雷达台账 + 经营要素 + 头部规模 + 品牌矩阵，适配手机与电脑)
```

## 目录分工

| 路径 | 职责 |
|---|---|
| `industry/` | 行业配置与知识底库：`sources.json`、`taxonomy.json`、`catalog_seed.json`、`prompts/*.md` |
| `docs/data-contract.md` | 流水线 ↔ 前端唯一数据契约（改字段先改这里） |
| `pipeline/hradar/` | Python 流水线包：`config`/`industry`/`fetch`/`macro`/`catalog`/`llm`/`cluster`/`pipeline_stages/`/`validation/`/`edition` |
| `pipeline/tests/` | pytest 测试集（含契约校验、防幻觉闸门、端到端 mock 与架构守卫） |
| `web/` | 零构建纯静态前端（Apple Design + `gemini-frontend-design` 规范，无外部 CDN） |
| `deploy/` | `publish.sh`、`run-remote.sh`、`hotel.caddy` |

## 工程红线

1. 全部展示文案为**简体中文**，克制、直白、有数据支撑，严禁标题党与 AI 腔。
2. 零外部 CDN、零 Google Fonts；d3、GeoJSON、字体全部本地托管在 `web/`。
3. 确定性数据（头部集团季报规模、品牌矩阵、东南亚汇率、签约汇总计数）归 Python 与底库，绝不让 LLM 临场臆造数字。
4. 默认直连 OpenCode Go（`https://opencode.ai/zen/go/v1/chat/completions`，`deepseek-v4.1-flash`，`OPENCODE_API_KEY`，`max_tokens>=32000`），缺 key 回退 Magpie（`MAGPIE_API_KEY`）。
5. 单文件建议不超过 450 行，模块职责清晰。

## 待与朋友确认（后续微调清单）

- [ ] 业务档次重心：当前按全档次（经济/中端/中高端/高端/奢华/生活方式/服务式公寓）均衡监测；确认她更偏经济中端加盟出海还是中高端/度假村开发后，可调整 `industry/prompts/score.md` 权重与「出海启示」视角。
- [ ] 重点国别优先级：当前覆盖东南亚核心六国（泰/越/印尼/马/新/菲）及柬老缅，附国际巨头与中国头部酒管对照。
- [ ] 是否需要每周一飞书/微信推送或加轻量访问口令（当前默认公开访问 `hotel.acity.me`）。

## 运行命令

```bash
cd pipeline && .venv/bin/pytest
cd pipeline && .venv/bin/python -m hradar run --out ../web/data
cd web && python3 -m http.server 8090
```
