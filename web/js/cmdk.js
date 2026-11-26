// 两大生产力神器：⌘K / Ctrl+K 全局速搜面板 + 剪报收藏本侧边抽屉（localStorage）

import {
  allClipsBrief, clearClips, clipList, removeClip, signingsToday, state, stories,
} from './store.js';
import { CAMP_LABEL, copyText, emptyState, esc, fmtWan, icon, toast } from './util.js';

const TYPE_LABEL = { story: '报道', signing: '签约', country: '国家', group: '集团', brand: '品牌', insight: '启示' };
const TYPE_ORDER = ['country', 'story', 'signing', 'insight', 'group', 'brand'];

let ctx = null;
let els = {};
let results = [];
let active = 0;
let lastFocus = null;

function buildIndex() {
  const ed = state.edition || {};
  const items = [];
  const sgByStory = new Map(signingsToday().map((s) => [s.story_id, s]));
  for (const d of ed.destinations || []) {
    items.push({ type: 'country', id: d.iso, title: `${d.zh}`, sub: `${d.iso} · ${d.hub_code} · ${d.pulse_label || ''}`, code: d.iso,
      hay: `${d.zh} ${d.iso} ${d.hub_code} ${d.hub_city} ${d.fx_code} ${(d.top_groups || []).join(' ')}` });
  }
  for (const s of stories()) {
    const sg = sgByStory.get(s.id);
    items.push({ type: 'story', id: s.id, title: s.title, code: s.iata_code || s.country_iso,
      sub: `${s.category_label} · ${s.country_zh}${s.city ? ' · ' + s.city : ''}${s.deep_analysis ? ' · 深读' : ''}`,
      hay: `${s.title} ${s.summary} ${s.city} ${s.country_zh} ${s.iata_code || ''} ${(s.group_names || []).join(' ')} ${(s.brands || []).join(' ')} ${(s.sources || []).map((x) => x.name).join(' ')} ${sg ? sg.partner : ''}` });
  }
  for (const s of signingsToday()) {
    items.push({ type: 'signing', id: s.id, title: `${s.group_name} · ${s.brand}`, code: s.iata_code,
      sub: `${s.origin_code || ''} → ${s.iata_code || ''} · 合作方 ${s.partner || '未披露'} · ${s.rooms_text || ''}`,
      hay: `${s.group_name} ${s.brand} ${s.partner} ${s.city} ${s.country_zh} ${s.iata_code} ${s.origin_code} ${s.deal_model_label} ${s.summary}` });
  }
  for (const i of ed.outbound_insights || []) {
    items.push({ type: 'insight', id: i.id, title: i.title, sub: '今日出海启示', code: '启示', hay: `${i.title} ${i.thesis} ${i.action_for_china} ${i.risk_watch}` });
  }
  for (const g of state.catalog?.groups || []) {
    items.push({ type: 'group', id: g.id, title: g.name_zh, code: g.camp === 'china' ? 'CN' : g.camp === 'sea_local' ? 'SEA' : 'GL',
      sub: `${g.name_en} · ${CAMP_LABEL[g.camp]} · ${fmtWan(g.global_rooms)}间`, hay: `${g.name_zh} ${g.name_en} ${g.ticker} ${g.hq_country}` });
  }
  for (const b of state.catalog?.brands || []) {
    items.push({ type: 'brand', id: b.id, title: b.name_zh, code: b.tier_label,
      sub: `${b.name_en} · ${b.group_name} · ${b.tier_label}`, hay: `${b.name_zh} ${b.name_en} ${b.group_name} ${b.positioning || ''}` });
  }
  return items.map((it) => ({ ...it, hay: `${it.hay} ${it.title}`.toLowerCase() }));
}

function search(q) {
  const index = buildIndex();
  const query = q.trim().toLowerCase();
  if (!query) {
    const deep = index.filter((i) => i.type === 'story' && /深读/.test(i.sub)).slice(0, 4);
    return [...index.filter((i) => i.type === 'country'), ...deep, ...index.filter((i) => i.type === 'signing').slice(0, 3)];
  }
  const tokens = query.split(/\s+/).filter(Boolean);
  return index
    .filter((i) => tokens.every((t) => i.hay.includes(t)))
    .map((i) => ({ ...i, score: (i.title.toLowerCase().includes(query) ? 10 : 0) + (i.title.toLowerCase().startsWith(query) ? 5 : 0) - TYPE_ORDER.indexOf(i.type) * 0.1 }))
    .sort((a, b) => TYPE_ORDER.indexOf(a.type) - TYPE_ORDER.indexOf(b.type) || b.score - a.score)
    .slice(0, 40);
}

function paintResults() {
  const q = els.input.value;
  results = search(q);
  active = Math.min(active, Math.max(0, results.length - 1));
  if (!results.length) {
    els.list.innerHTML = emptyState(`没有找到「${q}」`, '可试试集团中文名、品牌英文名、业主名或 IATA 三字码');
    els.input.removeAttribute('aria-activedescendant');
    return;
  }
  let lastType = '';
  els.list.innerHTML = results.map((r, i) => {
    const head = r.type !== lastType ? `<p class="cmdk-group">${q.trim() ? TYPE_LABEL[r.type] : i === 0 ? '中国母港与六国速达' : TYPE_LABEL[r.type]}</p>` : '';
    lastType = r.type;
    return `${head}<div class="cmdk-item${i === active ? ' is-active' : ''}" role="option" id="cmdk-opt-${i}" aria-selected="${i === active}" data-idx="${i}">
      <span class="cmdk-code mono t-${r.type}">${esc(r.code || TYPE_LABEL[r.type])}</span>
      <span class="cmdk-main"><b>${esc(r.title)}</b><small>${esc(r.sub)}</small></span>
      <span class="cmdk-type">${TYPE_LABEL[r.type]}</span></div>`;
  }).join('');
  els.input.setAttribute('aria-activedescendant', `cmdk-opt-${active}`);
}

function setActive(i) {
  if (!results.length) return;
  active = (i + results.length) % results.length;
  els.list.querySelectorAll('.cmdk-item').forEach((el) => {
    const on = Number(el.dataset.idx) === active;
    el.classList.toggle('is-active', on);
    el.setAttribute('aria-selected', String(on));
    if (on) el.scrollIntoView({ block: 'nearest' });
  });
  els.input.setAttribute('aria-activedescendant', `cmdk-opt-${active}`);
}

function choose(r) {
  if (!r) return;
  closeCmdk(false);
  if (r.type === 'story') ctx.folio.openStory(r.id);
  else if (r.type === 'signing') ctx.folio.openSigning(r.id);
  else if (r.type === 'group') ctx.folio.openGroup(r.id);
  else if (r.type === 'brand') ctx.folio.openBrand(r.id);
  else if (r.type === 'country') ctx.onCountry(r.id, true);
  else if (r.type === 'insight') ctx.onInsight(r.id);
}

export function openCmdk() {
  lastFocus = document.activeElement;
  els.root.hidden = false;
  document.body.classList.add('no-scroll');
  requestAnimationFrame(() => els.root.classList.add('is-open'));
  els.input.value = '';
  active = 0;
  paintResults();
  els.input.focus();
}

export function closeCmdk(restore = true) {
  if (els.root.hidden) return;
  els.root.classList.remove('is-open');
  els.root.hidden = true;
  if (!document.querySelector('.folio.is-open, .clips.is-open')) document.body.classList.remove('no-scroll');
  if (restore && lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
}

// ---------- 剪报收藏本 ----------
const CLIP_TYPE = { story: '报道', signing: '登机牌', insight: '出海启示' };

function paintClips() {
  const list = clipList();
  const badge = document.getElementById('clip-badge');
  if (badge) { badge.textContent = String(list.length); badge.hidden = !list.length; }
  if (!els.clipsBody) return;
  els.clipsBody.innerHTML = list.length ? `<ul class="clip-list">${list.map((c) => {
    const openAttr = c.type === 'story' ? `data-open-story="${esc(c.id)}"` : c.type === 'signing' ? `data-open-signing="${esc(c.id)}"` : `data-open-insight="${esc(c.id)}"`;
    return `<li class="clip-item">
      <div class="clip-meta"><span class="chip chip-cat">${CLIP_TYPE[c.type] || ''}</span><span class="mono muted">${esc(c.edition || '')}</span></div>
      <button type="button" class="clip-title" ${openAttr}>${esc(c.title)}</button>
      <p class="clip-sub">${esc(c.sub || '')}</p>
      <div class="clip-actions">
        <button type="button" class="btn btn-ghost btn-sm" data-copy-clip="${esc(c.key)}">${icon('copy', 13)}复制</button>
        <button type="button" class="btn btn-ghost btn-sm" data-remove-clip="${esc(c.key)}">移除</button>
      </div></li>`;
  }).join('')}</ul>` : `<div class="empty"><p class="empty-t">剪报本还是空的</p><p class="empty-h">在登机牌、深度报道或出海启示上点 ${icon('star', 13)} 即可收藏，整理周报时一键复制。</p></div>`;
  els.clipsFoot.innerHTML = list.length ? `<button type="button" class="btn btn-primary" data-copy-all-clips>${icon('copy', 15)}复制全部剪报为微信/周报简报</button>
    <button type="button" class="btn btn-ghost btn-sm" data-clear-clips>清空</button>` : '';
}

export function openClips() {
  lastFocus = document.activeElement;
  paintClips();
  els.clips.hidden = false;
  els.clipsScrim.hidden = false;
  document.body.classList.add('no-scroll');
  requestAnimationFrame(() => {
    els.clips.classList.add('is-open');
    els.clipsScrim.classList.add('is-on');
    els.clips.querySelector('[data-close-clips]').focus({ preventScroll: true });
  });
}

export function closeClips() {
  if (els.clips.hidden) return;
  els.clips.classList.remove('is-open');
  els.clipsScrim.classList.remove('is-on');
  setTimeout(() => {
    els.clips.hidden = true;
    els.clipsScrim.hidden = true;
    if (!document.querySelector('.folio.is-open')) document.body.classList.remove('no-scroll');
  }, 260);
  if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
}

export const isCmdkOpen = () => els.root && !els.root.hidden;
export const isClipsOpen = () => els.clips && !els.clips.hidden;
export { paintClips };

export function initCmdk(context) {
  ctx = context;
  els = {
    root: document.getElementById('cmdk'),
    input: document.getElementById('cmdk-input'),
    list: document.getElementById('cmdk-list'),
    clips: document.getElementById('clips'),
    clipsScrim: document.getElementById('clips-scrim'),
    clipsBody: document.getElementById('clips-body'),
    clipsFoot: document.getElementById('clips-foot'),
  };
  const mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
  const kbd = document.getElementById('cmdk-kbd');
  if (kbd) kbd.textContent = mac ? '⌘K' : 'Ctrl K';

  els.input.addEventListener('input', () => { active = 0; paintResults(); });
  els.input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive(active + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
    else if (e.key === 'Enter') { e.preventDefault(); choose(results[active]); }
    else if (e.key === 'Escape') { e.preventDefault(); closeCmdk(); }
  });
  els.list.addEventListener('click', (e) => {
    const it = e.target.closest('.cmdk-item');
    if (it) choose(results[Number(it.dataset.idx)]);
  });
  els.list.addEventListener('mousemove', (e) => {
    const it = e.target.closest('.cmdk-item');
    if (it && Number(it.dataset.idx) !== active) setActive(Number(it.dataset.idx));
  });
  els.root.addEventListener('click', (e) => { if (e.target === els.root) closeCmdk(); });

  els.clipsScrim.addEventListener('click', closeClips);
  els.clips.addEventListener('click', (e) => {
    if (e.target.closest('[data-close-clips]')) { closeClips(); return; }
    const cp = e.target.closest('[data-copy-clip]');
    if (cp) {
      const c = clipList().find((x) => x.key === cp.dataset.copyClip);
      if (c) copyText(c.text, '已复制该条剪报');
      return;
    }
    const rm = e.target.closest('[data-remove-clip]');
    if (rm) { removeClip(rm.dataset.removeClip); toast('已从剪报本移除'); return; }
    if (e.target.closest('[data-copy-all-clips]')) { copyText(allClipsBrief(), `已复制 ${clipList().length} 条剪报，可直接粘贴到微信或周报`); return; }
    const clr = e.target.closest('[data-clear-clips]');
    if (clr) {
      if (clr.dataset.armed) { clearClips(); toast('剪报本已清空'); }
      else { clr.dataset.armed = '1'; clr.textContent = '再点一次确认清空'; }
      return;
    }
    if (e.target.closest('[data-open-story],[data-open-signing],[data-open-insight]')) closeClips();
  });

  document.addEventListener('keydown', (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if (isCmdkOpen()) closeCmdk(); else openCmdk();
    }
  });
  paintClips();
}
