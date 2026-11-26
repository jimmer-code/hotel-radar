// 旅界雷达 · THE CONCIERGE FOLIO 主入口：数据加载、视图路由、版次切换、全局事件委托

import { closeClips, closeCmdk, initCmdk, isClipsOpen, isCmdkOpen, openClips, openCmdk, paintClips } from './cmdk.js';
import { createFolio } from './folio.js';
import {
  clipSnapshot, isClipped, on, setCatalog, setEdition, state, toggleClip,
} from './store.js';
import { initTheme } from './theme.js';
import { copyText, debounce, esc, toast } from './util.js';
import { renderBrands } from './views/brands.js';
import { renderDesk, updateDeskFilter } from './views/desk.js';
import { renderFactors } from './views/factors.js';
import { renderPasses, syncPassesCountry } from './views/passes.js';
import { drawBubbles, loadPkGroup, renderScale } from './views/scale.js';

const VIEWS = ['desk', 'passes', 'factors', 'scale', 'brands'];
const RENDER = { passes: renderPasses, factors: renderFactors, scale: renderScale, brands: renderBrands };
const rendered = new Set();
let folio = null;

async function fetchJson(url) {
  const res = await fetch(url, { cache: 'no-cache' });
  if (!res.ok) throw new Error(`HTTP ${res.status}（${url}）`);
  return res.json();
}

const viewFromHash = () => {
  const h = (window.location.hash || '').replace(/^#/, '');
  return VIEWS.includes(h) ? h : 'desk';
};

function renderView(v) {
  const el = document.getElementById(`view-${v}`);
  if (!el || !state.edition) return;
  if (v === 'desk') renderDesk(el, { onCountry: (iso) => setCountry(iso) });
  else RENDER[v](el);
  rendered.add(v);
}

function showView(v, { scroll = true } = {}) {
  state.view = v;
  for (const name of VIEWS) {
    const el = document.getElementById(`view-${name}`);
    if (el) el.hidden = name !== v;
  }
  document.querySelectorAll('[data-nav]').forEach((b) => {
    const on = b.dataset.nav === v;
    b.classList.toggle('is-active', on);
    if (on) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
  if (!rendered.has(v)) renderView(v);
  else if (v === 'scale') drawBubbles();
  if (scroll) window.scrollTo({ top: 0, behavior: 'auto' });
}

function navigate(v) {
  if (`#${v}` === window.location.hash) showView(v);
  else window.location.hash = v;
}

function setCountry(iso, goDesk = false) {
  state.country = iso && state.country !== iso ? iso : (goDesk && iso ? iso : null);
  if (rendered.has('desk')) updateDeskFilter();
  syncPassesCountry(state.country);
  if (goDesk) {
    navigate('desk');
    requestAnimationFrame(() => document.querySelector('.board-sec')?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
  }
}

function openInsight(id) {
  navigate('desk');
  requestAnimationFrame(() => {
    const el = document.getElementById(`note-${id}`);
    if (!el) { toast('该启示不在当前版次'); return; }
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    el.classList.add('is-flash');
    setTimeout(() => el.classList.remove('is-flash'), 1600);
  });
}

function refreshStars() {
  document.querySelectorAll('[data-clip]').forEach((b) => {
    const on = isClipped(b.dataset.clip);
    b.classList.toggle('is-on', on);
    b.setAttribute('aria-pressed', String(on));
    b.setAttribute('aria-label', on ? '取消收藏' : '收藏到剪报');
    const label = b.querySelector('span');
    if (label) label.textContent = on ? '已收藏' : '收藏到剪报';
  });
}

// ---------- 全局点击委托 ----------
function onClick(e) {
  const t = e.target;
  const clip = t.closest('[data-clip]');
  if (clip) {
    e.preventDefault();
    e.stopPropagation();
    const added = toggleClip(clip.dataset.clip);
    toast(added ? '已收藏到剪报本' : '已从剪报本移除');
    return;
  }
  const copy = t.closest('[data-copy]');
  if (copy) {
    e.stopPropagation();
    const snap = clipSnapshot(copy.dataset.copy);
    if (snap) copyText(snap.text, '简报已复制，可直接粘贴到微信或周报');
    return;
  }
  const nav = t.closest('[data-nav]');
  if (nav) { navigate(nav.dataset.nav); return; }
  if (t.closest('[data-open-cmdk]')) { openCmdk(); return; }
  if (t.closest('[data-open-clips]')) { openClips(); return; }
  const pkl = t.closest('[data-pk-load]');
  if (pkl) {
    loadPkGroup(pkl.dataset.pkLoad);
    folio.close();
    navigate('scale');
    requestAnimationFrame(() => document.querySelector('.pk')?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
    return;
  }
  const open = t.closest('[data-open-story],[data-open-signing],[data-open-brand],[data-open-group],[data-open-insight]');
  if (open) {
    const d = open.dataset;
    let ok = true;
    if (d.openStory) ok = folio.openStory(d.openStory);
    else if (d.openSigning) ok = folio.openSigning(d.openSigning);
    else if (d.openBrand) ok = folio.openBrand(d.openBrand);
    else if (d.openGroup) ok = folio.openGroup(d.openGroup);
    else if (d.openInsight) { folio.close(); openInsight(d.openInsight); }
    if (!ok) toast('该条目不在当前版次中');
    return;
  }
  if (t.closest('[data-country-clear]')) { setCountry(null); return; }
  const c = t.closest('[data-country]');
  if (c) setCountry(c.dataset.country);
}

function onKey(e) {
  if (e.key === 'Escape') {
    if (isCmdkOpen()) { closeCmdk(); return; }
    if (folio.isOpen()) { folio.close(); return; }
    if (isClipsOpen()) { closeClips(); return; }
  }
  if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('[role="button"][tabindex="0"]') && !e.target.matches('button')) {
    if (e.target.closest('svg')) return;
    e.preventDefault();
    e.target.click();
  }
}

// ---------- 版次 ----------
function fillEditions(index, current) {
  const sel = document.getElementById('edition-select');
  const eds = index?.editions?.length ? index.editions : [{ edition: current }];
  sel.innerHTML = eds.map((e) => `<option value="${esc(e.edition)}"${e.edition === current ? ' selected' : ''}>${esc(e.edition)}${e.edition === index?.latest ? ' 最新' : ''}</option>`).join('');
  sel.addEventListener('change', async () => {
    const entry = eds.find((x) => x.edition === sel.value);
    try {
      const data = entry?.edition === index?.latest ? await fetchJson('data/latest.json') : await fetchJson(entry?.path || `data/editions/${sel.value}.json`);
      applyEdition(data);
      toast(`已切换到 ${sel.value} 版次`);
    } catch (err) {
      toast('该版次加载失败');
      sel.value = state.edition?.edition || '';
    }
  });
}

function applyEdition(data) {
  setEdition(data);
  state.country = null;
  rendered.clear();
  folio?.close();
  const h = data.source_health || {};
  document.getElementById('footer-meta').textContent = `${data.edition} 版 · 信源在线 ${h.ok ?? '—'}/${h.total ?? '—'} · 抓取 ${h.items_fetched ?? '—'} 条 · 每日北京时间 07:30 更新`;
  showView(viewFromHash(), { scroll: false });
}

async function init() {
  initTheme();
  folio = createFolio();
  initCmdk({ folio, onCountry: (iso) => setCountry(iso, true), onInsight: openInsight });
  document.addEventListener('click', onClick);
  document.addEventListener('keydown', onKey);
  on('clips', () => { refreshStars(); paintClips(); });
  window.addEventListener('hashchange', () => showView(viewFromHash()));
  window.addEventListener('resize', debounce(() => { if (state.view === 'scale') drawBubbles(); }, 200));

  try {
    const [index, latest, catalog, ledger] = await Promise.all([
      fetchJson('data/index.json').catch(() => null),
      fetchJson('data/latest.json'),
      fetchJson('data/catalog.json'),
      fetchJson('data/signings.json').catch(() => null),
    ]);
    setCatalog(catalog, ledger);
    state.index = index;
    fillEditions(index, latest.edition);
    document.getElementById('boot').remove();
    applyEdition(latest);
  } catch (err) {
    const boot = document.getElementById('boot');
    if (boot) boot.innerHTML = `<span class="boot-err">今日案头加载失败：${esc(err.message)}。请稍后刷新重试。</span>`;
  }
}

init();
