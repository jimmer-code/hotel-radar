// 视图 1 · 今日案头：晨间头版条 → 中国母港 × 东南亚六国航站板 + 缩略选区图 → 登机牌流 | 深度研报 & 出海启示

import { boardingPass, starButton } from '../components/boarding-pass.js';
import { createMiniMap, loadCountries } from '../components/asean-mini-map.js';
import { signingsToday, state, stories } from '../store.js';
import { ALL_HUBS, SIGNAL_TONE, emptyState, esc, fmtNum, fmtPct, icon, trendTone } from '../util.js';

let root = null;
let miniMap = null;
let onPickCountry = null;

const WEEK = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];

export function fmtFx(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return '—';
  if (n >= 100) return n.toLocaleString('zh-CN', { maximumFractionDigits: 0 });
  if (n >= 1) return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return n.toFixed(4);
}

function dateLine(ed) {
  const d = new Date(`${ed}T00:00:00`);
  if (Number.isNaN(d.getTime())) return ed || '';
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日 · ${WEEK[d.getDay()]}`;
}

function hero(ed) {
  const s = ed.summary || {};
  const m = s.metrics || {};
  const h = ed.source_health || {};
  const ok = m.sources_ok ?? h.ok;
  const total = m.sources_total ?? h.total;
  const chnCount = (ed.stories || []).filter((x) => x.country_iso === 'CHN').length;
  const tiles = [
    ['今日精选', m.stories_count, '条', chnCount ? `中国内地 ${chnCount} + 东南亚 ${m.sea_stories_count ?? ''}` : '入选编辑部精选'],
    ['东南亚热点', m.sea_stories_count, '条', '东南亚六国强相关'],
    ['新签约与升级', m.new_signings_count, '笔', '签约 / 翻牌 / 合资'],
    ['信源在线', `${ok ?? '—'}<i>/${total ?? '—'}</i>`, '', `今日抓取 ${fmtNum(h.items_fetched)} 条`],
  ];
  return `
  <section class="hero card">
    <div class="hero-txt">
      <p class="eyebrow"><span class="live-dot" aria-hidden="true"></span>晨间头版 · ${esc(dateLine(ed.edition))}</p>
      <h1 class="hero-h">${esc(s.headline || '今日暂无头条')}</h1>
      <p class="hero-lede">${esc(s.overview || '')}</p>
    </div>
    <dl class="hero-metrics">
      ${tiles.map(([k, v, u, note]) => `<div class="metric"><dt>${k}</dt><dd><b class="mono">${v ?? '—'}</b>${u ? `<span>${u}</span>` : ''}</dd><small>${esc(note)}</small></div>`).join('')}
    </dl>
  </section>`;
}

function destCard(d) {
  const tone = trendTone(d.fx_7d_pct);
  const arrow = tone === 'down' ? '▼' : tone === 'up' ? '▲' : '◆';
  const sel = state.country === d.iso;
  if (d.iso === 'CHN') {
    const cnyRow = (state.edition?.operating_factors?.macro?.fx || []).find((x) => x.code === 'CNY');
    const usdRate = cnyRow?.usd_rate ? Number(cnyRow.usd_rate).toFixed(2) : null;
    return `
    <article class="dest is-home${sel ? ' is-sel' : ''}" role="button" tabindex="0" data-country="CHN" aria-pressed="${sel}"
      aria-label="${esc(`中国内地大本营：今日动态${d.stories_count}条，签约与升级${d.signings_count}笔，点击筛选`)}">
      <div class="home-l">
        <div class="dest-top">
          <span class="home-pill">大本营</span>
          <span class="dest-iso mono">CHN</span>
          <span class="dest-zh">${esc(d.zh)}</span>
          <span class="pulse tone-${SIGNAL_TONE[d.pulse_signal] || 'pos'}">${esc(d.pulse_label || '母港双线')}</span>
        </div>
        <div class="home-hub-row">
          <span class="dest-hub mono">${esc(d.hub_code)}</span>
          <span class="dest-city">${esc(d.hub_city)} · 总部统筹与出海母港</span>
        </div>
      </div>
      <div class="home-mid">
        <p class="dest-note">${esc(d.market_note || '')}</p>
        <div class="dest-fx">
          <span class="mono">${usdRate ? `1 USD = ${usdRate} CNY` : 'CNY 人民币计价基准'}</span>
          <span class="fx-chg ${tone}" title="人民币对美元近 7 日变动">${arrow} ${esc(fmtPct(d.fx_7d_pct))}<small>7日</small></span>
        </div>
      </div>
      <dl class="dest-stats home-stats">
        <div><dt>国内动态</dt><dd class="mono">${esc(d.stories_count)}</dd></div>
        <div><dt>升级/签约</dt><dd class="mono">${esc(d.signings_count)}</dd></div>
        <div><dt>热度</dt><dd class="mono">${esc(d.heat || '—')}</dd></div>
      </dl>
    </article>`;
  }
  return `
  <article class="dest${sel ? ' is-sel' : ''}" role="button" tabindex="0" data-country="${esc(d.iso)}" aria-pressed="${sel}"
    aria-label="${esc(`${d.zh}：今日动态${d.stories_count}条，签约${d.signings_count}笔，点击筛选`)}">
    <div class="dest-top">
      <span class="dest-iso mono">${esc(d.iso)}</span><span class="dest-zh">${esc(d.zh)}</span>
      <span class="pulse tone-${SIGNAL_TONE[d.pulse_signal] || 'neu'}">${esc(d.pulse_label || '')}</span>
    </div>
    <div class="dest-hub mono">${esc(d.hub_code)}</div>
    <div class="dest-city">${esc(d.hub_city)}</div>
    <dl class="dest-stats">
      <div><dt>今日动态</dt><dd class="mono">${esc(d.stories_count)}</dd></div>
      <div><dt>签约</dt><dd class="mono">${esc(d.signings_count)}</dd></div>
      <div><dt>新增客房</dt><dd class="mono">${d.new_rooms ? fmtNum(d.new_rooms) : '—'}</dd></div>
    </dl>
    <div class="dest-fx">
      <span class="mono">1 CNY = ${esc(fmtFx(d.fx_cny_to_local))} ${esc(d.fx_code)}</span>
      <span class="fx-chg ${tone}" title="本币对美元近 7 日变动；走弱利好中国客源出行成本">${arrow} ${esc(fmtPct(d.fx_7d_pct))}<small>7日</small></span>
    </div>
    <p class="dest-note">${esc(d.market_note || '')}</p>
    <div class="dest-heat" title="市场热度 ${esc(d.heat)}"><i style="width:${Math.max(4, Math.min(100, Number(d.heat) || 0))}%"></i><span class="mono">${esc(d.heat)}</span></div>
  </article>`;
}

function storyItem(s) {
  const d = s.deep_analysis;
  const trend = { up: '热度上行', down: '热度回落', new: '今日新入', flat: '持续跟踪' }[s.heat_trend] || '';
  return `
  <article class="story${d ? ' is-deep' : ''}" role="button" tabindex="0" data-open-story="${esc(s.id)}">
    <div class="story-meta">
      <span class="chip chip-cat cat-${esc(s.category)}">${esc(s.category_label)}</span>
      ${s.iata_code ? `<span class="chip chip-iata mono">${esc(s.iata_code)}</span>` : ''}
      ${d ? `<span class="read-badge">${icon('desk', 13)}${esc(d.read_minutes || 3)} 分钟深读</span>` : '<span class="read-badge is-flash">快讯</span>'}
      <span class="story-score mono" title="重要度">${esc(s.importance)}</span>
      ${starButton(`story:${s.id}`)}
    </div>
    <h3 class="story-t">${esc(s.title)}</h3>
    <p class="story-lede">${esc(d ? d.lede : s.summary)}</p>
    <p class="story-foot">${esc(s.country_zh)}${s.city ? ' · ' + esc(s.city) : ''} · 信源 ${(s.sources || []).length} · ${esc(trend)}</p>
  </article>`;
}

function insightNote(ins, i) {
  const anchors = (ins.anchored_story_ids || []).map((id) => (state.edition.stories || []).find((s) => s.id === id)).filter(Boolean);
  return `
  <article class="note" id="note-${esc(ins.id)}">
    <header class="note-head"><span class="note-no mono">${String(i + 1).padStart(2, '0')}</span><h3>${esc(ins.title)}</h3>${starButton(`insight:${ins.id}`)}</header>
    <dl class="note-body">
      <div class="n-th"><dt>核心研判</dt><dd>${esc(ins.thesis)}</dd></div>
      <div class="n-act"><dt>中国酒管可执行动作</dt><dd>${esc(ins.action_for_china)}</dd></div>
      <div class="n-risk"><dt>风险红线</dt><dd>${esc(ins.risk_watch)}</dd></div>
    </dl>
    <footer class="note-foot">
      <div class="note-anchors">${anchors.map((s) => `<button type="button" class="anchor-link" data-open-story="${esc(s.id)}"><span class="mono">${esc(s.iata_code || s.country_iso)}</span>${esc(s.title.length > 18 ? s.title.slice(0, 18) + '…' : s.title)}</button>`).join('')}</div>
      <button type="button" class="btn btn-ghost btn-sm" data-copy="insight:${esc(ins.id)}">${icon('copy', 14)}复制启示</button>
    </footer>
  </article>`;
}

function renderStreams() {
  if (!root) return;
  const c = state.country;
  const passes = signingsToday().filter((s) => !c || s.country_iso === c);
  const st = stories().filter((s) => !c || s.country_iso === c);
  const dest = (state.edition.destinations || []).find((d) => d.iso === c);

  const fb = root.querySelector('#desk-filter');
  fb.hidden = !c;
  fb.innerHTML = c ? `<span>${icon('search', 14)}已筛选 <b>${esc(dest?.zh || c)}</b> <span class="mono">${esc(c)}</span> · 签约 ${passes.length} 张 · 报道 ${st.length} 篇</span>
    <button type="button" class="btn btn-sm" data-country-clear>查看全部（中国 + 六国）</button>` : '';

  root.querySelector('#desk-pass-count').textContent = `${passes.length} 张`;
  root.querySelector('#desk-story-count').textContent = `${st.length} 篇 · 深读 ${st.filter((s) => s.deep_analysis).length}`;
  root.querySelector('#desk-passes').innerHTML = passes.length
    ? `<div class="bp-stream">${passes.map((s) => boardingPass(s)).join('')}</div>`
    : emptyState(`${dest?.zh || ''}今日暂无签约登机牌`, '可点击「查看全部」复位');
  root.querySelector('#desk-stories').innerHTML = st.length
    ? `<div class="story-list">${st.map(storyItem).join('')}</div>`
    : emptyState('该国今日暂无报道');

  root.querySelectorAll('.dest').forEach((el) => {
    const on = el.dataset.country === c;
    el.classList.toggle('is-sel', on);
    el.setAttribute('aria-pressed', String(on));
  });
  root.querySelector('.board-grid')?.classList.toggle('has-sel', Boolean(c));
  if (miniMap) miniMap.setSelected(c);
}

export function updateDeskFilter() { renderStreams(); }

export function renderDesk(el, { onCountry }) {
  root = el;
  onPickCountry = onCountry;
  const ed = state.edition;
  const orderOf = (iso) => { const idx = ALL_HUBS.indexOf(iso); return idx === -1 ? 99 : idx; };
  const dests = [...(ed.destinations || [])].sort((a, b) => orderOf(a.iso) - orderOf(b.iso));
  const ins = ed.outbound_insights || [];
  el.innerHTML = `
  <div class="wrap">
    ${hero(ed)}
    <section class="board-sec" aria-labelledby="board-h">
      <div class="sec-head">
        <div><p class="eyebrow">CHINA HUB × ASEAN BOARD</p><h2 id="board-h">中国母港 × 东南亚六国航站板</h2></div>
        <p class="sec-note">上方为中国大本营母港（深圳/上海），下方为东南亚六国；点击卡片或地图板块联动筛选</p>
      </div>
      <div class="board-layout">
        <div class="board-grid">${dests.map(destCard).join('')}</div>
        <aside class="mm-slot card" aria-label="中国母港与东南亚六国缩略选区图">
          <div class="mm-head"><b>母港 × 六国选区</b><span>点选板块筛选</span></div>
          <div class="mm-box" id="mini-map"><div class="mm-loading">地图加载中…</div></div>
          <p class="mm-legend"><i class="lg-on"></i>已选 <i class="lg-home"></i>母港 <i class="lg-six"></i>六国 <i class="lg-land"></i>其他</p>
        </aside>
      </div>
      <div class="filterbar" id="desk-filter" hidden></div>
    </section>
    <section class="stage">
      <div class="stage-l">
        <div class="sec-head sm"><div><p class="eyebrow">BOARDING PASSES</p><h2>今日签约登机牌流</h2></div><span class="count mono" id="desk-pass-count"></span></div>
        <div id="desk-passes"></div>
      </div>
      <div class="stage-r">
        <div class="sec-head sm"><div><p class="eyebrow">FOLIO PICKS</p><h2>深度研报精选</h2></div><span class="count" id="desk-story-count"></span></div>
        <div id="desk-stories"></div>
        <div class="sec-head sm mt"><div><p class="eyebrow">OUTBOUND MEMO</p><h2>今日出海启示</h2></div><span class="count">${ins.length} 条</span></div>
        <div class="notes">${ins.length ? ins.map(insightNote).join('') : emptyState('今日暂无出海启示')}</div>
      </div>
    </section>
  </div>`;

  renderStreams();

  miniMap = null;
  const box = el.querySelector('#mini-map');
  loadCountries().then((features) => {
    if (!box.isConnected) return;
    const counts = Object.fromEntries(dests.map((d) => [d.iso, d.stories_count]));
    miniMap = createMiniMap(box, { features, selected: state.country, counts, onSelect: (iso) => onPickCountry && onPickCountry(iso) });
  }).catch(() => { box.innerHTML = '<div class="mm-loading">地图数据暂不可用</div>'; });
}
