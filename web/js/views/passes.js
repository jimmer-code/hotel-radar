// 视图 2 · 签约登机牌库：国家聚合增量条 + 阵营/国家/模式筛选 + 画廊 ↔ 紧凑台账

import { boardingPass, starButton } from '../components/boarding-pass.js';
import { ledgerItems, state } from '../store.js';
import { ALL_HUBS, CAMP_LABEL, COUNTRY_SHORT, SIX, campDot, emptyState, esc, fmtNum } from '../util.js';

const local = { camp: 'all', country: '', model: '', mode: 'gallery' };
let root = null;

function aggregate(items) {
  const rowOf = (iso) => {
    const list = items.filter((s) => s.country_iso === iso);
    const rooms = list.reduce((a, s) => a + (Number(s.rooms) || 0), 0);
    const undisclosed = list.filter((s) => !s.rooms).length;
    return { iso, count: list.length, rooms, undisclosed };
  };
  const sea = SIX.map(rowOf).sort((a, b) => b.count - a.count || b.rooms - a.rooms);
  return [rowOf('CHN'), ...sea];
}

function aggBars(items) {
  const agg = aggregate(items);
  const maxC = Math.max(1, ...agg.map((a) => a.count));
  const maxR = Math.max(1, ...agg.map((a) => a.rooms));
  return `<div class="agg card">
    <div class="agg-head"><b>按区域聚合 · 签约笔数与已披露客房增量</b><span>近 ${esc(state.ledger?.window_days || 90)} 天滚动台账 · 共 ${items.length} 笔</span></div>
    <div class="agg-rows">${agg.map((a) => `
      <button type="button" class="agg-row${a.iso === 'CHN' ? ' is-home' : ''}${local.country === a.iso ? ' is-sel' : ''}" data-pass-country="${a.iso}" aria-pressed="${local.country === a.iso}">
        <span class="agg-c"><b class="mono">${a.iso}</b>${a.iso === 'CHN' ? '中国母港' : COUNTRY_SHORT[a.iso]}</span>
        <span class="agg-bars">
          <span class="agg-bar n" style="width:${(a.count / maxC) * 100}%"></span>
          <span class="agg-bar r" style="width:${a.rooms ? Math.max(3, (a.rooms / maxR) * 100) : 0}%"></span>
        </span>
        <span class="agg-v mono">${a.count} 笔<small>${a.rooms ? fmtNum(a.rooms) + ' 间' : (a.iso === 'CHN' ? '多城轻改推进' : '客房未披露')}${a.undisclosed && a.rooms ? ` +${a.undisclosed}笔未披露` : ''}</small></span>
      </button>`).join('')}</div>
    <p class="agg-legend"><i class="n"></i>签约笔数 <i class="r"></i>已披露客房</p>
  </div>`;
}

function filtered(items) {
  return items.filter((s) => (local.camp === 'all' || s.group_camp === local.camp)
    && (!local.country || s.country_iso === local.country)
    && (!local.model || s.deal_model === local.model));
}

function ledgerTable(list) {
  return `<div class="table-scroll card"><table class="ledger">
    <thead><tr><th>日期</th><th>集团</th><th>品牌</th><th>航线</th><th>目的地</th><th>合作模式</th><th class="num">客房</th><th>预计开业</th><th>业主 / 合作方</th><th>信源</th><th><span class="sr-only">收藏</span></th></tr></thead>
    <tbody>${list.map((s) => `<tr role="button" tabindex="0" data-open-signing="${esc(s.id)}">
      <td class="mono">${esc(String(s.date).slice(5))}</td>
      <td class="nowrap">${campDot(s.group_camp)}${esc(s.group_name)}</td>
      <td class="clip-cell">${esc(s.brand)}</td>
      <td class="mono nowrap">${esc(s.origin_code || '')} → <b>${esc(s.iata_code || '')}</b></td>
      <td class="nowrap">${esc(s.country_zh)} · ${esc(s.city)}</td>
      <td class="nowrap">${esc(s.deal_model_label)}</td>
      <td class="num mono">${s.rooms ? fmtNum(s.rooms) : '<span class="muted">未披露</span>'}</td>
      <td class="mono nowrap">${esc(s.expected_open)}</td>
      <td>${esc(s.partner)}</td>
      <td class="nowrap muted">${esc(s.source_name)}</td>
      <td>${starButton(`signing:${s.id}`)}</td></tr>`).join('')}</tbody></table></div>`;
}

function paint() {
  const items = ledgerItems();
  const list = filtered(items);
  root.querySelector('#pass-agg').innerHTML = aggBars(items);
  root.querySelector('#pass-count').textContent = `${list.length} / ${items.length} 笔`;
  root.querySelectorAll('[data-pass-camp]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.passCamp === local.camp)));
  root.querySelectorAll('[data-pass-mode]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.passMode === local.mode)));
  root.querySelector('#pass-country').value = local.country;
  root.querySelector('#pass-model').value = local.model;
  const out = root.querySelector('#pass-out');
  if (!list.length) out.innerHTML = emptyState('当前筛选下暂无签约', '试试放宽阵营或合作模式');
  else out.innerHTML = local.mode === 'gallery' ? `<div class="bp-grid">${list.map((s) => boardingPass(s)).join('')}</div>` : ledgerTable(list);
}

export function syncPassesCountry(iso) {
  local.country = iso || '';
  if (root && root.isConnected) paint();
}

export function renderPasses(el) {
  root = el;
  local.country = state.country || local.country;
  const items = ledgerItems();
  const models = [...new Map(items.map((s) => [s.deal_model, s.deal_model_label])).entries()];
  el.innerHTML = `
  <div class="wrap">
    <div class="page-head">
      <div><p class="eyebrow">SIGNING LEDGER</p><h1 class="page-h">签约登机牌库</h1>
      <p class="page-sub">每一笔中国大本营升级与东南亚签约、翻牌、合资，都是一张可核验的登机牌。点击任意票卡打开 Folio 深读。</p></div>
    </div>
    <div id="pass-agg"></div>
    <div class="toolbar card">
      <div class="seg" role="group" aria-label="阵营">
        ${['all', 'global', 'sea_local', 'china'].map((c) => `<button type="button" class="seg-btn" data-pass-camp="${c}">${c === 'all' ? '全部' : CAMP_LABEL[c]}</button>`).join('')}
      </div>
      <label class="sel"><span>区域</span><select id="pass-country"><option value="">全部（中国 + 六国）</option>${ALL_HUBS.map((c) => `<option value="${c}">${c === 'CHN' ? '中国内地' : COUNTRY_SHORT[c]} ${c}</option>`).join('')}</select></label>
      <label class="sel"><span>合作模式</span><select id="pass-model"><option value="">全部模式</option>${models.map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join('')}</select></label>
      <span class="count mono" id="pass-count"></span>
      <div class="seg seg-end" role="group" aria-label="视图切换">
        <button type="button" class="seg-btn" data-pass-mode="gallery">登机牌画廊</button>
        <button type="button" class="seg-btn" data-pass-mode="ledger">紧凑台账表</button>
      </div>
    </div>
    <div id="pass-out"></div>
  </div>`;

  el.querySelector('.toolbar').addEventListener('click', (e) => {
    const c = e.target.closest('[data-pass-camp]');
    const m = e.target.closest('[data-pass-mode]');
    if (c) local.camp = c.dataset.passCamp;
    if (m) local.mode = m.dataset.passMode;
    if (c || m) paint();
  });
  el.querySelector('#pass-agg').addEventListener('click', (e) => {
    const b = e.target.closest('[data-pass-country]');
    if (!b) return;
    local.country = local.country === b.dataset.passCountry ? '' : b.dataset.passCountry;
    paint();
  });
  el.querySelector('#pass-country').addEventListener('change', (e) => { local.country = e.target.value; paint(); });
  el.querySelector('#pass-model').addEventListener('change', (e) => { local.model = e.target.value; paint(); });
  paint();
}
