// 视图 5 · 品牌房卡矩阵：竞争空白热力棋盘（档次 × 阵营 / 六国）↔ 实体酒店房卡墙

import { brandNews, state } from '../store.js';
import { CAMPS, CAMP_LABEL, COUNTRY_SHORT, SIX, campDot, emptyState, esc } from '../util.js';

const local = { mode: 'board', axis: 'camp', camp: 'all', country: '', q: '' };
let root = null;
let newsCache = new Map();

const tiers = () => [...(state.catalog?.tiers || [])].sort((a, b) => a.order - b.order);
const allBrands = () => state.catalog?.brands || [];

function news(b) {
  if (!newsCache.has(b.id)) newsCache.set(b.id, brandNews(b).count);
  return newsCache.get(b.id);
}

function pass(b) {
  if (local.camp !== 'all' && b.camp !== local.camp) return false;
  if (local.country && !(b.sea_countries || []).includes(local.country)) return false;
  if (local.q) {
    const hay = `${b.name_zh} ${b.name_en} ${b.group_name} ${b.positioning || ''}`.toLowerCase();
    if (!local.q.toLowerCase().split(/\s+/).filter(Boolean).every((t) => hay.includes(t))) return false;
  }
  return true;
}

function bchip(b) {
  const n = news(b);
  return `<button type="button" class="bchip camp-${esc(b.camp)}" data-open-brand="${esc(b.id)}" title="${esc(`${b.group_name} · ${b.positioning || ''}`)}">
    ${esc(b.name_zh)}${n ? '<i class="news-dot" aria-label="今日有动态"></i>' : ''}</button>`;
}

function board() {
  const cols = local.axis === 'camp' ? CAMPS : SIX;
  const label = (c) => (local.axis === 'camp' ? `${campDot(c)}${CAMP_LABEL[c]}` : `<b class="mono">${c}</b>${COUNTRY_SHORT[c]}`);
  const list = allBrands().filter(pass);
  const inCol = (b, c) => (local.axis === 'camp' ? b.camp === c : (b.sea_countries || []).includes(c));
  const showGap = local.camp === 'all' || local.camp === 'china';
  const colCount = (c) => list.filter((b) => inCol(b, c)).length;

  const rows = tiers().map((t) => {
    const cells = cols.map((c) => {
      const bs = list.filter((b) => b.tier === t.key && inCol(b, c));
      const density = Math.min(bs.length, 4);
      let gap = '';
      if (showGap && local.axis === 'camp' && c === 'china' && !bs.length) {
        gap = '<span class="gap-note"><b>暂无主力落点</b>潜在机会带</span>';
      } else if (showGap && local.axis === 'country' && !bs.some((b) => b.camp === 'china')) {
        gap = '<span class="gap-tag">中资空白</span>';
      }
      const isGap = gap && !bs.length;
      return `<div class="bcell d${density}${isGap ? ' is-gap' : ''}" role="cell">${bs.map(bchip).join('')}${gap}</div>`;
    }).join('');
    return `<div class="brow" role="row"><div class="btier tier-${esc(t.key)}" role="rowheader"><b>${esc(t.label)}</b><small class="mono">${esc(t.adr_band_usd)}</small></div>${cells}</div>`;
  }).join('');

  return `<div class="board-scroll card"><div class="bboard axis-${local.axis}" role="table" aria-label="品牌竞争空白棋盘" style="--cols:${cols.length}">
    <div class="brow bhead" role="row"><div class="btier" role="columnheader">档次 \\ ${local.axis === 'camp' ? '阵营' : '国家'}</div>
    ${cols.map((c) => `<div class="bcol" role="columnheader">${label(c)}<small class="mono">${colCount(c)}</small></div>`).join('')}</div>
    ${rows}
  </div></div>
  <p class="board-legend"><span><i class="lg d1"></i><i class="lg d2"></i><i class="lg d3"></i><i class="lg d4"></i>落子密度</span><span><i class="news-dot"></i>今日有新闻/签约</span><span><i class="lg gap"></i>中国出海空白 · 潜在机会带</span><span class="muted">点击任意品牌打开品牌档案</span></p>`;
}

const CHIP_SVG = '<svg class="kc-chip" viewBox="0 0 30 22" aria-hidden="true"><rect x=".5" y=".5" width="29" height="21" rx="4"/><path d="M10 .5v21M20 .5v21M.5 8h9.5M20 8h9.5M.5 14h9.5M20 14h9.5M10 11h10"/></svg>';
const NFC_SVG = '<svg class="kc-nfc" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 8.5a5 5 0 0 1 0 7M10.5 6a8.5 8.5 0 0 1 0 12M14 3.5a12 12 0 0 1 0 17"/></svg>';

function keycard(b) {
  const t = tiers().find((x) => x.key === b.tier);
  const set = new Set(b.sea_countries || []);
  const n = news(b);
  return `<article class="keycard tier-${esc(b.tier)}" role="button" tabindex="0" data-open-brand="${esc(b.id)}" aria-label="${esc(`${b.name_zh} 品牌档案`)}">
    <div class="kc-ribbon"></div>
    <div class="kc-top">${CHIP_SVG}<span class="kc-tier">${esc(b.tier_label)}<small class="mono">${esc(t?.adr_band_usd || '')}</small></span>${NFC_SVG}</div>
    <h3 class="kc-zh">${esc(b.name_zh)}</h3>
    <p class="kc-en">${esc(b.name_en)}</p>
    <p class="kc-group">${campDot(b.camp)}${esc(b.group_name)}</p>
    <div class="kc-dots" aria-label="东南亚布局">${SIX.map((c) => `<span class="${set.has(c) ? 'on' : ''}" title="${COUNTRY_SHORT[c]}"><i></i>${c.slice(0, 2)}</span>`).join('')}</div>
    ${n ? `<span class="kc-news"><i class="news-dot"></i>今日 ${n} 条动态</span>` : '<span class="kc-news muted">今日无动态</span>'}
  </article>`;
}

function wall() {
  const order = new Map(tiers().map((t) => [t.key, t.order]));
  const list = allBrands().filter(pass)
    .sort((a, b) => (order.get(a.tier) - order.get(b.tier)) || CAMPS.indexOf(a.camp) - CAMPS.indexOf(b.camp));
  return list.length ? `<div class="kc-grid">${list.map(keycard).join('')}</div>` : emptyState('没有匹配的品牌', '试试更换关键词或筛选条件');
}

function paint() {
  root.querySelectorAll('[data-br-mode]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.brMode === local.mode)));
  root.querySelectorAll('[data-br-axis]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.brAxis === local.axis)));
  root.querySelectorAll('[data-br-camp]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.brCamp === local.camp)));
  root.querySelector('#br-axis').hidden = local.mode !== 'board';
  const n = allBrands().filter(pass).length;
  root.querySelector('#br-count').textContent = `${n} / ${allBrands().length} 个品牌`;
  root.querySelector('#br-out').innerHTML = local.mode === 'board' ? board() : wall();
}

export function renderBrands(el) {
  root = el;
  newsCache = new Map();
  el.innerHTML = `
  <div class="wrap">
    <div class="page-head"><div><p class="eyebrow">BRAND KEYCARDS</p><h1 class="page-h">品牌房卡矩阵 · 竞争空白棋盘</h1>
      <p class="page-sub">17 家集团、${allBrands().length} 个主力品牌按 7 大档次落子。先看空白，再谈机会。</p></div></div>
    <div class="toolbar card">
      <div class="seg" role="group" aria-label="视图">
        <button type="button" class="seg-btn" data-br-mode="board">竞争空白棋盘</button>
        <button type="button" class="seg-btn" data-br-mode="wall">实体房卡墙</button>
      </div>
      <div class="seg" role="group" id="br-axis" aria-label="横轴">
        <button type="button" class="seg-btn" data-br-axis="camp">按 3 大阵营</button>
        <button type="button" class="seg-btn" data-br-axis="country">按东南亚 6 国</button>
      </div>
      <div class="seg" role="group" aria-label="阵营">${['all', ...CAMPS].map((c) => `<button type="button" class="seg-btn" data-br-camp="${c}">${c === 'all' ? '全部' : CAMP_LABEL[c]}</button>`).join('')}</div>
      <label class="sel"><span>国家</span><select id="br-country"><option value="">全部</option>${SIX.map((c) => `<option value="${c}">${COUNTRY_SHORT[c]}</option>`).join('')}</select></label>
      <label class="search-field"><span class="sr-only">搜索品牌</span><input id="br-q" type="search" placeholder="搜品牌 / 集团 / 定位" autocomplete="off"></label>
      <span class="count mono" id="br-count"></span>
    </div>
    <div id="br-out"></div>
  </div>`;

  el.querySelector('.toolbar').addEventListener('click', (e) => {
    const m = e.target.closest('[data-br-mode]');
    const a = e.target.closest('[data-br-axis]');
    const c = e.target.closest('[data-br-camp]');
    if (m) local.mode = m.dataset.brMode;
    if (a) local.axis = a.dataset.brAxis;
    if (c) local.camp = c.dataset.brCamp;
    if (m || a || c) paint();
  });
  const sel = el.querySelector('#br-country');
  sel.value = local.country;
  sel.addEventListener('change', () => { local.country = sel.value; paint(); });
  const q = el.querySelector('#br-q');
  q.value = local.q;
  q.addEventListener('input', () => { local.q = q.value.trim(); paint(); });
  paint();
}
