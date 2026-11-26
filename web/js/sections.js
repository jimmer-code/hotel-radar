// 旅界雷达 · 首屏下方五大功能模块（P1 登机牌 + 深度动态 + 经营晴雨 + 建筑天际线/PK + 品牌空白矩阵）
import {
  SEA, CAMP, SIGNAL, EVIDENCE, ORIGIN_LABEL, shortName, esc, fmtNum, fmtTime, hashStr, isoZh,
} from './data.js';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

export const CAT_COLOR = {
  signing: 'var(--cat-signing)',
  outbound: 'var(--cat-outbound)',
  competitor: 'var(--cat-competitor)',
  operating: 'var(--cat-operating)',
};

const PLANE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 15.5v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0V8.5l-8 5v2l8-2.5V18l-2 1.5V21l3.5-1 3.5 1v-1.5L13 18v-5l8 2.5z"/></svg>';

export function barcode(id = '') {
  let h = hashStr(id);
  let out = '';
  for (let i = 0; i < 30; i++) {
    h = Math.imul(h ^ (h >>> 13), 1274126177) >>> 0;
    const w = 1 + (h % 3);
    out += `<i style="width:${w}px;${i % 7 === 3 ? 'opacity:0' : ''}"></i>`;
  }
  return out;
}

export function passHTML(sg, M, { inReader = false } = {}) {
  const camp = CAMP[sg.group_camp]?.color || 'var(--global)';
  const origin = sg.origin_code || sg.origin_iso;
  const site = M.sites.find((s) => s.items.some((i) => i.ref === sg));
  const tag = inReader ? 'div' : 'article';
  const to = sg.iata_code === 'CHN' ? 'CN' : sg.iata_code;
  const locAttrs = site
    ? `data-locate-lat="${site.lat}" data-locate-lng="${site.lng}" data-locate-group="${esc(sg.group_id || '')}" data-locate-code="${esc(site.code)}"`
    : '';
  return `<${tag} class="pass" style="--c:${camp}" ${inReader ? '' : `data-open="signing:${esc(sg.id)}" tabindex="0" role="button" aria-label="${esc(sg.group_name)} ${esc(sg.city)} 签约研报"`}>
    <div class="pass-main">
      <div class="pass-top">
        <span>${esc(sg.date)} · ${esc(sg.country_zh || isoZh(sg.country_iso))}</span>
        <span class="pass-act">${esc(sg.action_label)}</span>
      </div>
      <div class="pass-route">
        <div><b>${esc(origin)}</b><small>${esc(ORIGIN_LABEL[origin] || sg.origin_iso)}</small></div>
        <div class="pass-fly">${PLANE}</div>
        <div class="to"><b>${esc(to)}</b><small>${esc(sg.city)}</small></div>
      </div>
      <div class="pass-grid">
        <div><span>集团</span><em>${esc(sg.group_name)}</em></div>
        <div><span>品牌</span><em title="${esc(sg.brand)}">${esc(sg.brand)}</em></div>
        <div><span>档次</span><em>${esc(sg.tier_label)}</em></div>
        <div><span>模式</span><em>${esc(sg.deal_model_label)}</em></div>
        <div><span>客房</span><em>${esc(sg.rooms_text || (sg.rooms ? `${sg.rooms} 间` : '—'))}</em></div>
        <div><span>开业</span><em>${esc(sg.expected_open || '—')}</em></div>
      </div>
      <p class="pass-sum">${esc(sg.summary)}</p>
    </div>
    <div class="pass-stub">
      <div><div class="stub-k">GATE</div><div class="stub-v" style="color:${camp}">${esc(CAMP[sg.group_camp]?.short || '—')}</div></div>
      <div><div class="stub-k">PARTNER</div><div class="stub-partner">${esc(sg.partner || '—')}</div></div>
      <div class="barcode" aria-hidden="true">${barcode(sg.id)}</div>
      ${inReader
        ? `<div class="stub-k">${esc(sg.source_name || '')}</div>`
        : `<div class="stub-go"><span>研报 →</span>${site ? `<button class="loc" type="button" ${locAttrs} title="在地图定位" aria-label="在地图定位 ${esc(site.city)}">⌖</button>` : ''}</div>`}
    </div>
  </${tag}>`;
}

/* ---------- 01 · 签约登机牌 ---------- */
export function renderPasses(M) {
  let camp = 'all';
  const seg = $('#passFilter');
  const track = $('#passList');
  const opts = [['all', '全部'], ['china', '中资'], ['global', '国际'], ['sea_local', '本土']];

  const draw = () => {
    seg.innerHTML = opts.map(([k, l]) => {
      const n = k === 'all' ? M.signings.length : M.signings.filter((s) => s.group_camp === k).length;
      return `<button type="button" role="tab" data-v="${k}" aria-selected="${camp === k}">${l}<small class="mono">${n}</small></button>`;
    }).join('');
    const list = M.signings.filter((s) => camp === 'all' || s.group_camp === camp);
    $('#sg-count').textContent = `${list.length} 笔`;
    track.innerHTML = list.length
      ? list.map((sg) => passHTML(sg, M)).join('')
      : '<div class="s-empty">该阵营暂无签约记录</div>';
  };

  seg.addEventListener('click', (e) => {
    const b = e.target.closest('[data-v]');
    if (!b) return;
    camp = b.dataset.v;
    draw();
  });

  $$('[data-scroll]').forEach((b) => b.addEventListener('click', () => {
    const card = track.firstElementChild;
    track.scrollBy({ left: Number(b.dataset.scroll) * ((card?.offsetWidth || 520) + 18), behavior: 'smooth' });
  }));

  draw();
}

/* ---------- 02 · 深度动态与出海启示 ---------- */
function storyCard(s, lead = false) {
  const c = CAT_COLOR[s.category] || 'var(--cat-competitor)';
  return `<button class="story ${lead ? 'lead' : ''}" type="button" data-open="story:${esc(s.id)}">
    <div class="s-top">
      <span class="s-cat" style="--c:${c}">${esc(s.category_label)}</span>
      <span>${esc(s.country_zh)} · ${esc(s.city)}</span>
      ${s.deep_analysis ? '<i class="deep-badge">深读</i>' : ''}
    </div>
    <h3>${esc(s.title)}</h3>
    ${s.deep_analysis ? `<p class="s-lede">${esc(s.deep_analysis.lede)}</p>` : ''}
    <p class="s-sum">${esc(s.summary)}</p>
    <div class="s-meta">
      <span class="heat">HEAT ${s.heat}<i style="--w:${s.heat}%"></i></span>
      <span>${esc(EVIDENCE[s.evidence_level] || '')}</span>
      <span class="read">${s.deep_analysis ? `${s.deep_analysis.read_minutes} 分钟 ↗` : '快讯 ↗'}</span>
    </div>
  </button>`;
}

export function renderDeep(M) {
  const deepCount = M.stories.filter((s) => s.deep_analysis).length;
  $('#storyStats').textContent = `${M.stories.length} 篇 · ${deepCount} 篇深读`;

  $('#insights').innerHTML = M.insights.map((ins, i) => `
    <button class="ins" type="button" data-open="insight:${esc(ins.id)}">
      <span class="ins-k">出海启示 0${i + 1}</span>
      <h3>${esc(ins.title)}</h3>
      <p>${esc(ins.thesis)}</p>
      <span class="ins-c">${(ins.countries || []).map((c) => `<span class="chip-iso">${c}</span>`).join('')}</span>
    </button>`).join('');

  const state = { iso: 'all', cat: 'all', deep: false };
  const isos = ['CHN', ...SEA];
  const cats = [...new Map(M.stories.map((s) => [s.category, s.category_label])).entries()];
  const count = (fn) => M.stories.filter(fn).length;

  const draw = () => {
    $('#filters').innerHTML = `
      <div class="fgroup">
        <button class="fchip ${state.iso === 'all' ? 'on' : ''}" data-f="iso:all">全部<i>${M.stories.length}</i></button>
        ${isos.map((i) => `<button class="fchip ${state.iso === i ? 'on' : ''}" data-f="iso:${i}">${isoZh(i)}<i>${count((s) => s.country_iso === i)}</i></button>`).join('')}
      </div>
      <span class="fsep"></span>
      <div class="fgroup">
        <button class="fchip ${state.cat === 'all' ? 'on' : ''}" data-f="cat:all">全类型</button>
        ${cats.map(([k, l]) => `<button class="fchip ${state.cat === k ? 'on' : ''}" data-f="cat:${k}">${esc(l)}<i>${count((s) => s.category === k)}</i></button>`).join('')}
      </div>
      <span class="fsep"></span>
      <div class="fgroup">
        <button class="fchip ${state.deep ? 'on' : ''}" data-f="deep:1">仅深读<i>${deepCount}</i></button>
      </div>`;

    const list = M.stories.filter((s) =>
      (state.iso === 'all' || s.country_iso === state.iso) &&
      (state.cat === 'all' || s.category === state.cat) &&
      (!state.deep || s.deep_analysis));
    $('#storyList').innerHTML = list.length
      ? list.map((s, i) => storyCard(s, i === 0 && list.length > 2)).join('')
      : '<div class="s-empty">当前筛选暂无报道</div>';
  };

  $('#filters').addEventListener('click', (e) => {
    const b = e.target.closest('[data-f]');
    if (!b) return;
    const [k, v] = b.dataset.f.split(':');
    if (k === 'deep') state.deep = !state.deep; else state[k] = v;
    draw();
  });

  draw();
}

/* ---------- 03 · 经营晴雨与实时汇率 ---------- */
export function weatherIcon(kind, c) {
  const sun = `<circle cx="20" cy="20" r="7" style="fill:${c}" opacity=".92"/>${[0, 45, 90, 135, 180, 225, 270, 315].map((a) => {
    const r = (a * Math.PI) / 180;
    return `<line x1="${(20 + Math.cos(r) * 11).toFixed(1)}" y1="${(20 + Math.sin(r) * 11).toFixed(1)}" x2="${(20 + Math.cos(r) * 14.5).toFixed(1)}" y2="${(20 + Math.sin(r) * 14.5).toFixed(1)}" style="stroke:${c}" stroke-width="2" stroke-linecap="round"/>`;
  }).join('')}`;
  const cloud = (x, y) => `<path d="M${x} ${y}h17a6 6 0 0 0 0-12 8 8 0 0 0-15-2 5.5 5.5 0 0 0-2 14z" style="fill:var(--card);stroke:${c}" stroke-width="1.6"/>`;
  if (kind === 'sun') return `<svg viewBox="0 0 48 48" aria-hidden="true"><g transform="translate(4 4)">${sun}</g></svg>`;
  if (kind === 'cloud') return `<svg viewBox="0 0 48 48" aria-hidden="true"><g transform="translate(-2 -4)">${sun}</g>${cloud(14, 38)}</svg>`;
  return `<svg viewBox="0 0 48 48" aria-hidden="true">${cloud(12, 28)}${[16, 23, 30].map((x) => `<line x1="${x}" y1="33" x2="${x - 3}" y2="41" style="stroke:${c}" stroke-width="2" stroke-linecap="round"/>`).join('')}</svg>`;
}

function fxVal(v, mult) {
  const n = v * mult;
  if (n >= 10000) return Math.round(n).toLocaleString('zh-CN');
  if (n >= 100) return n.toLocaleString('zh-CN', { maximumFractionDigits: 1 });
  if (n >= 10) return n.toFixed(2);
  return n.toFixed(4);
}

export function renderWeather(M) {
  $('#op-overview').textContent = M.factorOverview || '';
  $('#factors').innerHTML = M.factors.map((f) => {
    const sg = SIGNAL[f.signal] || SIGNAL.mixed;
    return `<button class="factor" type="button" style="--c:${sg.color}" data-open="factor:${esc(f.key)}">
      ${weatherIcon(sg.icon, sg.color)}
      <div class="f-top"><h3>${esc(f.label)}</h3><span class="sig">${sg.label} · ${esc(f.signal_label)}</span></div>
      <p>${esc(f.summary)}</p>
      <span class="f-link">${(f.story_ids || []).length} 篇关联 →</span>
    </button>`;
  }).join('');

  const m = M.macro;
  const fxList = (m.fx || []).slice().sort((a, b) => (a.code === 'CNY') - (b.code === 'CNY'));
  const maxAbs = Math.max(0.5, ...fxList.map((x) => Math.abs(x.change_7d_pct || 0)));
  const asof = fmtTime(m.asof);
  let mult = 1;

  const drawFx = () => {
    $('#fxboard').innerHTML = `
      <div class="fx-h">
        <div class="fx-mult" role="group" aria-label="换算金额">
          ${[[1, '¥1'], [100, '¥100'], [10000, '¥1万']].map(([v, l]) => `<button type="button" data-mult="${v}" class="${mult === v ? 'on' : ''}">${l}</button>`).join('')}
        </div>
        <span class="mono">${esc(asof)}</span>
      </div>
      ${fxList.map((x) => {
        const up = (x.change_7d_pct || 0) >= 0;
        const inner = `
          <span class="fx-code">${x.code.split('').map((ch) => `<b>${ch}</b>`).join('')}</span>
          <span class="fx-name">${esc(x.name)}<small>${esc(x.country_zh)}</small></span>
          <span class="fx-val">${x.code === 'CNY' ? (mult === 1 ? '基准' : `¥${mult.toLocaleString('zh-CN')}`) : fxVal(x.cny_to_local, mult)}</span>
          <span class="fx-chg ${up ? 'fx-up' : 'fx-dn'}"><i style="width:${(Math.abs(x.change_7d_pct || 0) / maxAbs) * 28}px;background:currentColor"></i>${up ? '+' : ''}${(x.change_7d_pct || 0).toFixed(2)}%</span>`;
        return x.code === 'CNY'
          ? `<div class="fx-row" title="${esc(x.note)}">${inner}</div>`
          : `<button class="fx-row" type="button" data-open="country:${x.country_iso}" title="${esc(x.note)}">${inner}</button>`;
      }).join('')}
      ${(m.commodities || []).map((c) => `
        <div class="fx-cmd">
          <span>${esc(c.name)} · ${esc(c.unit)}</span>
          <span><b>${c.price}</b> <span class="${c.change_pct >= 0 ? 'fx-up' : 'fx-dn'}">${c.change_pct >= 0 ? '+' : ''}${c.change_pct}%</span></span>
        </div>`).join('')}`;
  };

  $('#fxboard').addEventListener('click', (e) => {
    const b = e.target.closest('[data-mult]');
    if (!b) return;
    mult = Number(b.dataset.mult);
    drawFx();
  });

  drawFx();
}

/* ---------- 04 · 17 集团建筑天际线 + 快捷 PK ---------- */
const PK_METRICS = {
  rooms: { label: '客房规模', get: (g) => g.global_rooms, pipe: (g) => g.pipeline_rooms, fmt: (v) => fmtNum(v) },
  props: { label: '门店数', get: (g) => g.global_properties, fmt: (v) => v.toLocaleString('zh-CN') },
  ratio: { label: '储备率', get: (g) => g.pipeline_ratio_pct, fmt: (v) => `${v}%` },
  brands: { label: '品牌数', get: (g) => g.brand_count, fmt: (v) => `${v}` },
};

export function renderSkyline(M, onOpen) {
  const state = { metric: 'rooms', camp: 'all', duelA: 'jinjiang', duelB: 'marriott' };
  const sky = $('#skylineBars');
  const wrap = sky.parentElement;
  const tip = document.createElement('div');
  tip.className = 'pk-tip';
  wrap.appendChild(tip);

  sky.innerHTML = M.groups.map((g) => `
    <div class="bld ${g.id === 'jinjiang' ? 'me' : ''}" data-g="${g.id}" style="--c:${CAMP[g.camp]?.color}" role="button" tabindex="0" aria-label="${esc(g.name_zh)} 机构档案">
      <div class="bld-area"><span class="bld-val"></span><div class="bld-pipe"></div><div class="bld-body"><span class="bld-cap"></span></div></div>
      <div class="bld-name">${esc(shortName(g.name_zh))}<small>${esc(g.name_en)}</small></div>
    </div>`).join('');

  const tools = $('#pk-tools');
  const drawTools = () => {
    tools.innerHTML = `
      <div class="fgroup">${Object.entries(PK_METRICS).map(([k, m]) => `<button class="fchip ${state.metric === k ? 'on' : ''}" data-m="${k}">${m.label}</button>`).join('')}</div>
      <span class="fsep"></span>
      <div class="fgroup">
        <button class="fchip ${state.camp === 'all' ? 'on' : ''}" data-c="all">全部<i>${M.groups.length}</i></button>
        ${Object.entries(CAMP).map(([k, c]) => `<button class="fchip ${state.camp === k ? 'on' : ''}" data-c="${k}"><i class="dot-sq" style="background:${c.color}"></i>${c.short}<i>${M.groups.filter((g) => g.camp === k).length}</i></button>`).join('')}
      </div>`;
  };

  const drawSky = () => {
    const PM = PK_METRICS[state.metric];
    const max = Math.max(1, ...M.groups.map((g) => PM.get(g) + (PM.pipe ? PM.pipe(g) : 0)));
    const SC = (sky.querySelector('.bld-area')?.clientHeight || 360) - 60;
    const els = $$('.bld', sky);
    const first = new Map(els.map((el) => [el, el.getBoundingClientRect().left]));
    const sorted = M.groups.slice().sort((a, b) => PM.get(b) - PM.get(a));
    for (const g of sorted) {
      const el = sky.querySelector(`[data-g="${g.id}"]`);
      const h = (PM.get(g) / max) * SC;
      const p = PM.pipe ? (PM.pipe(g) / max) * SC : 0;
      el.style.setProperty('--h', `${Math.max(4, h)}px`);
      el.style.setProperty('--p', `${p}px`);
      el.querySelector('.bld-val').textContent = PM.fmt(PM.get(g));
      el.classList.toggle('dim', state.camp !== 'all' && g.camp !== state.camp);
      sky.appendChild(el);
    }
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
      for (const el of els) {
        const dx = first.get(el) - el.getBoundingClientRect().left;
        if (!dx) continue;
        el.style.transition = 'none';
        el.style.transform = `translateX(${dx}px)`;
        requestAnimationFrame(() => {
          el.style.transition = 'transform .65s cubic-bezier(.22,1,.36,1), opacity .3s';
          el.style.transform = '';
        });
      }
    }
    drawTools();
  };

  tools.addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.m) state.metric = b.dataset.m;
    if (b.dataset.c) state.camp = b.dataset.c;
    drawSky();
  });

  const showTip = (el) => {
    const g = M.groupById.get(el.dataset.g);
    if (!g) return;
    tip.innerHTML = `<div class="k">${esc(CAMP[g.camp]?.label)} · ${esc(g.ticker || g.hq_country)}</div>
      <h4>${esc(g.name_zh)}</h4>
      <dl>
        <dt>门店</dt><dd>${g.global_properties.toLocaleString('zh-CN')}</dd>
        <dt>客房</dt><dd>${fmtNum(g.global_rooms)}</dd>
        <dt>在建</dt><dd>${fmtNum(g.pipeline_rooms)}</dd>
        <dt>储备率</dt><dd>${g.pipeline_ratio_pct}%</dd>
        <dt>排名</dt><dd>#${M.ranks.global_rooms(g.id)} / ${M.groups.length}</dd>
      </dl>`;
    tip.classList.add('on');
  };
  sky.addEventListener('pointerover', (e) => { const el = e.target.closest('.bld'); if (el) showTip(el); });
  sky.addEventListener('pointerleave', () => tip.classList.remove('on'));
  sky.addEventListener('click', (e) => { const el = e.target.closest('.bld'); if (el) onOpen('group', el.dataset.g, e); });
  sky.addEventListener('keydown', (e) => {
    const el = e.target.closest('.bld');
    if (el && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); onOpen('group', el.dataset.g, e); }
  });

  // 紧凑双集团同框 PK 条
  const drawDuel = () => {
    const A = M.groupById.get(state.duelA) || M.groups[0];
    const B = M.groupById.get(state.duelB) || M.groups[1];
    const opt = (sel) => ['china', 'global', 'sea_local'].map((c) =>
      `<optgroup label="${CAMP[c].label}">${M.groups.filter((g) => g.camp === c).map((g) => `<option value="${g.id}"${g.id === sel ? ' selected' : ''}>${esc(g.name_zh)}</option>`).join('')}</optgroup>`).join('');
    const rows = [
      ['global_rooms', '客房', fmtNum],
      ['global_properties', '门店', (v) => v.toLocaleString('zh-CN')],
      ['pipeline_rooms', '在建', fmtNum],
      ['pipeline_ratio_pct', '储备率', (v) => `${v}%`],
      ['brand_count', '品牌', (v) => v],
    ];
    const sa = new Set(A.sea_focus_countries || []), sb = new Set(B.sea_focus_countries || []);
    $('#duelBar').innerHTML = `
      <div class="du-top">
        <div class="du-pick">
          <label style="--c:${CAMP[A.camp]?.color}"><select data-duel="A" aria-label="集团 A">${opt(A.id)}</select></label>
          <span class="mono du-vs">VS</span>
          <label style="--c:${CAMP[B.camp]?.color}"><select data-duel="B" aria-label="集团 B">${opt(B.id)}</select></label>
        </div>
        <div class="du-geo">
          ${SEA.map((iso) => `<span class="du-iso ${sa.has(iso) ? 'a' : ''} ${sb.has(iso) ? 'b' : ''}" title="${isoZh(iso)}">${iso}</span>`).join('')}
        </div>
        <div class="du-links">
          <button class="fchip" type="button" data-open="group:${A.id}">${esc(shortName(A.name_zh))} ↗</button>
          <button class="fchip" type="button" data-open="group:${B.id}">${esc(shortName(B.name_zh))} ↗</button>
        </div>
      </div>
      <div class="du-metrics">
        ${rows.map(([k, l, f]) => {
          const a = A[k] || 0, b = B[k] || 0, mx = Math.max(a, b, 1);
          return `<div class="du-item">
            <span class="du-label">${l}</span>
            <div class="du-bars">
              <b class="mono${a >= b ? ' win' : ''}">${f(a)}</b>
              <span class="du-track l" style="--c:${CAMP[A.camp]?.color}"><i style="width:${(a / mx) * 100}%"></i></span>
              <span class="du-track r" style="--c:${CAMP[B.camp]?.color}"><i style="width:${(b / mx) * 100}%"></i></span>
              <b class="mono${b >= a ? ' win' : ''}">${f(b)}</b>
            </div>
          </div>`;
        }).join('')}
      </div>`;
    $$('#duelBar select').forEach((s) => s.addEventListener('change', () => {
      state[`duel${s.dataset.duel}`] = s.value;
      drawDuel();
    }));
  };

  drawSky();
  drawDuel();
}

/* ---------- 05 · 48 品牌空白矩阵 ---------- */
export function cellData(M, tierKey, iso) {
  const list = M.brands.filter((b) => b.tier === tierKey && (b.sea_countries || []).includes(iso));
  const cn = list.filter((b) => b.camp === 'china');
  return { list, cn, state: list.length === 0 ? 'void' : cn.length === 0 ? 'gap' : 'ok' };
}

export function renderMatrix(M) {
  const mx = $('#matrixGrid'), det = $('#mx-detail'), tools = $('#mx-tools');
  const tiers = M.tiers;
  let lens = 'all';
  const max = Math.max(1, ...tiers.flatMap((t) => SEA.map((i) => cellData(M, t.key, i).list.length)));
  const cells = [];
  for (const t of tiers) for (const iso of SEA) cells.push({ t, iso, ...cellData(M, t.key, iso) });

  mx.innerHTML = `<div class="mx-corner mono">ADR</div>${SEA.map((i) => `<button class="mx-h" type="button" data-open="country:${i}">${isoZh(i)}<small>${i}</small></button>`).join('')}` +
    tiers.map((t) => `<div class="mx-r">${esc(t.label)}<small>${esc(t.adr_band_usd)}</small></div>` + SEA.map((iso) => {
      const c = cells.find((x) => x.t === t && x.iso === iso);
      return `<button class="cell ${c.state === 'ok' ? '' : c.state}" type="button" data-cell="${t.key}|${iso}" style="--d:${(c.list.length / max).toFixed(2)}" aria-label="${isoZh(iso)} ${esc(t.label)}：${c.list.length} 品牌，中资 ${c.cn.length}">
        <span class="n">${c.list.length}</span>
        <span class="dots">${c.list.map((b) => `<i class="${b.camp === 'china' ? 'cn' : ''}" style="--c:${CAMP[b.camp]?.color}" title="${esc(b.name_zh)}"></i>`).join('')}</span>
        ${c.state === 'void' ? '<span class="tag">白地</span>' : c.state === 'gap' ? '<span class="tag">中资空白</span>' : ''}
      </button>`;
    }).join('')).join('');

  const drawTools = () => {
    tools.innerHTML = `
      <div class="fgroup">${[['all', '全部'], ['china', '只看中资'], ['heat', '密度热力']].map(([k, l]) => `<button class="fchip ${lens === k ? 'on' : ''}" data-lens="${k}">${l}</button>`).join('')}</div>
      <span class="fsep"></span>
      <div class="fgroup mx-legend">${Object.values(CAMP).map((c) => `<span><i class="dot-sq" style="background:${c.color}"></i>${c.short}</span>`).join('')}</div>`;
  };

  const gaps = cells.filter((c) => c.state === 'gap').sort((a, b) => b.list.length - a.list.length);
  const voids = cells.filter((c) => c.state === 'void');

  const overview = () => {
    det.innerHTML = `
      <div class="k">WHITE SPACE · 42 赛道格</div>
      <h3>${gaps.length} 格中资空白 · ${voids.length} 格无人区</h3>
      <div class="k" style="margin:14px 0 8px">优先切入 TOP 6</div>
      <div class="blist">${gaps.slice(0, 6).map((c) => `
        <button class="bitem" type="button" data-cell="${c.t.key}|${c.iso}" style="--c:var(--china)">
          <i></i>
          <span><b>${isoZh(c.iso)} · ${esc(c.t.label)}</b><small>${c.list.length} 竞品在位 · 中资 0</small></span>
          <span>→</span>
        </button>`).join('')}</div>`;
  };

  const showCell = (key) => {
    $$('.cell', mx).forEach((el) => el.classList.toggle('sel', el.dataset.cell === key));
    const [tk, iso] = key.split('|');
    const t = M.tierByKey.get(tk);
    const c = cellData(M, tk, iso);
    const verdict = c.state === 'void'
      ? `<div class="verdict void">尚无收录品牌 · 先手白地</div>`
      : c.state === 'gap'
        ? `<div class="verdict gap">${c.list.length} 竞品已验证 · 中资 0 占位（${esc(t.adr_band_usd)}）</div>`
        : `<div class="verdict">中资 ${c.cn.length}（${c.cn.map((b) => esc(b.name_zh)).join('、')}）· 竞品 ${c.list.length - c.cn.length}</div>`;
    det.innerHTML = `
      <div class="k">${iso} · ${esc(t.adr_band_usd)}</div>
      <h3>${isoZh(iso)} · ${esc(t.label)}</h3>
      ${verdict}
      <div class="blist">${c.list.map((b) => `
        <button class="bitem" type="button" data-open="brand:${esc(b.id)}" style="--c:${CAMP[b.camp]?.color}">
          <i></i>
          <span><b>${esc(b.name_zh)}</b><small>${esc(b.group_name)} · ${esc(b.positioning)}</small></span>
          <span>↗</span>
        </button>`).join('')}</div>
      <button class="fchip" style="margin-top:14px" data-back>← 返回 TOP 6</button>`;
  };

  tools.addEventListener('click', (e) => {
    const b = e.target.closest('[data-lens]');
    if (!b) return;
    lens = b.dataset.lens;
    mx.classList.toggle('lens-china', lens === 'china');
    mx.classList.toggle('lens-heat', lens === 'heat');
    drawTools();
  });
  mx.addEventListener('click', (e) => { const b = e.target.closest('[data-cell]'); if (b) showCell(b.dataset.cell); });
  det.addEventListener('click', (e) => {
    const b = e.target.closest('[data-cell]');
    if (b) showCell(b.dataset.cell);
    if (e.target.closest('[data-back]')) { $$('.cell', mx).forEach((el) => el.classList.remove('sel')); overview(); }
  });

  drawTools();
  overview();
}

export function renderFooter(M) {
  const h = M.sourceHealth;
  $('#foot').innerHTML = `
    <div class="foot-left">
      <b>旅界雷达 · HOTEL RADAR</b>
      <span>${esc(M.catalog.data_note || '')}</span>
    </div>
    <div class="foot-right mono">
      <span>${esc(M.edition)}</span>
      <span>更新 ${esc(fmtTime(M.generatedAt))}</span>
      <span>信源 ${h.ok ?? 0}/${h.total ?? 0}</span>
      <a href="feed.xml" target="_blank" rel="noopener">RSS</a>
      <a href="llms.txt" target="_blank" rel="noopener">llms.txt</a>
    </div>`;
}
