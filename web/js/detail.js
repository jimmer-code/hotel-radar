// Apple 风格悬浮详情抽屉（桌面端右侧滑入 / 移动端底部抽屉）

import { CAMP_LABEL, countryName, esc, fmtShortTime, safeUrl } from './util.js';

export function createDetailDrawer({ onLocateStory, onSelectStory } = {}) {
  const drawer = document.getElementById('detail-drawer');
  const backdrop = document.getElementById('drawer-backdrop');
  const metaEl = document.getElementById('drawer-meta');
  const bodyEl = document.getElementById('drawer-body');
  const closeBtn = document.getElementById('drawer-close');

  let closeTimer = null;

  function close() {
    if (!drawer || drawer.hidden) return;
    drawer.classList.remove('is-open');
    backdrop.classList.remove('is-open');
    window.clearTimeout(closeTimer);
    closeTimer = window.setTimeout(() => {
      drawer.hidden = true;
      backdrop.hidden = true;
    }, 220);
  }

  function show() {
    window.clearTimeout(closeTimer);
    drawer.hidden = false;
    backdrop.hidden = false;
    bodyEl.scrollTop = 0;
    requestAnimationFrame(() => {
      drawer.classList.add('is-open');
      backdrop.classList.add('is-open');
    });
  }

  if (closeBtn) closeBtn.addEventListener('click', close);
  if (backdrop) backdrop.addEventListener('click', close);
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && drawer && !drawer.hidden) {
      close();
    }
  });

  function openStory(story) {
    if (!story) return;
    const locParts = [story.country_zh || countryName(story.country_iso), story.city].filter(Boolean);
    const metaParts = [
      story.category_label || '行业动态',
      locParts.join(' · '),
      fmtShortTime(story.published_at),
    ].filter(Boolean);
    metaEl.textContent = metaParts.join(' · ');

    const factsHtml = Array.isArray(story.key_facts) && story.key_facts.length
      ? `
        <div class="drawer-section">
          <div class="drawer-section-title">核心事实</div>
          <ul class="drawer-facts">
            ${story.key_facts.map((f) => `<li>${esc(f)}</li>`).join('')}
          </ul>
        </div>
      `
      : '';

    const angleHtml = story.outbound_angle
      ? `
        <div class="drawer-section">
          <div class="drawer-section-title">对中国酒管出海启示</div>
          <div class="drawer-angle">${esc(story.outbound_angle)}</div>
        </div>
      `
      : '';

    const entitiesRows = [];
    if (Array.isArray(story.group_names) && story.group_names.length) {
      entitiesRows.push(['涉及集团', story.group_names.join('、')]);
    }
    if (Array.isArray(story.brands) && story.brands.length) {
      entitiesRows.push(['涉及品牌', story.brands.join('、')]);
    }
    if (story.day_span && story.day_span > 1) {
      entitiesRows.push(['持续跟踪', `连续 ${story.day_span} 天`]);
    }
    const entitiesHtml = entitiesRows.length
      ? `
        <div class="drawer-section">
          <div class="drawer-section-title">关联主体</div>
          <dl class="drawer-kv">
            ${entitiesRows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}
          </dl>
        </div>
      `
      : '';

    const sourcesHtml = Array.isArray(story.sources) && story.sources.length
      ? `
        <div class="drawer-section">
          <div class="drawer-section-title">权威信源</div>
          <div class="drawer-source-list">
            ${story.sources.map((src) => `
              <a class="drawer-source-link" href="${esc(safeUrl(src.url))}" target="_blank" rel="noopener noreferrer">
                <span class="source-head">${esc(src.name)}${src.tier ? ` · ${esc(src.tier)}` : ''}</span>
                <span class="source-title">${esc(src.title || src.url)}</span>
              </a>
            `).join('')}
          </div>
        </div>
      `
      : '';

    const hasCoords = Number.isFinite(Number(story.lat)) && Number.isFinite(Number(story.lng));
    const locateHtml = hasCoords && onLocateStory
      ? `
        <div class="drawer-actions">
          <button class="primary-btn" id="drawer-locate-btn" type="button">在地图上定位该事件</button>
        </div>
      `
      : '';

    bodyEl.innerHTML = `
      <h2 class="drawer-title" id="drawer-title">${esc(story.title)}</h2>
      <p class="drawer-summary">${esc(story.summary)}</p>
      ${locateHtml}
      ${factsHtml}
      ${angleHtml}
      ${entitiesHtml}
      ${sourcesHtml}
    `;

    const locateBtn = bodyEl.querySelector('#drawer-locate-btn');
    if (locateBtn && onLocateStory) {
      locateBtn.addEventListener('click', () => {
        close();
        onLocateStory(story);
      });
    }

    show();
  }

  function openBrand(brand, { group, relatedStories = [], relatedSignings = [] } = {}) {
    if (!brand) return;
    const campText = CAMP_LABEL[brand.camp] || brand.camp || '';
    metaEl.textContent = [brand.tier_label, brand.group_name, campText].filter(Boolean).join(' · ');

    const countriesText = (brand.sea_countries || []).map((iso) => countryName(iso)).join('、') || '持续评估中';

    const storiesHtml = relatedStories.length
      ? `
        <div class="drawer-section">
          <div class="drawer-section-title">今日关联动态</div>
          <div class="drawer-source-list">
            ${relatedStories.map((st) => `
              <button class="drawer-source-link" type="button" data-open-story="${esc(st.id)}" style="text-align:left;cursor:pointer;">
                <span class="source-head">${esc(st.country_zh || countryName(st.country_iso))} · ${esc(st.category_label)}</span>
                <span class="source-title">${esc(st.title)}</span>
              </button>
            `).join('')}
          </div>
        </div>
      `
      : '';

    const signingsHtml = relatedSignings.length
      ? `
        <div class="drawer-section">
          <div class="drawer-section-title">近期签约记录</div>
          <ul class="drawer-facts">
            ${relatedSignings.map((sg) => `<li>${esc(sg.country_zh)} ${esc(sg.city)}：${esc(sg.summary)}（${esc(sg.expected_open || '待定')}）</li>`).join('')}
          </ul>
        </div>
      `
      : '';

    bodyEl.innerHTML = `
      <h2 class="drawer-title" id="drawer-title">${esc(brand.name_zh)}</h2>
      <p class="drawer-summary" style="margin-top:4px;color:var(--ink-2);">${esc(brand.name_en)}</p>
      <p class="drawer-summary">${esc(brand.positioning)}</p>
      <div class="drawer-section">
        <div class="drawer-section-title">东南亚版图与定位</div>
        <dl class="drawer-kv">
          <dt>所属集团</dt><dd>${esc(brand.group_name)}${group && group.hq_country ? `（${esc(group.hq_country)}）` : ''}</dd>
          <dt>覆盖市场</dt><dd>${esc(countriesText)}</dd>
          <dt>区域观察</dt><dd>${esc(brand.sea_note || '暂无补充')}</dd>
          ${group && group.expansion_model ? `<dt>扩张模式</dt><dd>${esc(group.expansion_model)}</dd>` : ''}
        </dl>
      </div>
      ${storiesHtml}
      ${signingsHtml}
    `;

    bodyEl.querySelectorAll('[data-open-story]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const stId = btn.getAttribute('data-open-story');
        if (onSelectStory && stId) onSelectStory(stId);
      });
    });

    show();
  }

  return { openStory, openBrand, close };
}
