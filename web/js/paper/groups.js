// 第四版 集团·品牌：三大阵营、全球客房榜（小楼图示 + 排序重排动画）、集团档案卡、双雄擂台、阵营份额与品牌分布表。
import { D, UI } from './data.js';
import { $, $$, esc, fmt, wan, sec, setPressed, RM, ICON, ORD, SHORT, CAMP, CAMPS } from './util.js';

const avgRooms = (g) => (g.global_properties ? g.global_rooms / g.global_properties : null);
const seaN = (g) => (g.sea_focus_countries || []).filter((c) => ORD.includes(c)).length;
const GM = {
  rooms: ['全球客房', (g) => g.global_rooms], pipe: ['在建储备', (g) => g.pipeline_rooms], ratio: ['储备率', (g) => g.pipeline_ratio_pct],
  props: ['全球门店', (g) => g.global_properties], avg: ['均店房量', avgRooms], brands: ['品牌数', (g) => g.brand_count],
};
const CAMPKEYS = ['global', 'china', 'sea_local'];
const FILTERS = [['all', '全部'], ['global', '国际'], ['china', '中资'], ['sea_local', '本土']];
const OTHER = { LAO: '老挝', KHM: '柬埔寨', MMR: '缅甸', BRN: '文莱' };
const zhOf = (iso) => ({ MYS: '马来西亚', IDN: '印度尼西亚', VNM: '越南', THA: '泰国', SGP: '新加坡', PHL: '菲律宾' }[iso] || OTHER[iso] || iso);

function campStats(c) {
  const gs = D.groups.filter((g) => g.camp === c), sum = (f) => gs.reduce((a, g) => a + (f(g) || 0), 0), r = gs.filter((g) => g.pipeline_ratio_pct != null);
  return { n: gs.length, rooms: sum((g) => g.global_rooms), pipe: sum((g) => g.pipeline_rooms), avg: sum((g) => g.global_rooms) / (sum((g) => g.global_properties) || 1), ratio: r.length ? r.reduce((a, g) => a + g.pipeline_ratio_pct, 0) / r.length : null };
}

function isoRows() {
  const f = GM[UI.gsort][1];
  const gs = D.groups.filter((g) => UI.gcamp === 'all' || g.camp === UI.gcamp).sort((a, b) => (f(b) ?? -1) - (f(a) ?? -1));
  const maxP = Math.max(1, ...D.groups.map((g) => g.pipeline_rooms || 0));
  return gs.map((g, i) => `<button class="iso-row${g.id === 'jinjiang' ? ' jj' : ''}" data-g="${g.id}" aria-pressed="${UI.gpick === g.id}">
    <span class="n">${i + 1}</span><span class="nm"><span class="cm ${g.camp}"></span>${esc(g.name_zh)}<small>${CAMPS[g.camp] || ''} · 东南亚 ${seaN(g)} 国</small></span>
    <span class="icons" style="--n:${((g.global_rooms || 0) / 1e5).toFixed(2)};background-image:${ICON(g.id === 'jinjiang' ? '#9A2818' : '#261C13')}" title="${fmt(g.global_rooms)} 间"></span>
    <span class="n r">${wan(g.global_rooms || 0)}万</span>
    <span class="pbw">${g.pipeline_rooms ? `<span class="pb" style="width:${((g.pipeline_rooms / maxP) * 100).toFixed(0)}%"></span><span class="n">${wan(g.pipeline_rooms)}万</span>` : '<span class="tag">未披露</span>'}</span>
    <span class="n r">${g.pipeline_ratio_pct == null ? '—' : fmt(g.pipeline_ratio_pct, 1) + '%'}</span>
    <span class="n r">${fmt(avgRooms(g), 0)}</span></button>`).join('');
}

function gCard() {
  const g = D.G[UI.gpick];
  if (!g) return '';
  const bs = D.brands.filter((b) => b.group_id === g.id), idx = [...D.groups].sort((a, b) => b.global_rooms - a.global_rooms).findIndex((x) => x.id === g.id) + 1;
  return `<div class="card"><div class="row1"><span>集团档案 · 客房榜第 ${idx} 位</span><span>${esc(g.as_of || '')}</span></div>
    <h4 class="ink-h">${esc(g.name_zh)}</h4><div class="ty en-name">${esc(g.name_en || '')}</div>
    <div><span class="k">阵营</span>${esc(CAMP[g.camp] || g.camp_label || '')}${g.hq_country ? `　<span class="k">总部</span>${esc(g.hq_country)}` : ''}</div>
    <div><span class="k">代码</span><span class="ty">${esc(g.ticker || '—')}</span></div>
    <div><span class="k">全球</span><span class="ty">${fmt(g.global_properties)}</span> 家 · <span class="ty">${fmt(g.global_rooms)}</span> 间 · 均店 <span class="ty">${fmt(avgRooms(g), 0)}</span> 间</div>
    <div><span class="k">储备</span>${g.pipeline_rooms ? `<span class="ty">${fmt(g.pipeline_rooms)}</span> 间 · 储备率 <span class="ty">${fmt(g.pipeline_ratio_pct, 1)}%</span>` : '未披露'}</div>
    <div><span class="k">东南亚</span>${(g.sea_focus_countries || []).map(zhOf).join('、') || '—'}</div>
    ${g.sea_presence ? `<p><span class="k">布局</span>${esc(g.sea_presence)}</p>` : ''}
    ${g.expansion_model ? `<p><span class="k">扩张</span>${esc(g.expansion_model)}</p>` : ''}
    <p><span class="k">底库品牌</span>${bs.length ? bs.map((b) => `${esc(b.name_zh)}<span class="tier">（${esc(D.TZ[b.tier] || '')}）</span>`).join('、') : '—'}</p>
    ${g.source ? `<div class="card-src">口径：${esc(g.source)}</div>` : ''}</div>`;
}

function pkBlock() {
  const a = D.G[UI.pkA], b = D.G[UI.pkB];
  if (!a || !b) return '';
  const ms = [['全球客房', (g) => g.global_rooms, (v) => wan(v || 0) + '万'], ['全球门店', (g) => g.global_properties, (v) => fmt(v)], ['在建储备', (g) => g.pipeline_rooms, (v) => (v ? wan(v) + '万' : '未披露')],
    ['储备率', (g) => g.pipeline_ratio_pct, (v) => (v == null ? '—' : fmt(v, 1) + '%')], ['均店房量', avgRooms, (v) => fmt(v, 0) + ' 间'], ['品牌数', (g) => g.brand_count, (v) => fmt(v)], ['东南亚覆盖', seaN, (v) => v + ' 国']];
  let wa = 0, wb = 0;
  const rows = ms.map(([n, f, fm]) => {
    const ra = f(a), rb = f(b), both = ra != null && rb != null;
    const va = ra || 0, vb = rb || 0, mx = Math.max(va, vb) || 1;
    if (both && va > vb) wa++; if (both && vb > va) wb++;
    return `<div class="pk-r"><span class="s l${both && va > vb ? ' win' : ''}"><i style="width:${ra == null ? 0 : ((va / mx) * 70).toFixed(0)}%"></i><span>${fm(ra)}</span></span><span class="m">${n}</span><span class="s${both && vb > va ? ' win' : ''}"><i style="width:${rb == null ? 0 : ((vb / mx) * 70).toFixed(0)}%"></i><span>${fm(rb)}</span></span></div>`;
  }).join('');
  const opts = (sel) => D.groups.map((g) => `<option value="${g.id}"${g.id === sel ? ' selected' : ''}>${esc(g.name_zh)}</option>`).join('');
  return `<div class="pk-sel"><select id="pkA" aria-label="左方集团">${opts(UI.pkA)}</select><b>VS</b><select id="pkB" aria-label="右方集团">${opts(UI.pkB)}</select></div>
    ${rows}<p class="src c">七项里 ${esc(a.name_zh)} 占优 ${wa} 项，${esc(b.name_zh)} 占优 ${wb} 项。实心条是较大的一方；储备率和均店房量大不等于好。</p>`;
}

function shareBars() {
  const sum = (c, k) => D.groups.filter((g) => !c || g.camp === c).reduce((a, g) => a + (g[k] || 0), 0);
  const pct = (c, k) => (sum(c, k) / (sum(null, k) || 1)) * 100, nChina = D.groups.filter((g) => g.camp === 'china').length;
  const nPipe = D.groups.filter((g) => g.pipeline_rooms).length;
  const bars = [['全球客房', 'global_rooms'], ['在建储备', 'pipeline_rooms']].map(([n, k]) => `<div class="share"><span>${n}</span><span class="sb">${CAMPKEYS.map((c) => `<i class="${c}" style="width:${pct(c, k).toFixed(1)}%" title="${CAMP[c]} ${wan(sum(c, k))}万间">${pct(c, k) > 8 ? fmt(pct(c, k), 0) + '%' : ''}</i>`).join('')}</span></div>`).join('');
  return `${bars}<div class="legend">${CAMPKEYS.map((c) => `<span><span class="cm ${c}"></span>${CAMP[c]}</span>`).join('')}</div>
    <p class="src">${D.groups.length} 家集团合计 ${wan(sum(null, 'global_rooms'))} 万间客房；在建储备仅统计已披露客房数的 ${nPipe} 家（合计 ${wan(sum(null, 'pipeline_rooms'))} 万间）。中资 ${nChina} 家占客房 ${fmt(pct('china', 'global_rooms'), 1)}%；本土集团客房占 ${fmt(pct('sea_local', 'global_rooms'), 1)}%。</p>`;
}

function matrix() {
  return D.tiers.map((t) => {
    const bs = D.brands.filter((b) => b.tier === t.key), jj = bs.filter((b) => b.group_id === 'jinjiang');
    if (!bs.length) return '';
    return `<table><caption>${esc(t.label)}<span>${esc(t.adr_band_usd || '')}</span></caption>
      <thead><tr><th>品牌</th>${ORD.map((c) => `<th>${SHORT[c]}</th>`).join('')}</tr></thead>
      <tbody>${bs.map((b) => `<tr class="${b.group_id === 'jinjiang' ? 'jj' : ''}${UI.mcamp !== 'all' && b.camp !== UI.mcamp ? ' dim' : ''}"><td title="${esc(b.group_name)} · ${esc(b.positioning || '')}">${esc(b.name_zh)}</td>${ORD.map((c) => `<td>${(b.sea_countries || []).includes(c) ? `<i class="dot${b.group_id === 'jinjiang' ? ' jj' : ''}"></i>` : ''}</td>`).join('')}</tr>`).join('')}</tbody>
      ${jj.length ? `<tfoot><tr><td>锦江空白</td>${ORD.map((c) => `<td>${jj.some((b) => (b.sea_countries || []).includes(c)) ? '' : '空'}</td>`).join('')}</tr></tfoot>` : ''}</table>`;
  }).join('');
}

export function render() {
  const noPipe = D.groups.filter((g) => !g.pipeline_rooms).map((g) => g.name_zh);
  const chips = (attr, cur) => FILTERS.map(([k, n]) => `<button class="chip" data-${attr}="${k}" aria-pressed="${cur === k}">${n}</button>`).join('');
  return `
  <div class="row"><section class="c12">
    ${sec('三大阵营', `${D.groups.length} 个集团 · 上市年报与公开榜单口径`)}
    <div class="camps">${CAMPKEYS.map((c) => { const s = campStats(c); return s.n ? `<div class="camp" data-c="${c}"><h4>${CAMP[c]}<span>${s.n} 家集团</span></h4>
      <dl><div><dt>总客房</dt><dd>${wan(s.rooms)}<small>万</small></dd></div><div><dt>在建储备</dt><dd>${wan(s.pipe)}<small>万</small></dd></div><div><dt>均店房量</dt><dd>${fmt(s.avg, 0)}<small>间</small></dd></div><div><dt>平均储备率</dt><dd>${s.ratio == null ? '—' : fmt(s.ratio, 1)}<small>%</small></dd></div></dl></div>` : ''; }).join('')}</div>
  </section></div>
  <div class="row">
    <section class="c8">
      ${sec('全球客房榜', '一座小楼 = 10 万间客房 · 点集团看档案')}
      <div class="sortbar">排序${Object.entries(GM).map(([k, [n]]) => `<button class="chip" data-gsort="${k}" aria-pressed="${UI.gsort === k}">${n}</button>`).join('')}
        <span class="gap">阵营</span>${chips('gcamp', UI.gcamp)}</div>
      <div class="iso-head"><span>#</span><span>集团</span><span>全球客房（图示）</span><span class="r">客房</span><span>在建储备</span><span class="r">储备率</span><span class="r">均店</span></div>
      <div id="isoBody">${isoRows()}</div>
      <p class="src">储备率 = 在建储备 ÷ 全球客房；均店 = 全球客房 ÷ 全球门店。${noPipe.length ? `${noPipe.map(esc).join('、')}未披露储备。` : ''}</p>
    </section>
    <aside class="c4 vr">${sec('集团档案')}<div id="gCard">${gCard()}</div></aside>
  </div>
  <div class="row">
    <section class="c4 stack"><div>${sec('双雄擂台', '任选两家对比')}<div id="pk">${pkBlock()}</div></div>
      <div>${sec('阵营份额', `${D.groups.length} 家集团合计`)}${shareBars()}</div></section>
    <section class="c8 vr">${sec('品牌分布表', `底库 ${D.brands.length} 个品牌 × 东南亚 6 国 · 红点为锦江`)}
      <div class="chips">${chips('mcamp', UI.mcamp)}</div>
      <div class="mtx" id="mtx">${matrix()}</div>
      <p class="src">「锦江空白」只列在锦江有品牌的档次下面，标「空」的国家是锦江该档次还没有进入的市场。</p></section>
  </div>`;
}

// 排序或筛选后，各行从旧位置滑到新位置
function flipSort() {
  const before = new Map($$('.iso-row').map((r) => [r.dataset.g, r.getBoundingClientRect().top]));
  $('#isoBody').innerHTML = isoRows();
  if (RM()) return;
  $$('.iso-row').forEach((r) => {
    const b = before.get(r.dataset.g);
    if (b == null) return;
    const dy = b - r.getBoundingClientRect().top;
    if (!dy) return;
    r.style.transition = 'none'; r.style.transform = `translateY(${dy}px)`; void r.offsetWidth;
    r.style.transition = 'transform .55s cubic-bezier(.2,.8,.2,1)'; r.style.transform = '';
  });
}

export function onClick(t) {
  const gs = t.closest('[data-gsort]');
  if (gs) { UI.gsort = gs.dataset.gsort; setPressed('data-gsort', UI.gsort); flipSort(); return true; }
  const gc = t.closest('[data-gcamp]');
  if (gc) { UI.gcamp = gc.dataset.gcamp; setPressed('data-gcamp', UI.gcamp); flipSort(); return true; }
  const gr = t.closest('.iso-row');
  if (gr) { UI.gpick = gr.dataset.g; setPressed('data-g', UI.gpick); $('#gCard').innerHTML = gCard(); return true; }
  const mc = t.closest('[data-mcamp]');
  if (mc) { UI.mcamp = mc.dataset.mcamp; setPressed('data-mcamp', UI.mcamp); $('#mtx').innerHTML = matrix(); return true; }
  return false;
}

export function onChange(t) {
  if (t.id !== 'pkA' && t.id !== 'pkB') return;
  UI[t.id] = t.value;
  $('#pk').innerHTML = pkBlock();
}
