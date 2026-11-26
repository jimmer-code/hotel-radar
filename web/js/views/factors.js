// 视图 3 · 经营晴雨盘：赴东南亚汇率与航油成本换算条 + 6 大经营因子半圆情绪仪表

import { state, storyById } from '../store.js';
import { SIGNAL_TONE, emptyState, esc, fmtPct, icon, trendTone } from '../util.js';

const ORDER = ['THB', 'SGD', 'MYR', 'IDR', 'VND', 'PHP', 'CNY'];
const SYMBOL = { THB: '฿', SGD: 'S$', MYR: 'RM', IDR: 'Rp', VND: '₫', PHP: '₱', CNY: '¥' };
const QUICK = [500, 1000, 5000];
const GAUGE_VAL = { positive: 0.82, mixed: 0.5, neutral: 0.5, negative: 0.18 };
const FACTOR_ICON = { visa_demand: 'ticket', aviation: 'plane', revpar_pricing: 'bubbles', cost_fx: 'gauge', policy_labor: 'desk', channel_tech: 'link' };

let amount = 1000;
let root = null;

function fmtLocal(v) {
  if (!Number.isFinite(v)) return '—';
  if (v >= 10000) return Math.round(v).toLocaleString('zh-CN');
  return v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function impact(fx) {
  const t = trendTone(fx.change_7d_pct, 0.3);
  if (fx.code === 'CNY') return { tone: 'neu', text: '人民币计价基准' };
  if (t === 'down') return { tone: 'pos', text: `本币走弱，赴${fx.country_zh}成本下降` };
  if (t === 'up') return { tone: 'neg', text: `本币走强，赴${fx.country_zh}成本上升` };
  return { tone: 'neu', text: '汇率基本持平，成本中性' };
}

function fxCard(fx) {
  const im = impact(fx);
  const ct = trendTone(fx.change_7d_pct);
  const isBase = fx.code === 'CNY';
  const local = amount * Number(fx.cny_to_local);
  return `<article class="fx card${isBase ? ' is-base' : ''}" title="${esc(fx.note || '')}">
    <header><b class="mono">${esc(fx.code)}</b><span>${esc(fx.name)} · ${esc(fx.country_zh)}</span></header>
    <p class="fx-amt"><small>${esc(SYMBOL[fx.code] || '')}</small><b class="mono" data-fx-out="${esc(fx.code)}">${isBase ? fmtLocal(amount) : fmtLocal(local)}</b></p>
    <dl class="fx-kv">
      <div><dt>1 USD</dt><dd class="mono">${esc(Number(fx.usd_rate).toLocaleString('zh-CN', { maximumFractionDigits: 4 }))}</dd></div>
      <div><dt>近 7 日</dt><dd class="mono fx-chg ${ct}">${esc(fmtPct(fx.change_7d_pct))}</dd></div>
    </dl>
    <p class="fx-hint tone-${im.tone}">${esc(im.text)}</p>
  </article>`;
}

function oilCard(c) {
  const t = trendTone(c.change_pct);
  const hint = t === 'up' ? { tone: 'neg', text: '油价上行，燃油附加费与机票价格承压' }
    : t === 'down' ? { tone: 'pos', text: '油价回落，利于航司加密运力' } : { tone: 'neu', text: '油价平稳，航油成本中性' };
  return `<article class="fx card is-oil" title="${esc(c.note || '')}">
    <header><b class="mono">${esc(c.code)}</b><span>${esc(c.name)}</span></header>
    <p class="fx-amt"><small>$</small><b class="mono">${esc(c.price)}</b><em>${esc(c.unit)}</em></p>
    <dl class="fx-kv"><div><dt>日变动</dt><dd class="mono fx-chg ${t}">${esc(fmtPct(c.change_pct))}</dd></div><div><dt>用途</dt><dd>航油成本参考</dd></div></dl>
    <p class="fx-hint tone-${hint.tone}">${esc(hint.text)}</p>
  </article>`;
}

function arcPath(f, r = 50, cx = 60, cy = 60) {
  const a = Math.PI * (1 - f);
  const x = cx + r * Math.cos(a);
  const y = cy - r * Math.sin(a);
  return `M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${x.toFixed(2)} ${y.toFixed(2)}`;
}

function gauge(signal) {
  const f = GAUGE_VAL[signal] ?? 0.5;
  const a = Math.PI * (1 - f);
  const nx = 60 + 38 * Math.cos(a);
  const ny = 60 - 38 * Math.sin(a);
  const tone = SIGNAL_TONE[signal] || 'neu';
  return `<svg class="gauge tone-${tone}" viewBox="0 0 120 74" role="img" aria-label="情绪仪表">
    <path class="g-track" d="${arcPath(1)}"/>
    ${[0.25, 0.5, 0.75].map((t) => { const aa = Math.PI * (1 - t); return `<line class="g-tick" x1="${(60 + 44 * Math.cos(aa)).toFixed(1)}" y1="${(60 - 44 * Math.sin(aa)).toFixed(1)}" x2="${(60 + 56 * Math.cos(aa)).toFixed(1)}" y2="${(60 - 56 * Math.sin(aa)).toFixed(1)}"/>`; }).join('')}
    <path class="g-val" d="${arcPath(f)}"/>
    <line class="g-needle" x1="60" y1="60" x2="${nx.toFixed(2)}" y2="${ny.toFixed(2)}"/>
    <circle class="g-hub" cx="60" cy="60" r="4"/>
    <text class="g-end" x="8" y="72">承压</text><text class="g-end" x="112" y="72" text-anchor="end">利好</text>
  </svg>`;
}

function factorCard(f) {
  const tone = SIGNAL_TONE[f.signal] || 'neu';
  const rel = (f.story_ids || []).map(storyById).filter(Boolean);
  return `<article class="factor card tone-${tone}">
    <header class="factor-head"><span class="factor-ico">${icon(FACTOR_ICON[f.key] || 'gauge', 18)}</span><h3>${esc(f.label)}</h3><span class="pulse tone-${tone}">${esc(f.signal_label)}</span></header>
    <div class="factor-gauge">${gauge(f.signal)}</div>
    <p class="factor-sum">${esc(f.summary)}</p>
    ${rel.length ? `<ul class="factor-rel">${rel.map((s) => `<li><button type="button" data-open-story="${esc(s.id)}"><span class="mono">${esc(s.iata_code || s.country_iso)}</span>${esc(s.title)}</button></li>`).join('')}</ul>` : ''}
  </article>`;
}

function paintAmounts() {
  const macro = state.edition?.operating_factors?.macro || {};
  for (const fx of macro.fx || []) {
    const el = root.querySelector(`[data-fx-out="${fx.code}"]`);
    if (el) el.textContent = fx.code === 'CNY' ? fmtLocal(amount) : fmtLocal(amount * Number(fx.cny_to_local));
  }
  root.querySelectorAll('[data-fx-quick]').forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.fxQuick) === amount)));
}

export function renderFactors(el) {
  root = el;
  const of = state.edition?.operating_factors || {};
  const macro = of.macro || {};
  const fx = [...(macro.fx || [])].sort((a, b) => ORDER.indexOf(a.code) - ORDER.indexOf(b.code));
  const oil = (macro.commodities || [])[0];
  const asof = macro.asof ? String(macro.asof).replace('T', ' ').slice(0, 16) : '';
  el.innerHTML = `
  <div class="wrap">
    <div class="page-head">
      <div><p class="eyebrow">OPERATING WEATHER</p><h1 class="page-h">经营晴雨盘</h1>
      <p class="page-sub">${esc(of.overview || '')}</p></div>
    </div>
    <section class="conv card" aria-labelledby="conv-h">
      <div class="conv-head">
        <div><h2 id="conv-h">赴东南亚汇率与航油成本换算条</h2><p class="sec-note">数据截至 <span class="mono">${esc(asof)}</span> UTC · 人民币基准 · 悬停卡片查看原始说明</p></div>
        <div class="conv-input">
          <label for="fx-amount" class="sr-only">人民币金额</label>
          <span class="cny">¥</span><input id="fx-amount" class="mono" type="number" inputmode="decimal" min="0" step="100" value="${amount}">
          <div class="seg" role="group" aria-label="快捷金额">${QUICK.map((q) => `<button type="button" class="seg-btn" data-fx-quick="${q}">¥${q.toLocaleString('zh-CN')}</button>`).join('')}</div>
        </div>
      </div>
      <div class="fx-grid">${fx.map(fxCard).join('')}${oil ? oilCard(oil) : ''}</div>
    </section>
    <div class="sec-head"><div><p class="eyebrow">SIX FACTORS</p><h2>六大经营因子仪表</h2></div><p class="sec-note">翠青 利好 · 珊瑚 承压 · 琥珀 分化 · 石板灰 平稳</p></div>
    <div class="factor-grid">${(of.factors || []).length ? of.factors.map(factorCard).join('') : emptyState('今日暂无经营因子信号')}</div>
  </div>`;

  const input = el.querySelector('#fx-amount');
  input.addEventListener('input', () => {
    const v = Number(input.value);
    amount = Number.isFinite(v) && v >= 0 ? Math.min(v, 1e9) : 0;
    paintAmounts();
  });
  el.querySelector('.conv-input .seg').addEventListener('click', (e) => {
    const b = e.target.closest('[data-fx-quick]');
    if (!b) return;
    amount = Number(b.dataset.fxQuick);
    input.value = amount;
    paintAmounts();
  });
  paintAmounts();
}
