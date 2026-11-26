// Folio 深度研报阅读台：右滑精装稿纸抽屉（桌面）/ 全屏底部阅读页（手机）
// 支持：深度研报（4 模块）、快讯事实卡、签约登机牌、品牌档案、集团档案；ESC 关闭、关联原地切换

import { starButton } from './components/boarding-pass.js';
import {
  brandById, brandNews, brandsOfGroup, campLabel, groupById, iataZh, newsForGroup, relatedForStory,
  signingById, signingForStory, state, storyById, tierByKey,
} from './store.js';
import { COUNTRY_SHORT, SIX, campDot, esc, fmtNum, fmtWan, icon, safeUrl } from './util.js';

const els = {};
let lastFocus = null;
let stack = [];

function tierLabel(key, fallback = '') {
  return tierByKey(key)?.label || fallback || '—';
}

function chip(text, cls = '') { return text ? `<span class="chip ${cls}">${esc(text)}</span>` : ''; }

function section(no, title, body, cls = '') {
  return `<section class="fo-sec ${cls}"><h3 class="fo-h"><span class="fo-no mono">${no}</span>${esc(title)}</h3>${body}</section>`;
}

function glance(cells) {
  return `<dl class="fo-glance">${cells.filter(Boolean).map(([k, v, mono]) => `<div><dt>${esc(k)}</dt><dd${mono ? ' class="mono"' : ''}>${esc(v || '—')}</dd></div>`).join('')}</dl>`;
}

function tierBadge(t) {
  const cls = String(t || '').toUpperCase() === 'T1' ? 't1' : 't2';
  return `<span class="tier-badge ${cls}">${esc(t || '—')}</span>`;
}

function storyRow(s) {
  return `<li><button type="button" class="fo-rel" data-open-story="${esc(s.id)}">
    <span class="fo-rel-k mono">${esc(s.iata_code || s.country_iso)}</span>
    <span class="fo-rel-t">${esc(s.title)}</span>
    <span class="fo-rel-m">${s.deep_analysis ? '深读' : '快讯'}</span></button></li>`;
}
function signingRow(g) {
  return `<li><button type="button" class="fo-rel" data-open-signing="${esc(g.id)}">
    <span class="fo-rel-k mono">${esc(g.origin_code || '')}→${esc(g.iata_code || '')}</span>
    <span class="fo-rel-t">${campDot(g.group_camp)}${esc(g.group_name)} · ${esc(g.brand)}</span>
    <span class="fo-rel-m">${esc(g.rooms_text || '')}</span></button></li>`;
}

function relatedBlock(stories, signings, emptyText = '当日数据中暂无同国家或同集团的其他动态') {
  if (!stories.length && !signings.length) return `<p class="fo-muted">${esc(emptyText)}</p>`;
  return `<div class="fo-rel-wrap">
    ${stories.length ? `<p class="fo-sub">相关报道</p><ul class="fo-rel-list">${stories.map(storyRow).join('')}</ul>` : ''}
    ${signings.length ? `<p class="fo-sub">相关签约</p><ul class="fo-rel-list">${signings.map(signingRow).join('')}</ul>` : ''}
  </div>`;
}

function miniPass(sg) {
  if (!sg) return '';
  return `<button type="button" class="fo-pass camp-${esc(sg.group_camp)}" data-open-signing="${esc(sg.id)}" title="本笔签约登机牌">
    <span class="fo-pass-route mono">${esc(sg.origin_code || '')}<i>──✈──</i><b>${esc(sg.iata_code || '')}</b></span>
    <span class="fo-pass-txt">${esc(sg.group_name)} · ${esc(sg.deal_model_label || '')} · ${esc(sg.rooms_text || '未披露')}</span>
  </button>`;
}

// ---------- 工具条 ----------
function toolbar({ chips = '', clipKey = null, copyKey = null }) {
  const back = stack.length > 1 ? `<button type="button" class="fo-tbtn" data-folio-back aria-label="返回上一篇">${icon('arrow', 15, 'flip')}<span>返回</span></button>` : '';
  return `${back}<div class="fo-chips">${chips}</div><div class="fo-tools">
    ${clipKey ? starButton(clipKey).replace('class="star-btn', 'class="star-btn fo-tbtn has-label').replace('</button>', '<span>收藏到剪报</span></button>') : ''}
    ${copyKey ? `<button type="button" class="fo-tbtn has-label" data-copy="${esc(copyKey)}">${icon('copy', 15)}<span>复制简报</span></button>` : ''}
    <button type="button" class="fo-tbtn fo-close" data-close-folio aria-label="关闭阅读台（ESC）" title="关闭（ESC）">${icon('close', 17)}</button>
  </div>`;
}

// ---------- 报道 ----------
function renderStory(story, viaSigning) {
  const d = story.deep_analysis;
  const sg = viaSigning || signingForStory(story.id);
  const rel = relatedForStory(story);
  const minutes = d?.read_minutes ? `${d.read_minutes} 分钟深读` : '1 分钟快讯';
  const chips = `${chip(story.category_label || '', 'chip-cat')}${story.iata_code ? chip(story.iata_code, 'chip-iata mono') : ''}${chip(minutes, d ? 'chip-deep' : '')}`;
  const bar = toolbar({ chips, clipKey: `story:${story.id}`, copyKey: `story:${story.id}` });

  const glanceCells = [
    ['集团', (story.group_names || []).join(' / ') || (sg ? sg.group_name : '行业综述')],
    ['品牌', (story.brands || []).join(' / ') || (sg ? sg.brand : '—')],
    ['档次', tierLabel(story.tier, sg?.tier_label)],
    ['业主 / 合作方', sg?.partner || '—'],
    ['客房规模', sg?.rooms_text || '—'],
    ['首次收录', `${story.first_seen_date || '—'} · 持续 ${story.day_span || 1} 天`, true],
  ];

  const facts = (story.key_facts || []).map((f) => `<li><span>${esc(f)}</span></li>`).join('');
  const head = `
    <header class="fo-head">
      <p class="fo-eyebrow">${esc(story.country_zh || '')}${story.city ? ' · ' + esc(story.city) : ''}<span class="mono"> · 重要度 ${esc(story.importance ?? '—')} · 热度 ${esc(story.heat ?? '—')}</span></p>
      <h2 class="fo-title" id="folio-title">${esc(story.title)}</h2>
      ${miniPass(sg)}
      ${glance(glanceCells)}
    </header>`;

  const srcList = (story.sources || []).map((s) => `<li>${tierBadge(s.tier)}<div><b>${esc(s.name)}</b><a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.title || s.url)} ${icon('external', 13)}</a></div></li>`).join('');

  let body;
  if (d) {
    const evid = (d.evidence_points || []).map((e) => `<li>${tierBadge(e.tier)}<div><p>${esc(e.claim)}</p><small>出处：${esc(e.source_name)}</small></div></li>`).join('');
    body = [
      section('01', '核心导读与已核验事实', `
        <blockquote class="fo-lede">${esc(d.lede)}</blockquote>
        <p class="fo-p">${esc(story.summary)}</p>
        ${facts ? `<p class="fo-sub">已核验事实</p><ol class="fo-facts">${facts}</ol>` : ''}`),
      section('02', '深度商业与竞争拆解', `
        <div class="fo-split">
          <article class="fo-pane"><h4>交易与商业结构拆解</h4><p>${esc(d.deal_structure)}</p></article>
          <article class="fo-pane"><h4>当地竞品格局传导</h4><p>${esc(d.competitive_impact)}</p></article>
        </div>`),
      section('03', '中国酒管出海打法与风险红线', `
        <div class="fo-duo">
          <article class="fo-card is-play"><h4>可执行打法</h4><p>${esc(d.china_playbook)}</p></article>
          <article class="fo-card is-risk"><h4>风险红线</h4><p>${esc(d.risk_redlines)}</p></article>
        </div>`),
      section('04', '一手信源溯源核验', `
        <p class="fo-note">以下「事实」均可在原文核验；01 导读与 02–03 拆解为编辑部基于事实的研判。</p>
        ${evid ? `<p class="fo-sub">关键事实 ↔ 信源</p><ul class="fo-evid">${evid}</ul>` : ''}
        <p class="fo-sub">原文外链</p><ul class="fo-src">${srcList || '<li class="fo-muted">暂无外链</li>'}</ul>`),
      section('05', '关联脉络', relatedBlock(rel.stories, rel.signings)),
    ].join('');
  } else {
    body = [
      section('01', '事实卡', `<p class="fo-p">${esc(story.summary)}</p>${facts ? `<ol class="fo-facts">${facts}</ol>` : ''}`),
      story.outbound_angle ? section('02', '出海角度', `<div class="fo-card is-play solo"><p>${esc(story.outbound_angle)}</p></div>`) : '',
      section(story.outbound_angle ? '03' : '02', '信源', `<ul class="fo-src">${srcList || '<li class="fo-muted">暂无外链</li>'}</ul>`),
      section(story.outbound_angle ? '04' : '03', '关联脉络', relatedBlock(rel.stories, rel.signings)),
    ].join('');
  }
  return { bar, body: `${head}${body}${footNote()}` };
}

function footNote() {
  return `<p class="fo-colophon">旅界雷达 · ${esc(state.edition?.edition || '')} 版 · 仅供行业研究参考，投资决策请以原始披露为准</p>`;
}

// ---------- 无报道的签约 ----------
function renderSigning(sg) {
  const chips = `${chip('签约登机牌', 'chip-cat')}${chip(sg.iata_code, 'chip-iata mono')}`;
  const bar = toolbar({ chips, clipKey: `signing:${sg.id}`, copyKey: `signing:${sg.id}` });
  const body = `
    <header class="fo-head">
      <p class="fo-eyebrow">${esc(sg.country_zh)} · ${esc(sg.city)}</p>
      <h2 class="fo-title" id="folio-title">${esc(sg.group_name)} · ${esc(sg.brand)}</h2>
      ${glance([['合作模式', sg.deal_model_label], ['档次', sg.tier_label], ['业主 / 合作方', sg.partner], ['客房规模', sg.rooms_text], ['预计开业', sg.expected_open, true], ['收录日期', sg.date, true]])}
    </header>
    ${section('01', '项目要点', `<p class="fo-p">${esc(sg.summary)}</p>`)}
    ${section('02', '信源', `<ul class="fo-src"><li>${tierBadge('T1')}<div><b>${esc(sg.source_name)}</b><a href="${esc(safeUrl(sg.source_url))}" target="_blank" rel="noopener noreferrer">查看原文 ${icon('external', 13)}</a></div></li></ul>`)}
    ${footNote()}`;
  return { bar, body };
}

// ---------- 品牌档案 ----------
function sixDots(list) {
  const set = new Set(list || []);
  const extra = (list || []).filter((c) => !SIX.includes(c));
  return `<div class="six-dots">${SIX.map((c) => `<span class="${set.has(c) ? 'on' : ''}" title="${COUNTRY_SHORT[c]}"><i></i>${COUNTRY_SHORT[c]}</span>`).join('')}${extra.length ? `<span class="on extra"><i></i>+${extra.map((c) => COUNTRY_SHORT[c] || c).join('/')}</span>` : ''}</div>`;
}

function renderBrand(b) {
  const g = groupById(b.group_id);
  const t = tierByKey(b.tier);
  const news = brandNews(b);
  const siblings = brandsOfGroup(b.group_id).filter((x) => x.id !== b.id);
  const chips = `${chip('品牌档案', 'chip-cat')}${chip(b.tier_label, `chip-tier tier-${b.tier}`)}${chip(campLabel(b.camp))}`;
  const bar = toolbar({ chips });
  const body = `
    <header class="fo-head fo-keycard tier-${esc(b.tier)}">
      <p class="fo-eyebrow">${campDot(b.camp)}${esc(b.group_name)} · ${esc(t?.adr_band_usd || '')}</p>
      <h2 class="fo-title" id="folio-title">${esc(b.name_zh)}</h2>
      <p class="fo-en">${esc(b.name_en)}</p>
    </header>
    ${section('01', '品牌定位', `<p class="fo-p">${esc(b.positioning)}</p><p class="fo-p fo-muted2">${esc(b.sea_note || '')}</p>`)}
    ${section('02', '东南亚布局', sixDots(b.sea_countries))}
    ${section('03', '所属集团', g ? `<button type="button" class="fo-groupcard" data-open-group="${esc(g.id)}">
      <span>${campDot(g.camp)}<b>${esc(g.name_zh)}</b> <em>${esc(g.name_en)}</em></span>
      <span class="mono">${fmtWan(g.global_rooms)} 间 · ${fmtNum(g.global_properties)} 家 · 管线 ${esc(g.pipeline_ratio_pct)}%</span>
      <span class="fo-link">集团档案 ${icon('arrow', 13)}</span></button>` : '<p class="fo-muted">—</p>')}
    ${section('04', '今日相关新闻与签约', relatedBlock(news.stories, news.signings, '今日版次中暂无该品牌直接相关的报道或签约'))}
    ${siblings.length ? section('05', '同集团主力品牌', `<div class="chip-row">${siblings.map((x) => `<button type="button" class="chip chip-btn tier-dot tier-${esc(x.tier)}" data-open-brand="${esc(x.id)}">${esc(x.name_zh)}<small>${esc(x.tier_label)}</small></button>`).join('')}</div>`) : ''}
    ${footNote()}`;
  return { bar, body };
}

// ---------- 集团档案 ----------
function renderGroup(g) {
  const news = newsForGroup(g.id);
  const brands = brandsOfGroup(g.id);
  const chips = `${chip('集团档案', 'chip-cat')}${chip(campLabel(g.camp))}${chip(g.ticker, 'mono')}`;
  const bar = toolbar({ chips });
  const kpi = [
    ['全球客房', `${fmtWan(g.global_rooms)}间`], ['在营门店', `${fmtNum(g.global_properties)}家`],
    ['在建客房', `${fmtWan(g.pipeline_rooms)}间`], ['管线占比', `${g.pipeline_ratio_pct}%`], ['品牌数', `${g.brand_count}个`],
  ];
  const body = `
    <header class="fo-head">
      <p class="fo-eyebrow">${campDot(g.camp)}${esc(campLabel(g.camp))} · 总部 ${esc(g.hq_country)}</p>
      <h2 class="fo-title" id="folio-title">${esc(g.name_zh)}</h2>
      <p class="fo-en">${esc(g.name_en)}</p>
      <dl class="fo-kpi">${kpi.map(([k, v]) => `<div><dt>${k}</dt><dd class="mono">${esc(v)}</dd></div>`).join('')}</dl>
      <button type="button" class="btn btn-ghost" data-pk-load="${esc(g.id)}">${icon('bubbles', 15)}载入双集团 PK 对比器</button>
    </header>
    ${section('01', '东南亚布局', `<p class="fo-p">${esc(g.sea_presence)}</p>${sixDots(g.sea_focus_countries)}`)}
    ${section('02', '核心扩张模式', `<p class="fo-p">${esc(g.expansion_model)}</p>`)}
    ${section('03', '旗下主力品牌', brands.length ? `<div class="chip-row">${brands.map((x) => `<button type="button" class="chip chip-btn tier-dot tier-${esc(x.tier)}" data-open-brand="${esc(x.id)}">${esc(x.name_zh)}<small>${esc(x.tier_label)}</small></button>`).join('')}</div>` : '<p class="fo-muted">品牌矩阵暂未收录</p>')}
    ${section('04', '今日相关动态', relatedBlock(news.stories, news.signings, '今日版次中暂无该集团直接动态'))}
    <p class="fo-colophon">数据期次：${esc(g.as_of)} · 出处：${esc(g.source)}</p>`;
  return { bar, body };
}

// ---------- 开合 ----------
function paint({ bar, body }) {
  els.bar.innerHTML = bar;
  els.body.innerHTML = body;
  els.body.scrollTop = 0;
}

function show() {
  if (!els.root.hidden && els.root.classList.contains('is-open')) return;
  lastFocus = document.activeElement;
  els.root.hidden = false;
  els.scrim.hidden = false;
  document.body.classList.add('no-scroll');
  requestAnimationFrame(() => {
    els.root.classList.add('is-open');
    els.scrim.classList.add('is-on');
    const btn = els.bar.querySelector('[data-close-folio]');
    if (btn) btn.focus({ preventScroll: true });
  });
}

function close() {
  if (els.root.hidden) return;
  els.root.classList.remove('is-open');
  els.scrim.classList.remove('is-on');
  stack = [];
  setTimeout(() => {
    els.root.hidden = true;
    els.scrim.hidden = true;
    if (!document.querySelector('.clips.is-open')) document.body.classList.remove('no-scroll');
  }, 280);
  if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
}

function open(entry, push = true) {
  let view = null;
  if (entry.type === 'story') {
    const s = storyById(entry.id);
    if (s) view = renderStory(s, entry.signing ? signingById(entry.signing) : null);
  } else if (entry.type === 'signing') {
    const sg = signingById(entry.id);
    if (sg) {
      const s = sg.story_id ? storyById(sg.story_id) : null;
      view = s ? renderStory(s, sg) : renderSigning(sg);
    }
  } else if (entry.type === 'brand') {
    const b = brandById(entry.id);
    if (b) view = renderBrand(b);
  } else if (entry.type === 'group') {
    const g = groupById(entry.id);
    if (g) view = renderGroup(g);
  }
  if (!view) return false;
  if (push) {
    const top = stack[stack.length - 1];
    if (!top || top.type !== entry.type || top.id !== entry.id) stack.push(entry);
    if (stack.length > 12) stack.shift();
  }
  if (push && stack.length > 1) view = { ...view, bar: rebuildBar(view.bar) };
  paint(view);
  show();
  return true;
}

function rebuildBar(bar) {
  if (bar.includes('data-folio-back')) return bar;
  return `<button type="button" class="fo-tbtn" data-folio-back aria-label="返回上一篇">${icon('arrow', 15, 'flip')}<span>返回</span></button>${bar}`;
}

function back() {
  if (stack.length < 2) return;
  stack.pop();
  const prev = stack[stack.length - 1];
  open(prev, false);
  if (stack.length > 1) els.bar.innerHTML = rebuildBar(els.bar.innerHTML);
}

function trapFocus(e) {
  if (e.key !== 'Tab' || els.root.hidden) return;
  const f = [...els.root.querySelectorAll('button, a[href], [tabindex="0"]')].filter((x) => x.offsetParent !== null);
  if (!f.length) return;
  const first = f[0];
  const last = f[f.length - 1];
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
}

export function createFolio() {
  els.root = document.getElementById('folio');
  els.scrim = document.getElementById('folio-scrim');
  els.bar = document.getElementById('folio-bar');
  els.body = document.getElementById('folio-body');
  els.scrim.addEventListener('click', close);
  els.root.addEventListener('click', (e) => {
    if (e.target.closest('[data-close-folio]')) close();
    else if (e.target.closest('[data-folio-back]')) back();
  });
  els.root.addEventListener('keydown', trapFocus);
  return {
    openStory: (id) => open({ type: 'story', id }),
    openSigning: (id) => open({ type: 'signing', id }),
    openBrand: (id) => open({ type: 'brand', id }),
    openGroup: (id) => open({ type: 'group', id }),
    close,
    isOpen: () => !els.root.hidden,
    iataZh,
  };
}
