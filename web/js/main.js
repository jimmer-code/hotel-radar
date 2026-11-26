// 旅界雷达 · 页面主控（P2 顶部点阵战略版图 + P1 登机牌与深度板块 + 四套浅色预设主题）
import {
  loadCore, loadGeo, COUNTRY_ZH, COUNTRY_LABEL, COUNTRY_ANCHOR, HUBS, GROUP_ORIGIN, CAMP,
  shortName, esc, fmtNum,
} from './data.js';
import { THEMES, THEME_KEY, getTheme, currentThemeId } from './themes.js';
import { Atlas, PAL, setPalette } from './atlas.js';
import { renderPasses, renderDeep, renderWeather, renderSkyline, renderMatrix, renderFooter } from './sections.js';
import { Reader } from './reader.js';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

const geoP = loadGeo();
const coreP = loadCore();

let M, atlas, reader;
let activeGroup = 'jinjiang';
let NODES = [];

boot();

async function boot() {
  initThemePicker();
  try {
    M = await coreP;
  } catch (err) {
    $('#headline').textContent = '今日情报加载失败';
    $('#overview').textContent = err?.message || '请稍后刷新重试';
    return;
  }
  renderChrome();
  renderRail();
  renderBrief();
  renderPasses(M);
  renderDeep(M);
  renderWeather(M);
  reader = new Reader(M, { getAtlas: () => atlas });
  renderSkyline(M, (type, id, e) => reader.open(type, id, e));
  renderMatrix(M);
  renderFooter(M);
  bindGlobal();
  initAtlas();
  reader.syncFromHash(true);
}

/* ---------- 四套浅色主题切换 ---------- */
function initThemePicker() {
  const picker = $('#themePicker');
  picker.innerHTML = THEMES.map((t) => `
    <button class="th-btn" type="button" data-theme-set="${t.id}" title="${esc(t.title)}" aria-pressed="false">
      <span class="th-sw" style="background:${t.swatchBg};border-color:${t.swatchAcc}"><i style="background:${t.swatchChina}"></i></span>
      <span class="th-lbl">${t.name}</span>
    </button>`).join('');
  syncThemeButtons();
  picker.addEventListener('click', (e) => {
    const b = e.target.closest('[data-theme-set]');
    if (b && b.dataset.themeSet !== currentThemeId()) applyTheme(b.dataset.themeSet);
  });
  window.addEventListener('storage', (e) => {
    if (e.key === THEME_KEY && e.newValue && e.newValue !== currentThemeId()) applyTheme(e.newValue);
  });
}

function syncThemeButtons() {
  const cur = currentThemeId();
  $$('#themePicker [data-theme-set]').forEach((b) => {
    b.setAttribute('aria-pressed', String(b.dataset.themeSet === cur));
  });
}

function applyTheme(id) {
  const t = getTheme(id);
  const root = document.documentElement;
  root.classList.add('theme-switching');
  root.dataset.theme = t.id;
  try { localStorage.setItem(THEME_KEY, t.id); } catch { /* ignore */ }
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute('content', t.meta);
  syncThemeButtons();
  setPalette(t.id);
  if (atlas) atlas.setTheme(t.id);
  if (reader && reader.isOpen) reader.refreshMinis();
  requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove('theme-switching')));
}

/* ---------- 顶部与首屏文案 ---------- */
function renderChrome() {
  const s = M.summary, m = s.metrics || {}, h = M.sourceHealth;
  $('#edition').innerHTML = `<span class="live-dot" aria-hidden="true"></span><span class="mono">${esc(M.edition)}</span>`;
  $('#heroEyebrow').innerHTML = `<span class="mono">${esc(M.edition)}</span><span class="eb-sep"></span>中国母港 × 东南亚六国`;
  $('#headline').textContent = s.headline || '';
  $('#overview').textContent = s.overview || '';
  const items = [
    ['今日报道', m.stories_count, `东南亚 ${m.sea_stories_count}`],
    ['新签动作', m.new_signings_count, '登机牌'],
    ['经营信号', m.operating_signals_count, '六要素'],
    ['在线信源', `${h.ok ?? m.sources_ok}/${h.total ?? m.sources_total}`, `抓取 ${h.items_fetched ?? '—'}`],
  ];
  $('#metrics').innerHTML = items.map(([k, v, sub]) => `<div><dt>${k}</dt><dd><b class="mono">${v}</b><small>${sub}</small></dd></div>`).join('');
  document.title = `旅界雷达 · ${M.edition}`;
}

/* ---------- P2 点阵战略版图 ---------- */
function initAtlas() {
  const hero = $('#atlas');
  setPalette(currentThemeId());
  atlas = new Atlas(hero, {
    onLayout: placeOverlay,
    onHoverCountry: (iso) => markLabel(iso),
    onClickCountry: (iso, e) => reader.open('country', iso, e),
  });
  renderLabels();
  renderNodes();
  atlas.mode = { ...atlas.mode, ...modeFor(activeGroup, true) };
  geoP.then((fc) => {
    atlas.setGeo(fc);
    hero.classList.add('is-ready');
    if (reader && reader.isOpen) reader.refreshMinis();
    const o = originPoint(activeGroup);
    if (o && !atlas.reduced) {
      atlas.waves.push({ x: o[0], y: o[1], t0: performance.now() + 120, pal: PAL.china, speed: 1.05 });
      atlas._kick();
    }
  }).catch(() => hero.classList.add('geo-failed'));
  let t;
  new ResizeObserver(() => { clearTimeout(t); t = setTimeout(() => atlas.layout(), 140); }).observe(hero);
}

function modeFor(gid, silent) {
  if (!gid) {
    const heat = {};
    for (const d of M.dests.values()) heat[d.iso] = 0.72 + 0.52 * Math.max(0, d.heat - 74) / 20;
    return { tint: {}, focusA: 0.52, otherA: 0.14, heat, origin: silent ? null : originPoint(null), wavePal: PAL.ion };
  }
  const g = M.groupById.get(gid);
  const pal = PAL[g.camp] ?? PAL.ion;
  const tint = {};
  for (const iso of g.sea_focus_countries || []) tint[iso] = { pal, a: 0.92 };
  if (g.camp === 'china') tint.CHN = { pal, a: 0.42 };
  else if (g.camp === 'sea_local') tint[g.hq_iso] = { pal, a: 0.96 };
  return { tint, focusA: 0.22, otherA: 0.09, heat: {}, origin: silent ? null : originPoint(gid), wavePal: pal };
}

function originPoint(gid) {
  if (!atlas || !atlas.ready) return null;
  if (!gid) return atlas.project(HUBS[0].lon, HUBS[0].lat);
  const o = GROUP_ORIGIN[gid];
  if (!o) return null;
  const f = atlas.fitRect;
  if (o.edge === 'east') return [atlas.W - 30, f.y + f.h * (atlas.W < 900 ? 0.3 : 0.16)];
  if (o.edge === 'north') return [f.x + f.w * 0.16, Math.max(atlas.ox + 70, f.y + 8)];
  return atlas.project(o.lon, o.lat);
}

function renderLabels() {
  const wrap = $('#atlasLabels');
  wrap.innerHTML = Object.keys(COUNTRY_LABEL).map((iso) => {
    const d = M.dests.get(iso);
    return `<a class="clabel" href="#/country/${iso}" data-open="country:${iso}" data-iso="${iso}">
      <b>${esc(iso === 'CHN' ? '中国母港' : (d && d.zh) || COUNTRY_ZH[iso])}</b>
      <i class="mono">${iso}${d ? ` · ${d.heat}` : ''}</i>
    </a>`;
  }).join('');
  $$('.clabel', wrap).forEach((el) => {
    el.addEventListener('pointerenter', () => { atlas && atlas.highlight(el.dataset.iso); markLabel(el.dataset.iso); });
    el.addEventListener('pointerleave', () => { atlas && atlas.highlight(null); markLabel(null); });
  });
}

function markLabel(iso) {
  $$('.clabel').forEach((el) => el.classList.toggle('hot', el.dataset.iso === iso));
}

function renderNodes() {
  const map = new Map();
  for (const s of M.stories) {
    const key = s.iata_code || `${s.lat.toFixed(1)},${s.lng.toFixed(1)}`;
    if (!map.has(key)) map.set(key, { key, lat: s.lat, lng: s.lng, stories: [], iso: s.country_iso });
    map.get(key).stories.push(s);
  }
  for (const h of HUBS) {
    if (!map.has(h.key)) map.set(h.key, { key: h.key, lat: h.lat, lng: h.lon, stories: [], iso: 'CHN' });
    Object.assign(map.get(h.key), { hub: h });
  }
  NODES = [...map.values()].map((n) => ({
    ...n,
    heat: Math.max(0, ...n.stories.map((s) => s.heat || 0)),
    groups: new Set(n.stories.flatMap((s) => s.groups || [])),
    signings: M.signings.filter((g) => g.iata_code === n.key || n.stories.some((s) => s.id === g.story_id)),
  }));
  const wrap = $('#atlasNodes');
  wrap.innerHTML = NODES.map((n) => {
    const hot = n.heat >= 85 ? ' hot' : '';
    const title = n.hub ? `${n.hub.label} · ${n.hub.note}` : `${n.stories[0].city} · ${n.stories.length} 条动态`;
    return `<button class="node${n.hub ? ' hub' : ''}${hot}" type="button" data-node="${esc(n.key)}" aria-label="${esc(title)}">
      <i class="n-core"></i>
      <span class="n-tag mono">${esc(n.key)}${n.stories.length > 1 ? `<em>${n.stories.length}</em>` : ''}</span>
      ${n.hub ? `<span class="n-hub">${esc(n.hub.label)}<small>母港</small></span>` : ''}
    </button>`;
  }).join('');

  const card = $('#nodeCard');
  let hideT;
  $$('.node', wrap).forEach((el) => {
    const n = NODES.find((x) => x.key === el.dataset.node);
    el.addEventListener('pointerenter', (e) => { if (e.pointerType !== 'touch') { clearTimeout(hideT); showCard(n, el, false); } });
    el.addEventListener('pointerleave', () => { hideT = setTimeout(() => { if (!card.classList.contains('pinned')) hideCard(); }, 220); });
    el.addEventListener('focus', () => showCard(n, el, false));
    el.addEventListener('click', (e) => {
      if (n.stories.length === 1 && !n.hub) { hideCard(); reader.open('story', n.stories[0].id, e); return; }
      showCard(n, el, true);
    });
  });
  card.addEventListener('pointerenter', () => clearTimeout(hideT));
  card.addEventListener('pointerleave', () => { if (!card.classList.contains('pinned')) hideT = setTimeout(hideCard, 220); });
  document.addEventListener('pointerdown', (e) => {
    if (!card.hidden && !e.target.closest('#nodeCard') && !e.target.closest('.node')) hideCard();
  });
}

function showCard(n, el, pin) {
  const card = $('#nodeCard');
  const d = M.dests.get(n.iso);
  const head = n.hub
    ? `<b>${esc(n.hub.label)}</b><span>${esc(n.hub.note)}</span>`
    : `<b>${esc(n.stories[0].city)}</b><span>${esc(d ? d.zh : COUNTRY_ZH[n.iso] || n.iso)} · <span class="mono">${esc(n.key)}</span></span>`;
  card.innerHTML = `<div class="nc-head">${head}</div>
    <ul>${n.stories.map((s) => `<li><a href="#/story/${s.id}" data-open="story:${s.id}">
      <em class="cat cat-${s.category}">${esc(s.category_label)}</em><span>${esc(s.title)}</span><i class="mono">${s.heat}</i></a></li>`).join('')}</ul>
    <a class="nc-foot" href="#/country/${n.iso}" data-open="country:${n.iso}">${esc(d ? d.zh : n.iso)}档案 →</a>`;
  card.hidden = false;
  card.classList.toggle('pinned', !!pin);
  const hero = $('#atlas').getBoundingClientRect(), r = el.getBoundingClientRect();
  const cw = Math.min(316, hero.width - 24);
  card.style.width = `${cw}px`;
  const nx = r.left - hero.left, ny = r.top - hero.top;
  const ch = card.offsetHeight;
  let x, y;
  if (nx + 20 + cw <= hero.width - 12) { x = nx + 20; y = ny - 14; }
  else if (nx - 20 - cw >= 12) { x = nx - 20 - cw; y = ny - 14; }
  else {
    x = Math.min(Math.max(12, nx - cw / 2), hero.width - cw - 12);
    y = ny - 22 - ch >= 12 ? ny - 22 - ch : ny + 22;
  }
  if (x >= nx + 16 || x + cw <= nx - 16) y = Math.min(Math.max(12, y), hero.height - ch - 12);
  card.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
}

function hideCard() {
  const c = $('#nodeCard');
  c.hidden = true;
  c.classList.remove('pinned');
}

function placeOverlay() {
  if (!atlas || !atlas.ready) return;
  $$('.clabel').forEach((el) => {
    const [lon, lat] = COUNTRY_LABEL[el.dataset.iso];
    const [x, y] = atlas.project(lon, lat);
    el.style.left = `${x.toFixed(1)}px`; el.style.top = `${y.toFixed(1)}px`;
  });
  $$('.node').forEach((el) => {
    const n = NODES.find((x) => x.key === el.dataset.node);
    const [x, y] = atlas.project(n.lng, n.lat);
    el.style.left = `${x.toFixed(1)}px`; el.style.top = `${y.toFixed(1)}px`;
  });
  updateNodes();
  renderArcs(false);
}

function updateNodes() {
  const gid = activeGroup;
  $$('.node').forEach((el) => {
    const n = NODES.find((x) => x.key === el.dataset.node);
    const on = !gid || n.groups.has(gid) || n.signings.some((s) => s.group_id === gid) ||
      (n.hub && M.groupById.get(gid)?.camp === 'china' && GROUP_ORIGIN[gid]?.code === n.key);
    el.classList.toggle('dim', !on);
  });
  const g = gid && M.groupById.get(gid);
  $$('.clabel').forEach((el) => {
    const iso = el.dataset.iso;
    const lit = g && ((g.sea_focus_countries || []).includes(iso) || (g.camp === 'china' && iso === 'CHN') || g.hq_iso === iso);
    el.classList.toggle('lit', !!lit);
    el.dataset.camp = lit ? g.camp : '';
    el.classList.toggle('mute', !!g && !lit);
  });
}

function arcD(a, b, bend = 0.2) {
  const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1;
  let nx = -dy / len, ny = dx / len;
  if (nx < 0 || (Math.abs(nx) < 0.05 && ny > 0)) { nx = -nx; ny = -ny; }
  const cx = (a[0] + b[0]) / 2 + nx * len * bend, cy = (a[1] + b[1]) / 2 + ny * len * bend;
  return `M${a[0].toFixed(1)} ${a[1].toFixed(1)} Q${cx.toFixed(1)} ${cy.toFixed(1)} ${b[0].toFixed(1)} ${b[1].toFixed(1)}`;
}

function renderArcs(animate = true) {
  if (!atlas || !atlas.ready) return;
  const svg = $('.atlas-arcs');
  const { W, H } = atlas;
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  svg.setAttribute('width', W); svg.setAttribute('height', H);
  svg.classList.toggle('no-anim', !animate);
  const gid = activeGroup;
  const P = (lon, lat) => atlas.project(lon, lat);
  let plan = [], live = [], origin = null, camp = 'ion', originLabel = '';

  if (!gid) {
    live = M.corridors.map((c) => ({ a: P(c.from_lng, c.from_lat), b: P(c.to_lng, c.to_lat), camp: c.group_camp }));
  } else {
    const g = M.groupById.get(gid);
    camp = g.camp;
    origin = originPoint(gid);
    const o = GROUP_ORIGIN[gid] || {};
    originLabel = o.label || '';
    for (const iso of g.sea_focus_countries || []) {
      const t = COUNTRY_ANCHOR[iso];
      if (!t) continue;
      const b = P(t.lon, t.lat);
      if (Math.hypot(b[0] - origin[0], b[1] - origin[1]) < 10) continue;
      plan.push({ a: origin, b });
    }
    const seen = new Set();
    const targets = [
      ...M.storiesOfGroup(gid).map((s) => ({ lat: s.lat, lng: s.lng })),
      ...M.signingsOfGroup(gid).map((s) => ({ lat: s.lat, lng: s.lng })),
    ];
    for (const t of targets) {
      const b = P(t.lng, t.lat);
      const k = `${Math.round(b[0] / 6)},${Math.round(b[1] / 6)}`;
      if (seen.has(k)) continue;
      seen.add(k);
      if (Math.hypot(b[0] - origin[0], b[1] - origin[1]) < 10) continue;
      live.push({ a: origin, b, camp });
    }
  }

  const reduce = atlas.reduced;
  const planSvg = plan.map((p, i) => `
    <path class="arc plan" pathLength="1" style="--i:${i}" d="${arcD(p.a, p.b, 0.16)}"/>
    <circle class="arc-end" style="--i:${i}" cx="${p.b[0].toFixed(1)}" cy="${p.b[1].toFixed(1)}" r="2.3"/>`).join('');
  const liveSvg = live.map((p, i) => {
    const d = arcD(p.a, p.b, 0.22);
    const c = p.camp || camp;
    return `<g class="live c-${c}" style="--i:${i}">
      <path class="arc glow" pathLength="1" d="${d}"/>
      <path class="arc core" pathLength="1" d="${d}"/>
      <circle class="arc-tip" cx="${p.b[0].toFixed(1)}" cy="${p.b[1].toFixed(1)}" r="3.2"/>
      ${reduce ? '' : `<circle class="comet" r="2.4" opacity="0"><animateMotion dur="3.4s" begin="${(1.0 + i * 0.45).toFixed(2)}s" repeatCount="indefinite" path="${d}" calcMode="spline" keyTimes="0;1" keySplines=".45 0 .25 1"/><animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.12;.8;1" dur="3.4s" begin="${(1.0 + i * 0.45).toFixed(2)}s" repeatCount="indefinite"/></circle>`}
    </g>`;
  }).join('');

  let originSvg = '';
  if (origin) {
    const o = GROUP_ORIGIN[gid] || {};
    const edge = !!o.edge;
    const tx = edge && o.edge === 'east' ? origin[0] - 10 : origin[0] + 12;
    const anchor = edge && o.edge === 'east' ? 'end' : 'start';
    originSvg = `<g class="origin c-${camp}">
      <circle class="o-ring" cx="${origin[0].toFixed(1)}" cy="${origin[1].toFixed(1)}" r="9"/>
      <circle class="o-dot" cx="${origin[0].toFixed(1)}" cy="${origin[1].toFixed(1)}" r="3.2"/>
      ${o.code === 'SZX' || o.code === 'SHA' ? '' : `<text x="${tx.toFixed(1)}" y="${(origin[1] - 14).toFixed(1)}" text-anchor="${anchor}">${esc(originLabel)}</text>`}
    </g>`;
  }
  svg.innerHTML = `<g class="plan-g c-${camp}">${planSvg}</g><g class="live-g">${liveSvg}</g>${originSvg}`;
}

/* ---------- 17 集团切换轨与精简卡片 ---------- */
function renderRail() {
  const rail = $('#rail');
  const camps = ['china', 'global', 'sea_local'];
  const todayGroups = new Set(M.stories.flatMap((s) => s.groups || []).concat(M.signings.map((s) => s.group_id)));
  const chip = (gid, label, camp, extra = '') =>
    `<button class="chip c-${camp}" type="button" role="radio" data-group="${gid}" aria-checked="${activeGroup === gid}">
      <i class="chip-dot"></i>${esc(label)}${extra}
    </button>`;
  rail.innerHTML = `<div class="rail-row">${chip('', '今日走廊', 'ion')}</div>` + camps.map((c) => {
    const gs = M.groups.filter((g) => g.camp === c);
    return `<div class="rail-row"><span class="rail-camp">${CAMP[c].short}</span>${gs.map((g) =>
      chip(g.id, shortName(g.name_zh), c, todayGroups.has(g.id) ? '<b class="chip-live" title="今日有动态"></b>' : '')).join('')}</div>`;
  }).join('');

  rail.addEventListener('click', (e) => {
    const b = e.target.closest('[data-group]');
    if (b) selectGroup(b.dataset.group || '');
  });
  rail.addEventListener('keydown', (e) => {
    if (!['ArrowRight', 'ArrowLeft', 'ArrowDown', 'ArrowUp'].includes(e.key)) return;
    const chips = $$('.chip', rail);
    const i = chips.findIndex((c) => c.dataset.group === activeGroup);
    const n = chips[(i + (e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : -1) + chips.length) % chips.length];
    selectGroup(n.dataset.group || '');
    n.focus();
    e.preventDefault();
  });
}

function selectGroup(gid) {
  if (gid === activeGroup) return;
  activeGroup = gid;
  $$('#rail .chip').forEach((c) => {
    const on = c.dataset.group === gid;
    c.setAttribute('aria-checked', on);
    c.tabIndex = on ? 0 : -1;
    if (on && c.scrollIntoView && matchMedia('(max-width: 899px)').matches) {
      c.scrollIntoView({ block: 'nearest', inline: 'center', behavior: 'smooth' });
    }
  });
  hideCard();
  if (atlas && atlas.ready) atlas.setMode(modeFor(gid));
  updateNodes();
  renderArcs(true);
  renderBrief();
}

function renderBrief() {
  const el = $('#brief');
  const gid = activeGroup;
  if (!gid) {
    el.innerHTML = `<div class="brief-head"><span class="ctag c-ion">今日走廊</span><b>出海连线</b></div>
      <ul class="brief-list">${M.corridors.map((c) => `<li><a href="#/story/${c.story_id}" data-open="story:${c.story_id}">
        <span class="mono">${esc(c.from_label)} → ${esc(c.to_label)}</span><span>${esc(c.label)}</span></a></li>`).join('')}</ul>`;
    return;
  }
  const g = M.groupById.get(gid);
  const acts = M.storiesOfGroup(gid);
  el.innerHTML = `
    <div class="brief-head">
      <span class="ctag c-${g.camp}">${esc(CAMP[g.camp]?.short || '')}</span>
      <b>${esc(g.name_zh)}</b>
      <a class="cta" href="#/group/${gid}" data-open="group:${gid}">档案 ↗</a>
    </div>
    <div class="brief-nums">
      <div><b class="mono">${fmtNum(g.global_rooms)}</b><span>客房 · #${M.ranks.global_rooms(gid)}</span></div>
      <div><b class="mono">${fmtNum(g.pipeline_rooms)}</b><span>在建</span></div>
      <div><b class="mono">${g.pipeline_ratio_pct}%</b><span>储备率</span></div>
    </div>
    <p class="brief-text">${esc(g.sea_presence)}</p>
    <div class="brief-foot">
      <span class="iso-row">${(g.sea_focus_countries || []).map((i) => `<i class="mono">${i}</i>`).join('')}</span>
    </div>
    ${acts.length ? `<ul class="brief-list">${acts.slice(0, 2).map((s) => `<li><a href="#/story/${s.id}" data-open="story:${s.id}"><span class="mono">${esc(s.iata_code)}</span><span>${esc(s.title)}</span></a></li>`).join('')}</ul>` : ''}`;
}

/* ---------- 全局交互与定位桥接 ---------- */
function focusAtlas(lat, lng, gid) {
  const go = () => {
    $('#atlas').scrollIntoView({ behavior: atlas?.reduced ? 'auto' : 'smooth', block: 'start' });
    if (gid && M.groupById.has(gid) && gid !== activeGroup) setTimeout(() => selectGroup(gid), 240);
    if (lat != null && lng != null && atlas) setTimeout(() => atlas.pulseGeo(lng, lat, PAL.china), 380);
  };
  if (reader && reader.isOpen) reader.close(go);
  else go();
}

function bindGlobal() {
  document.addEventListener('click', (e) => {
    const loc = e.target.closest('[data-locate-lat]');
    if (loc) {
      e.preventDefault();
      e.stopPropagation();
      focusAtlas(Number(loc.dataset.locateLat), Number(loc.dataset.locateLng), loc.dataset.locateGroup || '');
      return;
    }
    const lt = e.target.closest('[data-light]');
    if (lt) {
      e.preventDefault();
      focusAtlas(null, null, lt.dataset.light);
      return;
    }
    const openEl = e.target.closest('[data-open]');
    if (!openEl || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey) return;
    if (openEl.closest('.node')) return;
    e.preventDefault();
    hideCard();
    const raw = openEl.dataset.open;
    const idx = raw.indexOf(':');
    if (idx > 0) reader.open(raw.slice(0, idx), raw.slice(idx + 1), e);
  });

  // 键盘回车打开登机牌
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    const pass = e.target.closest('.pass[data-open]');
    if (!pass || e.target.closest('button')) return;
    e.preventDefault();
    const raw = pass.dataset.open;
    const idx = raw.indexOf(':');
    if (idx > 0) reader.open(raw.slice(0, idx), raw.slice(idx + 1));
  });

  // 顶栏高亮与滚动吸顶
  const links = new Map($$('#nav a').map((a) => [a.dataset.sec, a]));
  const io = new IntersectionObserver((ents) => {
    for (const en of ents) {
      if (en.isIntersecting) links.forEach((a, k) => a.classList.toggle('on', k === en.target.id));
    }
  }, { rootMargin: '-42% 0px -50% 0px' });
  ['atlas', 'passes', 'stories', 'weather', 'skyline', 'matrix'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) io.observe(el);
  });

  const top = $('#topbar');
  const onScroll = () => top.classList.toggle('scrolled', window.scrollY > 8);
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();
}
