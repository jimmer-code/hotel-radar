// 旅界雷达 · 全屏沉浸式深度阅读层（零 d3 依赖，内置点阵定位小图与一键复制简报）
import {
  SEA, CAMP, SIGNAL, EVIDENCE, TREND, COUNTRY_BOX, esc, fmtNum, fmtTime, isoZh, matchBrand,
} from './data.js';
import { PAL, ATLAS_BOX } from './atlas.js';
import { passHTML, cellData, CAT_COLOR } from './sections.js';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

export class Reader {
  constructor(M, hooks = {}) {
    this.M = M;
    this.hooks = hooks; // { getAtlas, onLight, onLocate }
    this.el = $('#reader');
    this.body = $('#rd-body');
    this.scroller = $('#rd-scroll');
    this.crumbs = $('#rd-crumbs');
    this.copyBtn = $('#rd-copy');
    this.bar = $('#rd-progress');
    this.depth = 0;
    this.isOpen = false;
    this.currentCopyText = '';
    this.navIds = null;

    $('#rd-back').addEventListener('click', () => this.close());
    this.copyBtn.addEventListener('click', () => this._copyBrief());
    document.addEventListener('keydown', (e) => {
      if (!this.isOpen) return;
      if (e.key === 'Escape') this.close();
      else if (this.navIds && e.key === 'ArrowLeft' && !e.metaKey && !e.ctrlKey) this.open('story', this.navIds.prev);
      else if (this.navIds && e.key === 'ArrowRight' && !e.metaKey && !e.ctrlKey) this.open('story', this.navIds.next);
    });
    this.scroller.addEventListener('scroll', () => {
      const s = this.scroller;
      const p = s.scrollTop / Math.max(1, s.scrollHeight - s.clientHeight);
      this.bar.style.width = `${(p * 100).toFixed(1)}%`;
    }, { passive: true });
    window.addEventListener('popstate', () => this.syncFromHash());
  }

  static parse(hash) {
    const m = /^#\/(story|site|country|group|brand|factor|insight|signing)\/(.+)$/.exec(hash || '');
    return m ? { type: m[1], id: decodeURIComponent(m[2]) } : null;
  }

  syncFromHash(initial = false) {
    const r = Reader.parse(location.hash);
    if (this.closing) {
      this.closing = false;
      if (r) history.replaceState(null, '', location.pathname + location.search);
      this.depth = 0;
      this.hide();
      return;
    }
    if (r) {
      if (!this.isOpen) { this.depth = initial ? 0 : 1; this.show(null); }
      this.render(r);
    } else if (this.isOpen) {
      this.depth = 0;
      this.hide();
    }
  }

  open(type, id, origin) {
    const hash = `#/${type}/${encodeURIComponent(id)}`;
    if (location.hash === hash && this.isOpen) return;
    history.pushState({ rd: 1 }, '', hash);
    if (!this.isOpen) { this.depth = 1; this.show(origin); } else this.depth++;
    this.render({ type, id });
  }

  close(after) {
    if (!this.isOpen) { after && after(); return; }
    this._afterClose = after || null;
    if (this.depth > 0) { this.closing = true; history.go(-this.depth); }
    else { history.replaceState(null, '', location.pathname + location.search); this.hide(); }
  }

  show(origin) {
    this.isOpen = true;
    this.lastFocus = document.activeElement;
    const x = origin?.clientX ?? innerWidth / 2;
    const y = origin?.clientY ?? innerHeight / 2;
    this.el.style.setProperty('--ox', `${x}px`);
    this.el.style.setProperty('--oy', `${y}px`);
    this.el.hidden = false;
    document.documentElement.classList.add('reading');
    void this.el.offsetWidth;
    requestAnimationFrame(() => this.el.classList.add('open'));
    setTimeout(() => $('#rd-back').focus({ preventScroll: true }), 80);
  }

  hide() {
    this.isOpen = false;
    this.navIds = null;
    this.el.classList.remove('open');
    document.title = `旅界雷达 · ${this.M.edition}`;
    const done = () => {
      if (this.isOpen) return;
      this.el.hidden = true;
      document.documentElement.classList.remove('reading');
      const cb = this._afterClose;
      this._afterClose = null;
      if (cb) cb();
      else this.lastFocus?.focus?.({ preventScroll: true });
    };
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) done();
    else setTimeout(done, 460);
  }

  render({ type, id }) {
    this.navIds = null;
    this.currentCopyText = '';
    const fn = {
      story: () => this.story(id),
      signing: () => this.signing(id),
      site: () => this.site(id),
      country: () => this.country(id),
      group: () => this.group(id),
      brand: () => this.brand(id),
      factor: () => this.factor(id),
      insight: () => this.insight(id),
    }[type];
    const out = fn?.() || { crumbs: '未找到', html: `<p class="rp-note">未找到对应条目（${esc(type)}/${esc(id)}）。</p>` };
    this.crumbs.innerHTML = out.crumbs;
    this.body.innerHTML = out.html;
    this.currentCopyText = out.copyText || '';
    this.copyBtn.hidden = !this.currentCopyText;
    this.copyBtn.textContent = '复制简报';
    this.body.classList.remove('swap');
    void this.body.offsetWidth;
    this.body.classList.add('swap');
    this.scroller.scrollTo({ top: 0, behavior: 'instant' });
    this.bar.style.width = '0';
    document.title = `${out.title || '旅界雷达'} · 旅界雷达`;
    requestAnimationFrame(() => this.refreshMinis());
  }

  refreshMinis() {
    if (!this.isOpen) return;
    const atlas = this.hooks.getAtlas?.();
    if (!atlas || !atlas.features) return;
    $$('canvas[data-mini]', this.body).forEach((cv) => {
      try {
        const cfg = JSON.parse(cv.dataset.mini);
        atlas.renderMini(cv, cfg);
      } catch { /* ignore */ }
    });
  }

  async _copyBrief() {
    if (!this.currentCopyText) return;
    try {
      await navigator.clipboard.writeText(this.currentCopyText);
      this.copyBtn.textContent = '已复制 ✓';
      setTimeout(() => { this.copyBtn.textContent = '复制简报'; }, 1600);
    } catch {
      this.copyBtn.textContent = '复制失败';
      setTimeout(() => { this.copyBtn.textContent = '复制简报'; }, 1600);
    }
  }

  miniMap(cfg) {
    return `<canvas class="minimap-cv" data-mini="${esc(JSON.stringify(cfg))}" role="img" aria-label="点阵定位图"></canvas>`;
  }

  gauge(v, label, c = 'var(--china)') {
    const val = Math.max(0, Math.min(100, Number(v) || 0));
    const a = Math.PI * (1 - val / 100);
    const x = 40 + Math.cos(a) * 32, y = 42 - Math.sin(a) * 32;
    return `<div class="gauge"><svg viewBox="0 0 80 46"><path d="M8 42a32 32 0 0 1 64 0" fill="none" class="g-track" stroke-width="7" stroke-linecap="round"/><path d="M8 42A32 32 0 0 1 ${x.toFixed(1)} ${y.toFixed(1)}" fill="none" style="stroke:${c}" stroke-width="7" stroke-linecap="round"/></svg><b>${val}</b><span>${label}</span></div>`;
  }

  crumb(...parts) {
    return parts.map((p, i) => (i === parts.length - 1 ? `<b>${esc(p)}</b>` : esc(p))).join(' / ');
  }

  groupChip(gid) {
    const g = this.M.groupById.get(gid);
    return g ? `<button class="lchip" type="button" data-open="group:${g.id}" style="--c:${CAMP[g.camp]?.color}"><i></i>${esc(g.name_zh)}</button>` : '';
  }

  brandChips(names) {
    return (names || []).map((n) => {
      const b = matchBrand(this.M, n);
      return b
        ? `<button class="lchip" type="button" data-open="brand:${b.id}" style="--c:${CAMP[b.camp]?.color}"><i></i>${esc(n)}</button>`
        : `<span class="lchip static"><i></i>${esc(n)}</span>`;
    }).join('');
  }

  storyBody(s) {
    const da = s.deep_analysis;
    const ins = this.M.insights.filter((i) => (i.anchored_story_ids || []).includes(s.id));
    let n = 0;
    const num = () => String(++n).padStart(2, '0');
    let html = '';
    if (da) {
      html += `
        <section class="rp-sec"><div class="rp-num">${num()} · DEAL STRUCTURE</div><h2>交易结构拆解</h2><p>${esc(da.deal_structure)}</p></section>
        <section class="rp-sec"><div class="rp-num">${num()} · COMPETITIVE LANDSCAPE</div><h2>竞品格局冲击</h2><p>${esc(da.competitive_impact)}</p></section>
        <section class="rp-sec playbook"><div class="rp-num">${num()} · CHINA HQ PLAYBOOK</div><h2>中国总部打法 · 给锦江中国区的建议</h2><p>${esc(da.china_playbook)}</p></section>
        <section class="rp-sec redline"><div class="rp-num">${num()} · RED LINES</div><h2>风险红线</h2><p>${esc(da.risk_redlines)}</p></section>`;
    } else {
      html += `<section class="rp-sec"><div class="rp-num">${num()} · BRIEF</div><h2>事件要点</h2><p>${esc(s.summary)}</p></section>`;
      if (s.outbound_angle) html += `<section class="rp-sec playbook"><div class="rp-num">${num()} · CHINA HQ ANGLE</div><h2>出海视角</h2><p>${esc(s.outbound_angle)}</p></section>`;
    }
    const ev = da?.evidence_points?.length
      ? da.evidence_points.map((e) => ({ claim: e.claim, src: e.source_name, tier: e.tier }))
      : (s.key_facts || []).map((k) => ({ claim: k, src: s.sources?.[0]?.name, tier: s.sources?.[0]?.tier }));
    html += `<section class="rp-sec"><div class="rp-num">${num()} · FACT CHECK</div><h2>事实核验 <small>· ${esc(EVIDENCE[s.evidence_level] || '')}</small></h2>
      <div class="ev">${ev.map((e) => `<div class="ev-item"><span class="ck">✓</span><div><p>${esc(e.claim)}</p><small>${esc(e.src || '—')}${e.tier ? `<span class="tier-b ${esc(e.tier)}">${esc(e.tier)}</span>` : ''}</small></div></div>`).join('')}</div></section>`;
    html += `<section class="rp-sec"><div class="rp-num">${num()} · SOURCE TRACE</div><h2>信源溯源</h2>
      ${(s.sources || []).map((x) => `<div class="src"><time>${esc(fmtTime(x.published_at))}</time><div><b>${esc(x.name)}</b><span class="tier-b ${esc(x.tier)}">${esc(x.tier)}</span><br><span class="src-title">${esc(x.title)}</span><br><a href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">${esc(x.url)}</a></div></div>`).join('')}
      <p class="rp-note" style="margin-top:14px">首次捕获 ${esc(s.first_seen_date)} · 持续 ${s.day_span} 天 · <code>${esc(s.event_key)}</code></p></section>`;
    if (ins.length) {
      html += `<section class="rp-sec"><div class="rp-num">${num()} · OUTBOUND INSIGHT</div><h2>关联出海启示</h2>
        <div class="cards">${ins.map((i) => `<button class="mini-story" type="button" data-open="insight:${i.id}"><small>${(i.countries || []).join(' / ')}</small><b>${esc(i.title)}</b><p>${esc(i.thesis)}</p></button>`).join('')}</div></section>`;
    }
    return html;
  }

  storySide(s) {
    const f = s.factor ? this.M.factorByKey.get(s.factor) : null;
    const tier = s.tier ? this.M.tierByKey.get(s.tier) : null;
    const pts = [{ lon: s.lng, lat: s.lat, label: s.city.split(' / ')[0], pal: PAL.china }];
    if (s.origin_iso === 'CHN' && s.country_iso !== 'CHN' && s.origin_lng != null) {
      pts.push({ lon: s.origin_lng, lat: s.origin_lat, label: s.origin_city || '中国母港', pal: PAL.ion });
    }
    const minLon = Math.min(...pts.map((p) => p.lon)) - 8;
    const maxLon = Math.max(...pts.map((p) => p.lon)) + 8;
    const minLat = Math.min(...pts.map((p) => p.lat)) - 6;
    const maxLat = Math.max(...pts.map((p) => p.lat)) + 6;
    const g0 = this.M.groupById.get(s.groups?.[0]);
    const campPal = g0 ? (PAL[g0.camp] ?? PAL.ion) : PAL.ion;

    return `<aside class="rp-side">
      <div class="side-card">
        <h4>定位 · ${esc(s.iata_code || s.country_iso)}</h4>
        ${this.miniMap({ focus: [s.country_iso], points: pts, pal: campPal, box: { lon0: minLon, lon1: maxLon, lat0: minLat, lat1: maxLat } })}
      </div>
      <div class="side-card"><h4>信号强度</h4><div class="gauges">${this.gauge(s.importance, '重要度')}${this.gauge(s.heat, '热度', 'var(--global)')}${this.gauge(s.sea_relevance, '东南亚相关', 'var(--local)')}</div></div>
      ${s.key_facts?.length ? `<div class="side-card"><h4>关键事实</h4><ul>${s.key_facts.map((k) => `<li>${esc(k)}</li>`).join('')}</ul></div>` : ''}
      ${s.outbound_angle && s.deep_analysis ? `<div class="side-card"><h4>出海视角</h4><p class="quote">${esc(s.outbound_angle)}</p></div>` : ''}
      ${s.groups?.length ? `<div class="side-card"><h4>涉及集团</h4><div class="linkchips">${s.groups.map((g) => this.groupChip(g)).join('')}</div></div>` : ''}
      ${s.brands?.length ? `<div class="side-card"><h4>涉及品牌</h4><div class="linkchips">${this.brandChips(s.brands)}</div></div>` : ''}
      ${tier ? `<div class="side-card"><h4>档次</h4><span class="lchip static">${esc(tier.label)} · ${esc(tier.adr_band_usd)}</span></div>` : ''}
      ${f ? `<div class="side-card"><h4>经营要素</h4><button class="lchip" type="button" data-open="factor:${f.key}" style="--c:${SIGNAL[f.signal]?.color}"><i></i>${esc(f.label)} · ${esc(f.signal_label)}</button></div>` : ''}
      <div class="side-card"><h4>所在市场</h4><div class="linkchips">
        <button class="lchip" type="button" data-open="country:${s.country_iso}"><i></i>${esc(s.country_zh)}档案</button>
        <button class="lchip" type="button" data-locate-lat="${s.lat}" data-locate-lng="${s.lng}" data-locate-group="${esc(s.groups?.[0] || '')}"><i></i>⌖ 地图定位</button>
      </div></div>
    </aside>`;
  }

  storyHead(s, h = 'h1') {
    const da = s.deep_analysis;
    const acc = CAMP[this.M.groupById.get(s.groups?.[0])?.camp]?.color || 'var(--china)';
    return `<div class="rp-kicker">
        <span class="tag acc" style="--acc:${acc}">${esc(s.category_label)}</span>
        <span>${da ? 'DEEP REPORT' : 'BRIEF'}</span>
        <span>${esc(s.country_zh)} · ${esc(s.city)}</span>
      </div>
      <${h} class="rp-title" ${h === 'h1' ? 'id="rd-title"' : ''}>${esc(s.title)}</${h}>
      <p class="rp-lede" style="--acc:${acc}">${esc(da?.lede || s.summary)}</p>
      <div class="rp-meta">
        <span>发布<b>${esc(fmtTime(s.published_at))}</b></span>
        ${da ? `<span>阅读<b>${da.read_minutes} 分钟</b></span>` : ''}
        <span>证据<b>${esc(EVIDENCE[s.evidence_level] || '—')}</b></span>
        <span>趋势<b>${esc(TREND[s.heat_trend] || s.heat_trend)}</b></span>
        <span>信源<b>${s.sources?.length || 0}</b></span>
      </div>`;
  }

  story(id, signingId) {
    const s = this.M.storyById.get(id);
    if (!s) return null;
    const list = this.M.stories, i = list.indexOf(s);
    const prev = list[(i - 1 + list.length) % list.length];
    const next = list[(i + 1) % list.length];
    this.navIds = { prev: prev.id, next: next.id };
    const sgs = this.M.signingsByStory.get(s.id) || [];
    const ordered = signingId ? sgs.slice().sort((a) => (a.id === signingId ? -1 : 1)) : sgs;
    const da = s.deep_analysis;
    const copyText = [
      `【旅界雷达 · ${this.M.edition}】${s.title}`,
      `${s.country_zh} · ${s.city} | ${s.category_label} | 热度 ${s.heat}`,
      '',
      da ? da.lede : s.summary,
      da ? `\n【中国总部打法】${da.china_playbook}` : '',
      da ? `\n【风险红线】${da.risk_redlines}` : '',
      `\n链接：${location.href}`,
    ].filter(Boolean).join('\n');

    return {
      title: s.title,
      crumbs: this.crumb('深度动态', s.category_label, `${s.country_zh}·${s.city}`),
      copyText,
      html: `${this.storyHead(s)}
        <div class="rp-grid"><div class="rp-main">
          ${ordered.map((sg) => `<div class="rd-pass">${passHTML(sg, this.M, { inReader: true })}</div>`).join('')}
          ${this.storyBody(s)}
        </div>${this.storySide(s)}</div>
        <nav class="rp-next">
          <button type="button" data-open="story:${prev.id}"><small>← 上一篇</small><b>${esc(prev.title)}</b></button>
          <button type="button" data-open="story:${next.id}"><small>下一篇 →</small><b>${esc(next.title)}</b></button>
        </nav>`,
    };
  }

  signing(id) {
    const sg = this.M.signingById.get(id);
    if (!sg) return null;
    if (this.M.storyById.has(sg.story_id)) return this.story(sg.story_id, id);
    return {
      title: sg.group_name,
      crumbs: this.crumb('签约登机牌', sg.group_name),
      html: `<h1 class="rp-title" id="rd-title">${esc(sg.group_name)} · ${esc(sg.brand)}</h1>
        <div class="rd-pass">${passHTML(sg, this.M, { inReader: true })}</div>`,
    };
  }

  site(id) {
    const site = this.M.siteById.get(id);
    if (!site) return null;
    const d = this.M.destByIso.get(site.iso);
    const fx = this.M.fxByIso.get(site.iso);
    const rooms = site.signings.reduce((a, s) => a + (s.rooms || 0), 0);
    const name = site.hq ? '深圳 · 锦江酒店（中国区）总部' : site.city;
    return {
      title: name,
      crumbs: this.crumb('战略版图', d?.zh || site.iso, name),
      html: `<div class="rp-kicker"><span class="tag">城市档案</span><span>${esc(site.code)}</span><span>${esc(d?.zh || '')}</span></div>
        <h1 class="rp-title" id="rd-title">${esc(name)}</h1>
        <p class="rp-lede">${site.signings.length} 笔签约 · ${site.stories.length} 篇动态。${esc(d?.market_note || '')}</p>
        <div class="kpis">
          <div class="kpi"><b>${site.items.length}</b><span>今日动态</span></div>
          <div class="kpi"><b>${rooms ? fmtNum(rooms) : '—'}</b><span>披露客房</span></div>
          <div class="kpi"><b>${site.heat}</b><span>最高热度</span></div>
          ${fx && site.iso !== 'CHN' ? `<div class="kpi"><b>${fx.cny_to_local}</b><span>¥1 = ${fx.code}</span><em>7日 ${fx.change_7d_pct > 0 ? '+' : ''}${fx.change_7d_pct}%</em></div>` : ''}
        </div>
        <div class="rp-grid"><div class="rp-main">
          ${site.signings.length ? `<div class="h-sec">签约登机牌</div>${site.signings.map((sg) => `<div class="rd-pass">${passHTML(sg, this.M, { inReader: true })}</div>`).join('')}` : ''}
          ${site.stories.map((s) => `<div class="site-story">${this.storyHead(s, 'h2')}<div style="margin-top:24px">${this.storyBody(s)}</div><button class="btn-dark" type="button" data-open="story:${s.id}">单独打开本篇 →</button></div>`).join('')}
        </div>
        <aside class="rp-side">
          <div class="side-card"><h4>城市定位</h4>${this.miniMap({ focus: [site.iso], points: [{ lon: site.lng, lat: site.lat, label: site.city }], pal: PAL.china, box: { lon0: site.lng - 8, lon1: site.lng + 8, lat0: site.lat - 6, lat1: site.lat + 6 } })}</div>
          <div class="side-card"><h4>相关市场</h4><div class="linkchips">
            <button class="lchip" type="button" data-open="country:${site.iso}"><i></i>${esc(d?.zh || site.iso)}档案</button>
            <button class="lchip" type="button" data-locate-lat="${site.lat}" data-locate-lng="${site.lng}"><i></i>⌖ 地图定位</button>
          </div></div>
        </aside></div>`,
    };
  }

  country(iso) {
    const d = this.M.destByIso.get(iso);
    if (!d) return null;
    const fx = this.M.fxByIso.get(iso);
    const stories = this.M.storiesOfCountry(iso);
    const sgs = this.M.signingsOfCountry(iso);
    const ins = this.M.insights.filter((i) => (i.countries || []).includes(iso));
    const sites = this.M.sites.filter((s) => s.iso === iso);
    const isHome = iso === 'CHN';
    let layout = '';
    if (isHome) {
      const cn = this.M.groups.filter((g) => g.camp === 'china').sort((a, b) => b.global_rooms - a.global_rooms);
      layout = `<div class="h-sec">中资集团出海版图</div><div class="tierlist">${cn.map((g) => `
        <div class="tierrow">
          <span>${esc(g.name_zh)}<small>${fmtNum(g.global_rooms)} 间 · ${g.global_properties.toLocaleString('zh-CN')} 店</small></span>
          <div class="linkchips">
            ${(g.sea_focus_countries || []).map((c) => `<button class="lchip" type="button" data-open="country:${c}"><i></i>${isoZh(c)}</button>`).join('')}
            <button class="lchip" type="button" data-open="group:${g.id}" style="--c:var(--china)"><i></i>机构档案 →</button>
          </div>
        </div>`).join('')}</div>`;
    } else {
      layout = `<div class="h-sec">档次占位 · 竞争空白</div><div class="tierlist">${this.M.tiers.map((t) => {
        const c = cellData(this.M, t.key, iso);
        return `<div class="tierrow">
          <span>${esc(t.label)}<small>${esc(t.adr_band_usd)}</small></span>
          <div class="linkchips">
            ${c.list.map((b) => `<button class="lchip" type="button" data-open="brand:${b.id}" style="--c:${CAMP[b.camp]?.color}"><i></i>${esc(b.name_zh)}</button>`).join('')}
            ${c.state === 'void' ? '<span class="void-chip">无人区</span>' : c.state === 'gap' ? '<span class="void-chip">中资空白</span>' : ''}
          </div>
        </div>`;
      }).join('')}</div>`;
    }

    return {
      title: d.zh,
      crumbs: this.crumb('战略版图', '市场档案', d.zh),
      html: `<div class="rp-kicker"><span class="tag">${isHome ? '中国母港' : '国家档案'}</span><span>${iso} · ${esc(d.hub_code)}</span><span>${esc(d.pulse_label)}</span></div>
        <h1 class="rp-title" id="rd-title">${esc(isHome ? '中国 · 大本营母港' : d.zh)}</h1>
        <p class="rp-lede">${esc(d.market_note)}</p>
        <div class="kpis">
          <div class="kpi"><b>${d.heat}</b><span>板块热度</span><em>${esc(d.pulse_label)}</em></div>
          <div class="kpi"><b>${d.stories_count}</b><span>今日报道</span></div>
          <div class="kpi"><b>${d.signings_count}</b><span>签约</span></div>
          <div class="kpi"><b>${d.new_rooms ? fmtNum(d.new_rooms) : '—'}</b><span>新增客房</span></div>
          ${fx ? `<div class="kpi"><b>${isHome ? '基准' : fx.cny_to_local}</b><span>${isHome ? '人民币' : `¥1 = ${fx.code}`}</span><em>7日 ${fx.change_7d_pct > 0 ? '+' : ''}${fx.change_7d_pct}%</em></div>` : ''}
        </div>
        <div class="rp-grid"><div class="rp-main">
          <div class="h-sec">今日动态</div>
          <div class="cards">${stories.map(storyMini).join('') || '<p class="rp-note">今日暂无报道。</p>'}</div>
          ${sgs.length ? `<div class="h-sec">签约登机牌</div>${sgs.map((sg) => `<div class="rd-pass">${passHTML(sg, this.M, { inReader: true })}</div>`).join('')}` : ''}
          ${layout}
          ${ins.length ? `<div class="h-sec">关联出海启示</div><div class="cards">${ins.map((i) => `<button class="mini-story" type="button" data-open="insight:${i.id}"><small>出海启示</small><b>${esc(i.title)}</b><p>${esc(i.thesis)}</p></button>`).join('')}</div>` : ''}
        </div>
        <aside class="rp-side">
          <div class="side-card"><h4>版图定位</h4>${this.miniMap({ focus: [iso], points: sites.map((s) => ({ lon: s.lng, lat: s.lat, label: s.hq ? '深圳总部' : s.city })), pal: isHome ? PAL.china : PAL.ion, box: COUNTRY_BOX[iso] || ATLAS_BOX })}</div>
          <div class="side-card"><h4>头部玩家</h4><div class="linkchips">${(d.top_groups || []).map((n) => { const g = this.M.groups.find((x) => n.includes(x.name_zh.slice(0, 2))); return g ? this.groupChip(g.id) : `<span class="lchip static"><i></i>${esc(n)}</span>`; }).join('')}</div></div>
        </aside></div>`,
    };
  }

  group(id) {
    const g = this.M.groupById.get(id);
    if (!g) return null;
    const jj = this.M.groupById.get('jinjiang');
    const brands = this.M.brands.filter((b) => b.group_id === id);
    const stories = this.M.storiesOfGroup(id);
    const sgs = this.M.signingsOfGroup(id);
    const c = CAMP[g.camp]?.color;
    const cmp = (label, k, fmt) => {
      const mx = Math.max(g[k] || 0, jj[k] || 0, 1);
      return `<div class="cmp-row"><span>${label}</span><div>
        <div class="bar" style="--c:${c}"><i style="width:${((g[k] || 0) / mx) * 100}%"></i></div>
        ${g.id !== 'jinjiang' ? `<div class="bar ref" style="--c:var(--china)"><i style="width:${((jj[k] || 0) / mx) * 100}%"></i></div>` : ''}
      </div><b>${fmt(g[k] || 0)}</b></div>`;
    };

    return {
      title: g.name_zh,
      crumbs: this.crumb('头部规模', CAMP[g.camp]?.label, g.name_zh),
      html: `<div class="rp-kicker"><span class="tag acc" style="--acc:${c}">${esc(CAMP[g.camp]?.label)}</span><span>${esc(g.ticker || '')}</span><span>总部 ${esc(g.hq_country)}</span></div>
        <h1 class="rp-title" id="rd-title">${esc(g.name_zh)} <span class="rp-en">${esc(g.name_en)}</span></h1>
        <p class="rp-lede" style="--acc:${c}">${esc(g.sea_presence)}</p>
        <div class="kpis">
          <div class="kpi"><b>${g.global_properties.toLocaleString('zh-CN')}</b><span>全球门店</span><em>#${this.M.ranks.global_properties(g.id)} / ${this.M.groups.length}</em></div>
          <div class="kpi"><b>${fmtNum(g.global_rooms)}</b><span>全球客房</span><em>#${this.M.ranks.global_rooms(g.id)}</em></div>
          <div class="kpi"><b>${fmtNum(g.pipeline_rooms)}</b><span>储备客房</span><em>#${this.M.ranks.pipeline_rooms(g.id)}</em></div>
          <div class="kpi"><b>${g.pipeline_ratio_pct}%</b><span>储备率</span><em>#${this.M.ranks.pipeline_ratio_pct(g.id)}</em></div>
          <div class="kpi"><b>${g.brand_count}</b><span>品牌数</span><em>本库 ${brands.length} 主力</em></div>
        </div>
        <div class="rp-grid"><div class="rp-main">
          <section class="rp-sec"><div class="rp-num">01 · EXPANSION MODEL</div><h2>扩张模式</h2><p>${esc(g.expansion_model)}</p></section>
          <section class="rp-sec"><div class="rp-num">02 · VS JINJIANG</div><h2>${g.id === 'jinjiang' ? '本集团体量' : '与锦江国际同框对比'}</h2>
            ${g.id !== 'jinjiang' ? `<p class="rp-sub">上条 = ${esc(g.name_zh)} · 下条（朱砂） = 锦江国际</p>` : ''}
            <div class="cmp">${cmp('门店', 'global_properties', (v) => v.toLocaleString('zh-CN'))}${cmp('客房', 'global_rooms', fmtNum)}${cmp('储备客房', 'pipeline_rooms', fmtNum)}${cmp('储备率', 'pipeline_ratio_pct', (v) => `${v}%`)}${cmp('品牌数', 'brand_count', (v) => v)}</div>
          </section>
          <section class="rp-sec"><div class="rp-num">03 · BRAND LADDER</div><h2>主力品牌梯队</h2>
            <div class="tierlist">${this.M.tiers.map((t) => { const bs = brands.filter((b) => b.tier === t.key); return bs.length ? `<div class="tierrow"><span>${esc(t.label)}<small>${esc(t.adr_band_usd)}</small></span><div class="linkchips">${bs.map((b) => `<button class="lchip" type="button" data-open="brand:${b.id}" style="--c:${c}"><i></i>${esc(b.name_zh)}</button>`).join('')}</div></div>` : ''; }).join('') || '<p class="rp-note">本库暂未收录该集团主力品牌。</p>'}</div>
          </section>
          ${sgs.length ? `<div class="h-sec">今日签约</div>${sgs.map((sg) => `<div class="rd-pass">${passHTML(sg, this.M, { inReader: true })}</div>`).join('')}` : ''}
          ${stories.length ? `<div class="h-sec">相关报道</div><div class="cards">${stories.map(storyMini).join('')}</div>` : ''}
        </div>
        <aside class="rp-side">
          <div class="side-card">
            <h4>东南亚重点版图</h4>
            ${this.miniMap({ focus: g.sea_focus_countries || [], pal: PAL[g.camp] ?? PAL.ion, box: { lon0: 94, lon1: 127, lat0: -10, lat1: 23 } })}
            <div class="linkchips" style="margin-top:10px">${(g.sea_focus_countries || []).map((i) => (SEA.includes(i) ? `<button class="lchip" type="button" data-open="country:${i}"><i></i>${isoZh(i)}</button>` : `<span class="lchip static"><i></i>${isoZh(i)}</span>`)).join('')}</div>
            <button class="btn-dark" style="margin-top:12px;width:100%;justify-content:center" type="button" data-light="${g.id}">⌖ 在战略版图点亮</button>
          </div>
          <div class="side-card"><h4>数据口径</h4><p class="rp-side-note">${esc(g.as_of)} · ${esc(g.source)}</p></div>
        </aside></div>`,
    };
  }

  brand(id) {
    const b = this.M.brandById.get(id);
    if (!b) return null;
    const t = this.M.tierByKey.get(b.tier);
    const g = this.M.groupById.get(b.group_id);
    const c = CAMP[b.camp]?.color;
    const siblings = this.M.brands.filter((x) => x.group_id === b.group_id && x.id !== b.id);
    const missing = SEA.filter((i) => !(b.sea_countries || []).includes(i));
    const stories = this.M.stories.filter((s) => (s.brands || []).some((n) => matchBrand(this.M, n) === b));

    return {
      title: b.name_zh,
      crumbs: this.crumb('品牌空白', t?.label || '', b.name_zh),
      html: `<div class="rp-kicker"><span class="tag acc" style="--acc:${c}">${esc(CAMP[b.camp]?.label)}</span><span>${esc(b.name_en)}</span><span>${esc(b.tier_label)}</span></div>
        <h1 class="rp-title" id="rd-title">${esc(b.name_zh)}</h1>
        <p class="rp-lede" style="--acc:${c}">${esc(b.positioning)}。${esc(b.sea_note || '')}</p>
        <div class="kpis">
          <div class="kpi"><b>${esc(t?.label || b.tier_label)}</b><span>档次</span><em>${esc(t?.adr_band_usd || '')}</em></div>
          <div class="kpi"><b>${(b.sea_countries || []).length}</b><span>已落地国家</span></div>
          <div class="kpi"><b>${missing.length}</b><span>尚未进入</span></div>
          <div class="kpi"><b>${esc(g?.name_zh || b.group_name)}</b><span>所属集团</span></div>
        </div>
        <div class="rp-grid"><div class="rp-main">
          <section class="rp-sec"><div class="rp-num">01 · HEAD-TO-HEAD</div><h2>同档次对手</h2>
            <div class="tierlist">${(b.sea_countries || []).filter((i) => SEA.includes(i)).map((iso) => { const cd = cellData(this.M, b.tier, iso); const rivals = cd.list.filter((x) => x.id !== b.id); return `<div class="tierrow"><span>${isoZh(iso)}<small>${rivals.length} 对手</small></span><div class="linkchips">${rivals.map((x) => `<button class="lchip" type="button" data-open="brand:${x.id}" style="--c:${CAMP[x.camp]?.color}"><i></i>${esc(x.name_zh)}</button>`).join('') || '<span class="void-chip">独家占位</span>'}</div></div>`; }).join('')}</div>
          </section>
          <section class="rp-sec"><div class="rp-num">02 · WHITE SPACE</div><h2>尚未进入的市场</h2>
            <div class="tierlist">${missing.map((iso) => { const cd = cellData(this.M, b.tier, iso); return `<div class="tierrow"><span>${isoZh(iso)}<small>在位 ${cd.list.length}</small></span><div class="linkchips">${cd.list.map((x) => `<button class="lchip" type="button" data-open="brand:${x.id}" style="--c:${CAMP[x.camp]?.color}"><i></i>${esc(x.name_zh)}</button>`).join('') || '<span class="void-chip">无人区</span>'}</div></div>`; }).join('') || '<p class="rp-note">已覆盖东南亚六国。</p>'}</div>
          </section>
          ${siblings.length ? `<section class="rp-sec"><div class="rp-num">03 · FAMILY</div><h2>同集团品牌</h2><div class="linkchips">${siblings.map((x) => `<button class="lchip" type="button" data-open="brand:${x.id}" style="--c:${c}"><i></i>${esc(x.name_zh)} · ${esc(x.tier_label)}</button>`).join('')}</div></section>` : ''}
          ${stories.length ? `<div class="h-sec">相关报道</div><div class="cards">${stories.map(storyMini).join('')}</div>` : ''}
        </div>
        <aside class="rp-side">
          <div class="side-card"><h4>东南亚落地版图</h4>${this.miniMap({ focus: b.sea_countries || [], pal: PAL[b.camp] ?? PAL.ion, box: { lon0: 94, lon1: 127, lat0: -10, lat1: 23 } })}</div>
          ${g ? `<div class="side-card"><h4>所属集团</h4><div class="linkchips">${this.groupChip(g.id)}</div><p class="rp-side-note" style="margin-top:10px">${esc(g.expansion_model)}</p></div>` : ''}
        </aside></div>`,
    };
  }

  factor(key) {
    const f = this.M.factorByKey.get(key);
    if (!f) return null;
    const sg = SIGNAL[f.signal] || SIGNAL.mixed;
    const stories = (f.story_ids || []).map((id) => this.M.storyById.get(id)).filter(Boolean);
    const macro = this.M.macro;
    return {
      title: f.label,
      crumbs: this.crumb('经营晴雨', f.label),
      html: `<div class="rp-kicker"><span class="tag acc" style="--acc:${sg.color}">${sg.label} · ${esc(f.signal_label)}</span><span>OPERATING FACTOR</span></div>
        <h1 class="rp-title" id="rd-title">${esc(f.label)}</h1>
        <p class="rp-lede" style="--acc:${sg.color}">${esc(f.summary)}</p>
        ${key === 'cost_fx' ? `<div class="kpis">${(macro.fx || []).filter((x) => x.code !== 'CNY').map((x) => `<div class="kpi"><b>${x.cny_to_local}</b><span>¥1 = ${x.code}</span><em>7日 ${x.change_7d_pct > 0 ? '+' : ''}${x.change_7d_pct}%</em></div>`).join('')}${(macro.commodities || []).map((c) => `<div class="kpi"><b>${c.price}</b><span>${esc(c.name)} ${esc(c.unit)}</span><em>${esc(c.note)}</em></div>`).join('')}</div>` : ''}
        ${stories.map((s) => `<div class="site-story">${this.storyHead(s, 'h2')}<div style="margin-top:24px">${this.storyBody(s)}</div><button class="btn-dark" type="button" data-open="story:${s.id}">单独打开本篇 →</button></div>`).join('')}`,
    };
  }

  insight(id) {
    const ins = this.M.insightById.get(id);
    if (!ins) return null;
    const stories = (ins.anchored_story_ids || []).map((x) => this.M.storyById.get(x)).filter(Boolean);
    const n = this.M.insights.indexOf(ins) + 1;
    const copyText = `【旅界雷达 · 出海启示 0${n}】${ins.title}\n\n${ins.thesis}\n\n【中国总部怎么做】${ins.action_for_china}\n\n【风险盯防】${ins.risk_watch}`;
    return {
      title: ins.title,
      crumbs: this.crumb('深度动态', '出海启示', `0${n}`),
      copyText,
      html: `<div class="rp-kicker"><span class="tag acc">出海启示 0${n}</span><span>${(ins.countries || []).map(isoZh).join(' · ')}</span></div>
        <h1 class="rp-title" id="rd-title">${esc(ins.title)}</h1>
        <p class="rp-lede">${esc(ins.thesis)}</p>
        <div class="rp-grid"><div class="rp-main">
          <section class="rp-sec playbook"><div class="rp-num">01 · ACTION FOR CHINA HQ</div><h2>中国总部怎么做</h2><p>${esc(ins.action_for_china)}</p></section>
          <section class="rp-sec redline"><div class="rp-num">02 · RISK WATCH</div><h2>风险盯防</h2><p>${esc(ins.risk_watch)}</p></section>
          <div class="h-sec">锚定报道 · ${stories.length} 篇</div>
          <div class="cards">${stories.map(storyMini).join('')}</div>
        </div>
        <aside class="rp-side">
          <div class="side-card"><h4>涉及市场</h4>${this.miniMap({ focus: ins.countries || [], pal: PAL.china, box: ATLAS_BOX })}<div class="linkchips" style="margin-top:10px">${(ins.countries || []).map((i) => `<button class="lchip" type="button" data-open="country:${i}"><i></i>${isoZh(i)}</button>`).join('')}</div></div>
          <div class="side-card"><h4>其他启示</h4><div class="linkchips">${this.M.insights.filter((x) => x !== ins).map((x) => `<button class="lchip" type="button" data-open="insight:${x.id}"><i></i>${esc(x.title.slice(0, 16))}…</button>`).join('')}</div></div>
        </aside></div>`,
    };
  }
}

function storyMini(s) {
  return `<button class="mini-story" type="button" data-open="story:${s.id}">
    <small>${esc(s.category_label)} · ${esc(s.country_zh)}${s.deep_analysis ? ' · 深读' : ''}</small>
    <b>${esc(s.title)}</b>
    <p>${esc(s.summary)}</p>
  </button>`;
}
