# 旅界雷达 · Hotel Radar

[![Live](https://img.shields.io/badge/live-hotel.acity.me-8a5a2b)](https://hotel.acity.me) [![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE)

[![旅界雷达](.github/assets/screenshot.jpg)](https://hotel.acity.me)

东南亚与全球酒店业的每日情报，排成一份老报纸。面向做酒店出海和竞品研究的人：每天早上 7:30 出一期，看完就知道昨天行业里发生了什么、谁签了什么项目、汇率和经营环境怎么变。

**线上：<https://hotel.acity.me>**

## 四个版面

- **第一版 要闻**：头条、导读、今日数字、本周签约摘登、简讯和本报评论，点标题展开原文剪报。
- **第二版 签约·交易**：近七天的签约做成一张张老机票，撕开副券读全文；月报期加开业时刻表和城市在建榜。
- **第三版 气象·汇市**：六项经营要素的「经营晴雨表」、市场温度计、东南亚六国汇率兑换水单。
- **第四版 集团·品牌**：三大阵营、全球客房榜、17 家集团档案和双雄擂台、48 个品牌的空白矩阵。
- 还有月刊增刊、RSS 和 `llms.txt` 输出，以及四套浅色主题。

## 怎么做到可信

- **事实只能摘抄。** 写作模型写的每条事实都必须带原文逐字引文，程序核对不上就删掉。
- **数字不让模型编。** 集团规模、品牌矩阵、汇率、签约计数都由 Python 和底库计算。
- **出错只走更正表。** 历史数据有误就写进 `industry/corrections.json` 再重建，不手改已发布的数据。
- 39 个信源，各自有健康时钟；同一事件 14 天内的报道自动归组。

```text
RSS / Google News / 外汇源 → 抓取与分级 → 语义聚类 → 盲评打分 → 写作与签约抽取 → 溯源闸门 → 静态 JSON
前端：零构建原生 ES Modules + 手写 SVG 图表 + 本地字体，零第三方库
```

## 本地运行

```bash
cd pipeline
uv venv && uv pip install -e '.[dev]'
.venv/bin/pytest
.venv/bin/python -m hradar run --out ../web/data     # 跑一期（需要 LLM API Key）
.venv/bin/python -m hradar check --data ../web/data  # 契约与跨文件一致性检查
cd ../web && python3 -m http.server 8100
```

开发约定见 [`AGENTS.md`](AGENTS.md)。

---

## English

**Hotel Radar** is a daily hospitality-industry briefing for Southeast Asia and the world, designed as a vintage four-page newspaper: front-page news, a signings and deals page (each signing is an old airline ticket), an operating-weather and FX page, and a page on 17 hotel groups and 48 brands. Live at <https://hotel.acity.me>.

Trust rules: every fact the model writes must carry a verbatim quote from its source or it gets dropped; numbers such as group size, FX and signing counts come from Python and a curated base dataset, never from the model; corrections go through a corrections file and a rebuild. 39 sources, a zero-build vanilla JS frontend with hand-drawn SVG charts, and static hosting with no database.

## License

Code: [MIT](LICENSE). Bundled fonts keep their own licenses.
