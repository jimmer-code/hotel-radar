// 今日速览视图：右侧情报简报栏 + 首屏下方「今日出海启示」不对称编辑部布局

import { countryName, esc } from '../util.js';

export function renderOverview({
  edition,
  selectedCountry,
  onHoverStory,
  onOpenStory,
}) {
  const headerEl = document.getElementById('rail-header');
  const listEl = document.getElementById('rail-list');
  const insightsEl = document.getElementById('outbound-insights-container');
  if (!edition || !headerEl || !listEl || !insightsEl) return;

  const summary = edition.summary || {};
  const metrics = summary.metrics || {};
  const allStories = Array.isArray(edition.stories) ? edition.stories : [];
  const storiesById = new Map(allStories.map((s) => [s.id, s]));

  // 1. 右侧顶部简报头（直接以 h1 开篇，零 eyebrow）
  headerEl.innerHTML = `
    <h1 class="briefing-headline">${esc(summary.headline || '今日东南亚与全球酒店动态')}</h1>
    <p class="briefing-overview">${esc(summary.overview || '')}</p>
    <div class="briefing-readout">
      <span class="readout-item">今日精选<strong>${metrics.stories_count ?? allStories.length}</strong></span>
      <span class="readout-item">东南亚焦点<strong>${metrics.sea_stories_count ?? 0}</strong></span>
      <span class="readout-item">签约开业<strong>${metrics.new_signings_count ?? 0}</strong></span>
    </div>
  `;

  // 2. 可滚动精选动态列表（支持点击地图国家后的联动筛选）
  const filtered = selectedCountry
    ? allStories.filter((s) => s.country_iso === selectedCountry)
    : allStories;

  if (!filtered.length) {
    listEl.innerHTML = `<div class="empty-state">今日暂无 ${esc(countryName(selectedCountry))} 相关入选动态，可清除国家筛选查看全部。</div>`;
  } else {
    listEl.innerHTML = filtered.map((st) => {
      const loc = [st.country_zh || countryName(st.country_iso), st.city].filter(Boolean).join(' · ');
      const groupStr = Array.isArray(st.group_names) && st.group_names.length
        ? ` · ${st.group_names[0]}`
        : '';
      const dotCls = `dot-${st.category || 'competitor'}`;
      return `
        <button class="story-row" type="button" data-story-id="${esc(st.id)}">
          <div class="story-row-meta">
            <span><span class="story-cat-dot ${dotCls}" aria-hidden="true"></span>${esc(st.category_label || '动态')} · ${esc(loc)}${esc(groupStr)}</span>
            <span>热度 ${esc(st.heat ?? '-')}</span>
          </div>
          <div class="story-row-title">${esc(st.title)}</div>
          <div class="story-row-summary">${esc(st.summary)}</div>
        </button>
      `;
    }).join('');

    listEl.querySelectorAll('.story-row').forEach((row) => {
      const id = row.getAttribute('data-story-id');
      const story = storiesById.get(id);
      if (!story) return;

      row.addEventListener('mouseenter', () => {
        if (onHoverStory) onHoverStory(story, true);
      });
      row.addEventListener('mouseleave', () => {
        if (onHoverStory) onHoverStory(null, false);
      });
      row.addEventListener('click', () => {
        if (onOpenStory) onOpenStory(story);
      });
    });
  }

  // 3. 首屏下方：今日出海启示（不对称双栏编辑部排版）
  const insights = Array.isArray(edition.outbound_insights) ? edition.outbound_insights : [];
  if (!insights.length) {
    insightsEl.innerHTML = '';
    return;
  }

  const renderInsightBlock = (ins, isLead) => {
    const cNames = (ins.countries || []).map((iso) => countryName(iso)).filter(Boolean).join(' · ');
    const anchors = (ins.anchored_story_ids || [])
      .map((id) => storiesById.get(id))
      .filter(Boolean);

    const anchorsHtml = anchors.length
      ? `
        <div class="insight-anchors">
          ${anchors.map((st) => `
            <button class="anchor-link-btn" type="button" data-anchor-story="${esc(st.id)}">
              依据：${esc(st.country_zh || countryName(st.country_iso))} · ${esc(st.title.length > 26 ? `${st.title.slice(0, 26)}…` : st.title)}
            </button>
          `).join('')}
        </div>
      `
      : '';

    return `
      <article class="${isLead ? 'insight-lead' : 'insight-secondary'}">
        <h3 class="insight-title">${esc(ins.title)}</h3>
        ${cNames ? `<div class="insight-countries">重点关联市场：${esc(cNames)}</div>` : ''}
        <p class="insight-thesis">${esc(ins.thesis)}</p>
        <div class="insight-guidance">
          <p class="guidance-item"><span class="guidance-label">可执行建议</span>${esc(ins.action_for_china)}</p>
          <p class="guidance-item"><span class="guidance-label is-risk">风险提示</span>${esc(ins.risk_watch)}</p>
        </div>
        ${anchorsHtml}
      </article>
    `;
  };

  const lead = insights[0];
  const rest = insights.slice(1);

  insightsEl.innerHTML = `
    <div class="section-head">
      <h2 class="section-title">今日出海启示</h2>
      <p class="section-sub">基于当日签约与经营信号提炼的中国酒管东南亚实操判断，每条均锚定具体事实报道。</p>
    </div>
    <div class="insights-grid">
      ${renderInsightBlock(lead, true)}
      <div class="insight-stack">
        ${rest.map((ins) => renderInsightBlock(ins, false)).join('')}
      </div>
    </div>
  `;

  insightsEl.querySelectorAll('[data-anchor-story]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const id = btn.getAttribute('data-anchor-story');
      const st = storiesById.get(id);
      if (st && onOpenStory) onOpenStory(st);
    });
  });
}
