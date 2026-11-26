// 视图 4 · 头部规模观测台：四象限气泡图 + 双集团并排 PK 对比器 + 17 家集团可排序榜

import { brandsOfGroup, groupById, state } from '../store.js';
import { CAMP_LABEL, COUNTRY_SHORT, SIX, campDot, esc, fmtNum, fmtWan, toast } from '../util.js';

const PRESETS = [['jinjiang', 'hworld', '锦江 vs 华住'], ['jinjiang', 'accor', '锦江 vs 雅高'], ['marriott', 'hilton', '万豪 vs 希尔顿'], ['accor', 'archipelago', '雅高 vs 群岛']];
const SORTS = { global_rooms: '全球客房', global_properties: '门店数', pipeline_ratio_pct: '在建占比', pipeline_rooms: '在建客房' };
const pk = { a: 'jinjiang', b: 'hworld', next: 'a' };
const rank = { camp: 'all', sort: 'global_rooms' };
let root = null;

const groups = () => state.catalog?.groups || [];
const short = (g) => g.name_zh.replace(/(酒店集团|国际|集团|酒店)$/, '') || g.name_zh;

// ---------- 四象限气泡 ----------
export function drawBubbles() {
  const d3 = window.d3;
  const box = root?.querySelector('#bubble-box');
  if (!box || !d3) return;
  const data = groups();
  const W = Math.max(300, box.clientWidth || 900);
  const small = W < 640;
  const H = small ? 400 : 470;
  const m = { l: small ? 40 : 56, r: small ? 12 : 28, t: 22, b: 46 };
  const x = d3.scaleLog().domain([1e4, 2.6e6]).range([m.l, W - m.r]);
  const y = d3.scaleLinear().domain([20, 58]).range([H - m.b, m.t]);
  const r = d3.scaleSqrt().domain([0, d3.max(data, (g) => g.global_properties)]).range([3, small ? 17 : 28]);
  const mx = d3.median(data, (g) => g.global_rooms);
  const my = d3.median(data, (g) => g.pipeline_ratio_pct);

  box.innerHTML = '';
  const svg = d3.select(box).append('svg').attr('class', 'bubble-svg').attr('viewBox', `0 0 ${W} ${H}`).attr('width', '100%')
    .attr('role', 'img').attr('aria-label', '17 家头部酒店集团规模与在建占比四象限气泡图');

  const xt = [1e4, 3e4, 1e5, 3e5, 1e6, 2e6];
  svg.append('g').attr('class', 'ax').selectAll('g').data(xt).join('g').call((g) => {
    g.append('line').attr('x1', (d) => x(d)).attr('x2', (d) => x(d)).attr('y1', m.t).attr('y2', H - m.b);
    g.append('text').attr('x', (d) => x(d)).attr('y', H - m.b + 16).attr('text-anchor', 'middle').text((d) => `${d / 1e4}万`);
  });
  svg.append('g').attr('class', 'ax').selectAll('g').data(d3.range(20, 60, 5)).join('g').call((g) => {
    g.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', (d) => y(d)).attr('y2', (d) => y(d));
    g.append('text').attr('x', m.l - 6).attr('y', (d) => y(d) + 4).attr('text-anchor', 'end').text((d) => `${d}%`);
  });
  svg.append('text').attr('class', 'ax-title').attr('x', W - m.r).attr('y', H - 8).attr('text-anchor', 'end').text('全球在营客房（对数刻度）→');
  svg.append('text').attr('class', 'ax-title').attr('x', m.l).attr('y', H - 8).text('↑ 在建管线占比');

  svg.append('line').attr('class', 'med').attr('x1', x(mx)).attr('x2', x(mx)).attr('y1', m.t).attr('y2', H - m.b);
  svg.append('line').attr('class', 'med').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(my)).attr('y2', y(my));
  const q = [
    [m.l + 8, m.t + 14, 'start', '高增速黑马'], [W - m.r - 8, m.t + 14, 'end', small ? '规模增速双强' : '规模与增速双强'],
    [W - m.r - 8, H - m.b - 10, 'end', small ? '全球巨无霸' : '全球巨无霸 · 存量为王'], [m.l + 8, H - m.b - 10, 'start', small ? '区域精品' : '区域精品 · 稳健经营'],
  ];
  svg.append('g').selectAll('text').data(q).join('text').attr('class', 'quad').attr('x', (d) => d[0]).attr('y', (d) => d[1]).attr('text-anchor', (d) => d[2]).text((d) => d[3]);

  const sorted = [...data].sort((a, b) => b.global_properties - a.global_properties);
  const nodes = svg.append('g').selectAll('g').data(sorted).join('g')
    .attr('class', (g) => `bub camp-${g.camp}${g.id === pk.a ? ' is-a' : ''}${g.id === pk.b ? ' is-b' : ''}`)
    .attr('transform', (g) => `translate(${x(g.global_rooms)},${y(g.pipeline_ratio_pct)})`)
    .attr('tabindex', 0).attr('role', 'button')
    .attr('aria-label', (g) => `${g.name_zh}：全球客房${fmtWan(g.global_rooms)}间，在建占比${g.pipeline_ratio_pct}%，点击载入 PK`);
  nodes.append('circle').attr('r', (g) => r(g.global_properties));

  // 标签避让：气泡与已放置标签都视为障碍，取重叠面积最小的候选位（右 → 左 → 上 → 下 → 斜向）
  const placed = [];
  const circles = sorted.map((g) => ({ id: g.id, x: x(g.global_rooms), y: y(g.pipeline_ratio_pct), r: r(g.global_properties) }));
  const ov = (a, b) => Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0)) * Math.max(0, Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0));
  const cost = (b, selfId) => {
    let c = placed.reduce((s2, p2) => s2 + ov(b, p2) * 3, 0);
    for (const ci of circles) {
      if (ci.id === selfId) continue;
      c += ov(b, { x0: ci.x - ci.r * 0.85, x1: ci.x + ci.r * 0.85, y0: ci.y - ci.r * 0.85, y1: ci.y + ci.r * 0.85 });
    }
    if (b.x0 < m.l || b.x1 > W - m.r + 4 || b.y0 < m.t - 6 || b.y1 > H - m.b) c += 1e6;
    return c;
  };
  const fs = small ? 10.5 : 12;
  const labels = sorted.map((g) => {
    const cx = x(g.global_rooms);
    const cy = y(g.pipeline_ratio_pct);
    const rr = r(g.global_properties);
    const w = short(g).length * fs + 2;
    const h = fs + 2;
    const cands = [[rr + 4, 4, 'start'], [-rr - 4, 4, 'end'], [0, -rr - 5, 'middle'], [0, rr + fs + 2, 'middle'],
      [rr * 0.7 + 3, -rr * 0.7 - 3, 'start'], [rr * 0.7 + 3, rr * 0.7 + fs, 'start'], [-rr * 0.7 - 3, -rr * 0.7 - 3, 'end'], [-rr * 0.7 - 3, rr * 0.7 + fs, 'end']];
    let best = null;
    for (const [dx, dy, anchor] of cands) {
      const x0 = anchor === 'start' ? cx + dx : anchor === 'end' ? cx + dx - w : cx + dx - w / 2;
      const b = { x0, x1: x0 + w, y0: cy + dy - h + 2, y1: cy + dy + 2 };
      const c = cost(b, g.id);
      if (!best || c < best.c) best = { c, b, dx, dy, anchor };
      if (c === 0) break;
    }
    placed.push(best.b);
    return { g, dx: best.dx, dy: best.dy, anchor: best.anchor };
  });
  const lmap = new Map(labels.map((l) => [l.g.id, l]));
  svg.append('g').attr('class', 'bub-labels').selectAll('text').data(sorted).join('text')
    .attr('class', (g) => `bub-l camp-${g.camp}`)
    .attr('x', (g) => x(g.global_rooms) + lmap.get(g.id).dx)
    .attr('y', (g) => y(g.pipeline_ratio_pct) + lmap.get(g.id).dy)
    .attr('text-anchor', (g) => lmap.get(g.id).anchor)
    .style('font-size', `${fs}px`)
    .text(short);

  const tip = root.querySelector('#bubble-tip');
  const showTip = (ev, g) => {
    tip.innerHTML = `<b>${campDot(g.camp)}${esc(g.name_zh)}</b><span>${esc(g.name_en)}</span>
      <dl><div><dt>全球客房</dt><dd class="mono">${fmtNum(g.global_rooms)}</dd></div><div><dt>门店</dt><dd class="mono">${fmtNum(g.global_properties)}</dd></div>
      <div><dt>在建客房</dt><dd class="mono">${fmtNum(g.pipeline_rooms)}</dd></div><div><dt>管线占比</dt><dd class="mono">${g.pipeline_ratio_pct}%</dd></div></dl>
      <em>点击载入 PK 对比器</em>`;
    tip.hidden = false;
    const bx = box.getBoundingClientRect();
    const px = x(g.global_rooms) * (bx.width / W);
    const py = y(g.pipeline_ratio_pct) * (bx.height / H);
    const tw = tip.offsetWidth;
    tip.style.left = `${Math.max(4, Math.min(bx.width - tw - 4, px + 14))}px`;
    tip.style.top = `${Math.max(4, py - tip.offsetHeight - 10)}px`;
  };
  nodes.on('mouseenter focus', showTip).on('mouseleave blur', () => { tip.hidden = true; })
    .on('click', (ev, g) => loadIntoPk(g.id))
    .on('keydown', (ev, g) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); loadIntoPk(g.id); } });
}

function loadIntoPk(id) {
  const slot = pk.next;
  if (pk.a === id || pk.b === id) { toast('该集团已在 PK 对比器中'); return; }
  pk[slot] = id;
  pk.next = slot === 'a' ? 'b' : 'a';
  paintPk();
  drawBubbles();
  toast(`已载入 PK ${slot.toUpperCase()} 位：${groupById(id)?.name_zh || id}`);
}

export function loadPkGroup(id) {
  if (!groupById(id)) return;
  if (pk.b === id) { pk.b = pk.a; }
  pk.a = id;
  if (pk.b === pk.a) pk.b = groups().find((g) => g.id !== id)?.id;
  pk.next = 'b';
  if (root?.isConnected) { paintPk(); drawBubbles(); }
}

// ---------- PK 对比器 ----------
function barRow(label, ga, gb, key, fmt) {
  const va = Number(ga[key]) || 0;
  const vb = Number(gb[key]) || 0;
  const max = Math.max(va, vb, 1);
  return `<div class="pk-row">
    <div class="pk-side a${va > vb ? ' win' : ''}"><span class="mono">${fmt(va)}</span><i style="--w:${(va / max).toFixed(3)}"></i></div>
    <div class="pk-label">${label}</div>
    <div class="pk-side b${vb > va ? ' win' : ''}"><i style="--w:${(vb / max).toFixed(3)}"></i><span class="mono">${fmt(vb)}</span></div>
  </div>`;
}

function countries(list) {
  const set = new Set(list || []);
  return `<div class="pk-dots">${SIX.map((c) => `<span class="${set.has(c) ? 'on' : ''}">${COUNTRY_SHORT[c]}</span>`).join('')}</div>`;
}

function brandChips(g) {
  const bs = brandsOfGroup(g.id);
  return bs.length ? bs.map((b) => `<button type="button" class="chip chip-btn tier-dot tier-${esc(b.tier)}" data-open-brand="${esc(b.id)}">${esc(b.name_zh)}</button>`).join('') : '<span class="muted">品牌矩阵暂未收录</span>';
}

function textRow(label, a, b) {
  return `<div class="pk-row txt"><div class="pk-side a">${a}</div><div class="pk-label">${label}</div><div class="pk-side b">${b}</div></div>`;
}

function paintPk() {
  const ga = groupById(pk.a);
  const gb = groupById(pk.b);
  const out = root.querySelector('#pk-out');
  if (!ga || !gb) { out.innerHTML = ''; return; }
  root.querySelector('#pk-a').value = pk.a;
  root.querySelector('#pk-b').value = pk.b;
  root.querySelectorAll('[data-pk-preset]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.pkPreset === `${pk.a}|${pk.b}`)));
  const head = (g, side) => `<button type="button" class="pk-name ${side} camp-${esc(g.camp)}" data-open-group="${esc(g.id)}"><small>${side.toUpperCase()} · ${esc(CAMP_LABEL[g.camp])}</small><b>${esc(g.name_zh)}</b><span>${esc(g.name_en)}</span></button>`;
  out.innerHTML = `
    <div class="pk-heads">${head(ga, 'a')}<span class="pk-vs mono">VS</span>${head(gb, 'b')}</div>
    ${barRow('全球客房', ga, gb, 'global_rooms', (v) => `${fmtWan(v)}间`)}
    ${barRow('在营门店', ga, gb, 'global_properties', (v) => `${fmtNum(v)}家`)}
    ${barRow('在建客房', ga, gb, 'pipeline_rooms', (v) => `${fmtWan(v)}间`)}
    ${barRow('管线占比', ga, gb, 'pipeline_ratio_pct', (v) => `${v}%`)}
    ${barRow('品牌数', ga, gb, 'brand_count', (v) => `${v}个`)}
    ${textRow('东南亚重点', countries(ga.sea_focus_countries), countries(gb.sea_focus_countries))}
    ${textRow('扩张模式', `<p>${esc(ga.expansion_model)}</p>`, `<p>${esc(gb.expansion_model)}</p>`)}
    ${textRow('主力品牌', `<div class="chip-row">${brandChips(ga)}</div>`, `<div class="chip-row">${brandChips(gb)}</div>`)}
    ${textRow('数据期次', `<small class="muted">${esc(ga.as_of)} · ${esc(ga.source)}</small>`, `<small class="muted">${esc(gb.as_of)} · ${esc(gb.source)}</small>`)}`;
}

// ---------- 排序榜 ----------
function paintRank() {
  const list = groups().filter((g) => rank.camp === 'all' || g.camp === rank.camp)
    .sort((a, b) => (Number(b[rank.sort]) || 0) - (Number(a[rank.sort]) || 0));
  const maxR = Math.max(...groups().map((g) => g.pipeline_ratio_pct));
  root.querySelectorAll('[data-rank-camp]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.rankCamp === rank.camp)));
  root.querySelectorAll('[data-rank-sort]').forEach((b) => b.setAttribute('aria-sort', b.dataset.rankSort === rank.sort ? 'descending' : 'none'));
  root.querySelector('#rank-body').innerHTML = list.map((g, i) => `<tr role="button" tabindex="0" data-open-group="${esc(g.id)}">
    <td class="mono muted">${String(i + 1).padStart(2, '0')}</td>
    <td class="nowrap"><b>${esc(g.name_zh)}</b><small class="muted en">${esc(g.name_en)}</small></td>
    <td class="nowrap">${campDot(g.camp)}${esc(CAMP_LABEL[g.camp])}</td>
    <td class="num mono">${fmtNum(g.global_rooms)}</td>
    <td class="num mono">${fmtNum(g.global_properties)}</td>
    <td class="num mono">${fmtNum(g.pipeline_rooms)}</td>
    <td class="ratio"><span class="ratio-bar"><i style="width:${(g.pipeline_ratio_pct / maxR) * 100}%"></i></span><span class="mono">${g.pipeline_ratio_pct}%</span></td>
    <td class="num mono">${esc(g.brand_count)}</td>
    <td class="muted small">${esc(g.as_of)}<br>${esc(g.source)}</td></tr>`).join('');
}

export function renderScale(el) {
  root = el;
  const gs = groups();
  const opts = (sel) => gs.map((g) => `<option value="${esc(g.id)}"${g.id === sel ? ' selected' : ''}>${esc(g.name_zh)}</option>`).join('');
  el.innerHTML = `
  <div class="wrap">
    <div class="page-head"><div><p class="eyebrow">SCALE OBSERVATORY</p><h1 class="page-h">头部规模观测台</h1>
      <p class="page-sub">${esc(state.catalog?.data_note || '')}</p></div></div>
    <section class="card bubble-card" aria-labelledby="bub-h">
      <div class="card-head"><h2 id="bub-h">四象限规模气泡</h2>
        <p class="legend"><span>${campDot('global')}国际巨头</span><span>${campDot('sea_local')}东南亚主力</span><span>${campDot('china')}中国出海</span><span class="muted">气泡 = 门店数 · 虚线 = 中位数</span></p></div>
      <div class="bubble-wrap"><div id="bubble-box" class="bubble-box"></div><div class="bubble-tip" id="bubble-tip" hidden></div></div>
    </section>
    <section class="card pk" aria-labelledby="pk-h">
      <div class="card-head"><h2 id="pk-h">双集团并排 PK 对比器</h2>
        <div class="pk-presets">${PRESETS.map(([a, b, l]) => `<button type="button" class="seg-btn" data-pk-preset="${a}|${b}">${l}</button>`).join('')}</div></div>
      <div class="pk-selects">
        <label class="sel"><span>A</span><select id="pk-a">${opts(pk.a)}</select></label>
        <button type="button" class="btn btn-ghost btn-sm" id="pk-swap" aria-label="交换 A 与 B">⇄ 交换</button>
        <label class="sel"><span>B</span><select id="pk-b">${opts(pk.b)}</select></label>
      </div>
      <div id="pk-out" class="pk-out"></div>
    </section>
    <section class="card rank" aria-labelledby="rank-h">
      <div class="card-head"><h2 id="rank-h">17 家头部集团对比榜</h2>
        <div class="seg" role="group" aria-label="阵营筛选">${['all', 'global', 'sea_local', 'china'].map((c) => `<button type="button" class="seg-btn" data-rank-camp="${c}">${c === 'all' ? '全部' : CAMP_LABEL[c]}</button>`).join('')}</div></div>
      <div class="table-scroll"><table class="ledger rank-table">
        <thead><tr><th>#</th><th>集团</th><th>阵营</th>
        ${Object.entries(SORTS).slice(0, 2).map(([k, l]) => `<th class="num"><button type="button" class="th-sort" data-rank-sort="${k}">${l} ↓</button></th>`).join('')}
        <th class="num"><button type="button" class="th-sort" data-rank-sort="pipeline_rooms">在建客房 ↓</button></th>
        <th><button type="button" class="th-sort" data-rank-sort="pipeline_ratio_pct">在建占比 ↓</button></th>
        <th class="num">品牌</th><th>财报期次 · 出处</th></tr></thead>
        <tbody id="rank-body"></tbody></table></div>
    </section>
  </div>`;

  el.querySelector('.pk').addEventListener('click', (e) => {
    const p = e.target.closest('[data-pk-preset]');
    if (p) { [pk.a, pk.b] = p.dataset.pkPreset.split('|'); pk.next = 'a'; paintPk(); drawBubbles(); }
    if (e.target.closest('#pk-swap')) { [pk.a, pk.b] = [pk.b, pk.a]; paintPk(); drawBubbles(); }
  });
  const onSel = (side) => (e) => {
    const v = e.target.value;
    const other = side === 'a' ? 'b' : 'a';
    if (v === pk[other]) pk[other] = pk[side];
    pk[side] = v;
    paintPk();
    drawBubbles();
  };
  el.querySelector('#pk-a').addEventListener('change', onSel('a'));
  el.querySelector('#pk-b').addEventListener('change', onSel('b'));
  el.querySelector('.rank').addEventListener('click', (e) => {
    const c = e.target.closest('[data-rank-camp]');
    const s = e.target.closest('[data-rank-sort]');
    if (c) rank.camp = c.dataset.rankCamp;
    if (s) rank.sort = s.dataset.rankSort;
    if (c || s) paintRank();
  });

  drawBubbles();
  paintPk();
  paintRank();
}
