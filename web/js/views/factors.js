// 经营要素视图：东南亚汇率与航油宏观条 + 六大经营因子 2x3 矩阵

import { esc, fmtSignedPct, SIGNAL_CLASS } from '../util.js';

function formatFxRate(n) {
  if (n == null || !Number.isFinite(Number(n))) return '-';
  const num = Number(n);
  if (num >= 100) return Math.round(num).toLocaleString('zh-CN');
  if (num >= 10) return num.toFixed(2);
  return num.toFixed(3);
}

export function renderFactorsView({ container, edition, onOpenStory }) {
  if (!container || !edition) return;

  const op = edition.operating_factors || {};
  const factors = Array.isArray(op.factors) ? op.factors : [];
  const macro = op.macro || {};
  const fxList = Array.isArray(macro.fx) ? macro.fx : [];
  const commodities = Array.isArray(macro.commodities) ? macro.commodities : [];
  const storiesById = new Map((edition.stories || []).map((s) => [s.id, s]));

  const fxCells = fxList.map((fx) => {
    const delta = Number(fx.change_7d_pct);
    const deltaCls = delta > 0 ? 'delta-pos' : delta < 0 ? 'delta-neg' : '';
    return `
      <div class="macro-cell">
        <div class="macro-head">
          <span class="macro-code">${esc(fx.code)} · ${esc(fx.country_zh || fx.name)}</span>
          <span class="${deltaCls}" style="white-space:nowrap;">${esc(fmtSignedPct(fx.change_7d_pct))}</span>
        </div>
        <div class="macro-val">1 CNY = ${esc(formatFxRate(fx.cny_to_local))}</div>
        <div class="macro-sub">
          <span>1 USD = ${esc(formatFxRate(fx.usd_rate))}</span>
          <span>${esc(fx.name)}</span>
        </div>
        <div class="macro-note">${esc(fx.note || '')}</div>
      </div>
    `;
  }).join('');

  const commCells = commodities.map((c) => {
    const delta = Number(c.change_pct);
    const deltaCls = delta > 0 ? 'delta-neg' : delta < 0 ? 'delta-pos' : '';
    return `
      <div class="macro-cell">
        <div class="macro-head">
          <span class="macro-code">${esc(c.name)}</span>
          <span class="${deltaCls}">${esc(fmtSignedPct(c.change_pct, 1))}</span>
        </div>
        <div class="macro-val">${esc(c.price)} ${esc(c.unit)}</div>
        <div class="macro-sub">
          <span>航油成本参照</span>
          <span>${esc(c.code)}</span>
        </div>
        <div class="macro-note">${esc(c.note || '')}</div>
      </div>
    `;
  }).join('');

  const factorCards = factors.map((f) => {
    const sigCls = SIGNAL_CLASS[f.signal] || 'status-neu';
    const linked = (f.story_ids || []).map((id) => storiesById.get(id)).filter(Boolean);
    const linksHtml = linked.length
      ? `
        <div class="factor-links">
          ${linked.map((st) => `
            <button class="factor-story-btn" type="button" data-factor-story="${esc(st.id)}">
              关联报道：${esc(st.title)}
            </button>
          `).join('')}
        </div>
      `
      : '';

    return `
      <article class="factor-cell">
        <div class="factor-top">
          <h3 class="factor-name">${esc(f.label)}</h3>
          <span class="status-cell ${sigCls}">${esc(f.signal_label || '中性')}</span>
        </div>
        <p class="factor-summary">${esc(f.summary)}</p>
        ${linksHtml}
      </article>
    `;
  }).join('');

  container.innerHTML = `
    <div class="page-shell">
      <div class="section-head">
        <h2 class="section-title">东南亚经营要素与宏观晴雨表</h2>
        <p class="section-sub">${esc(op.overview || '跟踪影响东南亚酒店入住率、ADR 与单店盈利模型的核心宏观及行业变量。')}</p>
      </div>

      <div class="macro-strip" aria-label="东南亚汇率与航油参考">
        ${fxCells}
        ${commCells}
      </div>

      <div class="factors-matrix" aria-label="六大酒店经营要素">
        ${factorCards}
      </div>
    </div>
  `;

  container.querySelectorAll('[data-factor-story]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const st = storiesById.get(btn.getAttribute('data-factor-story'));
      if (st && onOpenStory) onOpenStory(st);
    });
  });
}
