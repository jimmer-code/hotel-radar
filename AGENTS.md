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
   └── 前端（tencent 纯静态，零构建原生 ES Modules + 手写 SVG 图表 + 本地字体，零第三方库）
         web/ 「旅界雷达」牛皮纸老报纸（京华老宋体 + Old Standard TT + Special Elite）：
           #a1 第一版 要闻     头条、导读、今日数字、本周签约摘登、次条与简讯、本报评论；点标题展开剪报
           #a2 第二版 签约·交易 近七天各期收录的签约排成老机票（以 signings.json 台账为准，撕副券读全文）；月报在时加开业时刻表、交易券（翻面看折合）、城市在建榜
           #a3 第三版 气象·汇市 经营晴雨表（六项经营要素）、市场温度计、外汇兑换水单；月报在时加央行利率、六国行情、成本与风险、九十日行事历
           #a4 第四版 集团·品牌 三大阵营、全球客房榜（可排序）、集团档案卡、双雄擂台、阵营份额、品牌分布表
           #m  增刊 月刊       月报封面、本期要点、GOP 压力测试、锦江三线（data/monthly/ 有当月或前两月的月报才出版）
```

## 目录分工

| 路径 | 职责 |
|---|---|
| `industry/` | 行业配置与知识底库：`sources.json`、`taxonomy.json`、`catalog_seed.json`、`prompts/*.md` |
| `docs/data-contract.md` | 流水线 ↔ 前端唯一数据契约（改字段先改这里） |
| `pipeline/hradar/` | Python 流水线包：`config`/`industry`/`fetch`/`macro`/`catalog`/`llm`/`cluster`/`pipeline_stages/`/`validation/`/`edition` |
| `pipeline/tests/` | pytest 测试集（含契约校验、防幻觉闸门、端到端 mock 与架构守卫） |
| `web/` | 零构建纯静态前端：`js/paper/main.js` 入口（报头、切版、事件分派），`data.js`（读 latest/catalog/index 与月报并归一），`front`/`deals`/`weather`/`groups`/`monthly.js` 各管一版，`clip.js` 剪报，`util.js` 公用；`css/paper.css` 版式、`paper-parts.css` 票证与仪表、`paper-fonts.css` 由脚本生成。旧版前端备份在 `web/prototypes-legacy-v1/`、`web/prototypes-legacy-v2/`（月度投研报告版，含 PDF 导出；均不发布） |
| `deploy/` | `publish.sh`、`run-remote.sh`、`hotel.caddy`、`subset-fonts.py`（京华老宋体切子集） |

## 工程红线

1. 全部展示文案为**简体中文**，遵循第一原理性，能用 UI 直接表达就不堆文字说明，克制、直白、有数据支撑，严禁标题党与 AI 腔。
2. 零外部 CDN、零 Google Fonts；GeoJSON 与字体全部本地托管在 `web/`。
3. 确定性数据（头部集团季报规模、品牌矩阵、东南亚汇率、签约汇总计数）归 Python 与底库，绝不让 LLM 临场臆造数字。
4. 默认直连 OpenCode Go（`https://opencode.ai/zen/go/v1/chat/completions`，`deepseek-v4.1-flash`，`OPENCODE_API_KEY`，`max_tokens>=32000`），缺 key 回退 Magpie（`MAGPIE_API_KEY`）。
5. 单文件建议不超过 450 行，模块职责清晰。
6. 事实只能摘抄：写作模型的每条事实都要带原文逐字引文，程序核验不过就删（见 `docs/data-contract.md`「事实核验」）。历史数据有错只写 `industry/corrections.json`（签约字段用 `signing_overrides.json`），再 `hradar rebuild`，**不手改任何已发布 JSON**。

## 运行命令

```bash
cd pipeline && .venv/bin/pytest
cd pipeline && .venv/bin/python -m hradar run --out ../web/data
cd pipeline && .venv/bin/python -m hradar rebuild --data ../web/data --dry-run   # 按更正表重算全部派生文件
cd pipeline && .venv/bin/python -m hradar check --data ../web/data               # 契约 + 跨文件一致性闸门
cd pipeline && .venv/bin/python -m hradar audit --data ../web/data               # 独立模型抽检当天内容（需当天快照）
cd web && python3 -m http.server 8090
bash deploy/publish.sh [all|web|seed-data|pipeline|caddy]
# 只推月报（流水线不产月报，seed-data 会覆盖线上较新的 latest.json，别用它推月报）
rsync -az web/data/monthly/ ubuntu@43.131.233.151:/var/www/hotel-radar/data/monthly/
# 重切中文字体（UI 文案大改或底库加了生僻字时）；源字体取自 npm 包 @fontpkg/king-hwa-old-song@2.002.0，不进仓库
~/.venvs/main/bin/python -I deploy/subset-fonts.py /path/京華老宋体v2.002.ttf [线上 latest.json 等额外文件]
```

字体：京华老宋体作者声明可免费商用、可网页嵌入，但「不开源，勿修改字体文件或分发修改版」。按字切子集是否算修改没有明确说法，脚本保留了字体原有的版权与名称信息；若要严格合规，可向作者确认或改用思源宋体等 OFL 字体（换 `paper-fonts.css` 里的 KingHwa 两条即可）。

## 运维登记

- ops-hub 登记名：`hotel-radar`（`~/ops-hub/portfolio.yaml`，查看用 `ops info hotel-radar`）；改了部署方式、域名或数据路径后同步更新登记并跑 `ops docs`。
- 线上地址：`https://hotel.acity.me`（探活 `https://hotel.acity.me/healthz`），静态目录 `tencent:/var/www/hotel-radar`，Caddy 片段 `/etc/caddy/hotel.caddy`（来源 `deploy/hotel.caddy`）。
- 每日流水线：`instabox-agent-browser-x1dg:/data/home/hotel-radar/run-remote.sh`，cron `20 23 * * *`（UTC，即北京时间每日 `07:20`），日志 `/data/home/hotel-radar/log/run.log`。改完 `corrections.json` 想立即生效：`bash deploy/publish.sh pipeline` 后在 InstaBox 跑 `HR_REPUBLISH=1 /data/home/hotel-radar/run-remote.sh`（不拉取、不重跑，只重建、校验、推送、核对）。顺序：run → rebuild → check → 预压缩 → rsync --delay-updates → 线上哈希核对 → audit；失败、线上不一致、抽检超阈值都推 ntfy（`.env` 的 `NTFY_TOPIC`）。抽检结果在 `pipeline/.state/audit/`，原文快照在 `pipeline/.state/evidence/`（保留 90 天）。
