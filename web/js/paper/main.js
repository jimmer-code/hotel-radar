// 旅界雷达报入口：载入数据、排报头、按 #a1/#a2/#a3/#a4/#m 切版，并把点击、输入分派给当前版面。
import { D, loadPaper } from './data.js';
import { $, $$, RM, esc, fmt, cnDate, cnMonth, week, wxIcon, guilloche, WXL } from './util.js';
import * as front from './front.js';
import * as deals from './deals.js';
import * as weather from './weather.js';
import * as groups from './groups.js';
import * as monthly from './monthly.js';
import { openClip, initClip } from './clip.js';

let PAGES = [];
let cur = null;

function renderMast() {
  const codes = { MYS: 'MYR', IDN: 'IDR', VNM: 'VND', THA: 'THB', SGP: 'SGD', PHL: 'PHP' };
  const fx = ['THA', 'MYS', 'SGP', 'IDN', 'VNM', 'PHL'].map((iso) => D.fx[codes[iso]]).filter(Boolean);
  $('#earL').innerHTML = fx.length
    ? `<h4>今日汇价</h4><table><tbody>${fx.map((f) => `<tr><td>${esc(f.name)}</td><td class="num">${fmt(f.cny_to_local, f.cny_to_local > 100 ? 0 : 3)}</td><td class="num">${f.change_7d_pct > 0.05 ? '▲' : f.change_7d_pct < -0.05 ? '▼' : '—'}${fmt(Math.abs(f.change_7d_pct ?? 0), 2)}</td></tr>`).join('')}</tbody></table><small>一元人民币兑本币 · 本币对美元七日涨跌（%）</small>`
    : `<h4>本期版面</h4><small>${PAGES.map((p) => `${p.no} ${p.name}`).join('<br>')}</small>`;
  $('#earR').innerHTML = `<h4>经营天气</h4>${D.factors.map((f) => `<div class="wxrow">${wxIcon(f.signal)}<span>${esc(f.label)}</span><span>${WXL[f.signal] || '—'}</span></div>`).join('')}<small>据今日新闻归纳的六项经营要素</small>`;
  const m = D.metrics, sh = D.source_health;
  $('#dateline').innerHTML = [
    `公历${cnDate(D.edition)}　${week(D.edition)}`,
    D.generated_bj ? `北京时间 <span class="num">${D.generated_bj}</span> 截稿` : '',
    `今日四版${D.M ? ' · 附月刊增刊' : ''}`,
    `精选 <span class="num">${fmt(m.stories_count)}</span> 篇 · 东南亚 <span class="num">${fmt(m.sea_stories_count)}</span> 篇`,
    `信源 <span class="num">${fmt(sh.ok)}/${fmt(sh.total)}</span> · 抓取 <span class="num">${fmt(sh.items_fetched)}</span> 条`,
  ].filter(Boolean).map((s) => `<span>${s}</span>`).join('');
}

function go(id, scroll) {
  const i = Math.max(0, PAGES.findIndex((p) => p.id === id)), p = PAGES[i];
  cur = p;
  $('#tabs').innerHTML = PAGES.map((q) => `<button class="tab" type="button" data-go="${q.id}"${q.id === p.id ? ' aria-current="page"' : ''}>${q.no}<small>${q.name}</small></button>`).join('');
  const main = $('#page');
  main.innerHTML = p.mod.render();
  main.classList.remove('page-in'); void main.offsetWidth; main.classList.add('page-in');
  const prev = PAGES[i - 1], next = PAGES[i + 1];
  $('#folio').innerHTML = `<span>旅界雷达 · ${p.no} · ${p.name}</span><span>${cnDate(D.edition)}　${week(D.edition)}　本版数据：${esc(p.src)}</span>
    <span class="turn">${prev ? `<button type="button" data-go="${prev.id}">← ${prev.no}</button>` : ''}${next ? `<button type="button" data-go="${next.id}">${next.no} →</button>` : ''}</span>`;
  if (location.hash.slice(1) !== p.id) history.replaceState(null, '', '#' + p.id);
  if (scroll) $('#sheet').scrollIntoView({ behavior: RM() ? 'auto' : 'smooth', block: 'start' });
  document.title = `${p.id === 'a1' ? '' : p.name.replace(/ · /g, '') + ' · '}旅界雷达 · ${cnDate(D.edition)}`;
  if (p.mod.mounted) requestAnimationFrame(() => requestAnimationFrame(() => p.mod.mounted()));
}

function setFs(v) {
  $('#sheet').style.setProperty('--fs', v);
  $$('[data-fs]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.fs === String(v))));
  try { localStorage.setItem('hr-fs', v); } catch (e) { /* 隐私模式下不记字号 */ }
}

function bind() {
  document.addEventListener('click', (e) => {
    const t = e.target;
    const g = t.closest('[data-go]');
    if (g) return go(g.dataset.go, true);
    const tear = t.closest('[data-tear]');
    if (tear) { tear.closest('.tk').classList.add('torn'); setTimeout(() => openClip(tear.dataset.tear), RM() ? 0 : 420); return; }
    const s = t.closest('[data-story]');
    if (s) return openClip(s.dataset.story);
    const f = t.closest('[data-fs]');
    if (f) return setFs(f.dataset.fs);
    cur?.mod.onClick?.(t);
  });
  document.addEventListener('input', (e) => cur?.mod.onInput?.(e.target));
  document.addEventListener('change', (e) => cur?.mod.onChange?.(e.target));
  document.addEventListener('keydown', (e) => {
    if ($('#clip').open || e.target.closest?.('input,textarea,select') || e.metaKey || e.ctrlKey || e.altKey) return;
    const i = PAGES.indexOf(cur);
    if (e.key === 'ArrowRight' && PAGES[i + 1]) go(PAGES[i + 1].id, true);
    if (e.key === 'ArrowLeft' && PAGES[i - 1]) go(PAGES[i - 1].id, true);
  });
  window.addEventListener('hashchange', () => { if (location.hash.slice(1) !== cur?.id) go(location.hash.slice(1)); });
}

async function start() {
  document.documentElement.style.setProperty('--guil', guilloche('#C98A7C'));
  try { const v = localStorage.getItem('hr-fs'); if (v) setFs(v); } catch (e) { /* 同上 */ }
  try {
    await loadPaper();
  } catch (err) {
    $('#page').innerHTML = `<div class="fail"><h2 class="h2">今日报纸未能送达</h2><p>${esc(err.message)}。请稍后刷新重试。</p></div>`;
    return;
  }
  PAGES = [
    { id: 'a1', no: '第一版', name: '要闻', mod: front, src: `每日情报 ${D.edition}` },
    { id: 'a2', no: '第二版', name: '签约 · 交易', mod: deals, src: `签约台账 ${D.edition}${D.M ? ` · 月报观察名单与交易（截至 ${D.M.cutoff}）` : ''}` },
    { id: 'a3', no: '第三版', name: '气象 · 汇市', mod: weather, src: `今日经营要素、市场热度与汇率${D.M ? ` · 月报宏观（截至 ${D.M.cutoff}）` : ''}` },
    { id: 'a4', no: '第四版', name: '集团 · 品牌', mod: groups, src: `品牌底库 ${D.groups.length} 集团 ${D.brands.length} 品牌` },
  ];
  if (D.M) PAGES.push({ id: 'm', no: '增刊', name: `月刊${cnMonth(D.M.month)}号`, mod: monthly, src: `月刊 ${D.M.month} · 数据截至 ${D.M.cutoff}` });
  renderMast();
  initClip();
  bind();
  go(location.hash.slice(1) || 'a1');
}

// 旧版前端的 #/report、#/daily 链接一律落到第一版
if (/^#\//.test(location.hash)) history.replaceState(null, '', location.pathname + location.search);
start();
