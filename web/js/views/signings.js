// 签约雷达视图：交互筛选 + 桌面端编辑部台账表 / 移动端紧凑堆叠行

import { CAMP_LABEL, countryName, DEAL_MODEL_LABEL, esc } from '../util.js';

export function renderSigningsView({ container, signingsData, edition, onOpenStory }) {
  if (!container) return;

  const items = (signingsData && Array.isArray(signingsData.items) && signingsData.items.length)
    ? signingsData.items
    : (edition && Array.isArray(edition.signings_today) ? edition.signings_today : []);

  const storiesById = new Map(
    ((edition && edition.stories) || []).map((s) => [s.id, s]),
  );

  const countries = Array.from(new Set(items.map((x) => x.country_iso).filter(Boolean)));
  const models = Array.from(new Set(items.map((x) => x.deal_model).filter(Boolean)));

  const filter = {
    country: 'all',
    camp: 'all',
    model: 'all',
  };

  function statusClass(sg) {
    if (sg.group_camp === 'china') return 'status-coral';
    if (sg.action === 'conversion' || sg.deal_model === 'conversion') return 'status-accent';
    return 'status-amber';
  }

  function handleSelectSigning(sg) {
    if (!onOpenStory) return;
    const linked = sg.story_id ? storiesById.get(sg.story_id) : null;
    if (linked) {
      onOpenStory(linked);
      return;
    }
    // 兼容历史累计签约条目：直接构建详情结构打开抽屉
    onOpenStory({
      id: sg.id,
      title: `${sg.group_name} · ${sg.brand}（${sg.country_zh} ${sg.city}）`,
      summary: sg.summary,
      category: 'signing',
      category_label: sg.action_label || '签约与开业',
      country_iso: sg.country_iso,
      country_zh: sg.country_zh,
      city: sg.city,
      lat: sg.lat,
      lng: sg.lng,
      group_names: [sg.group_name],
      brands: [sg.brand],
      published_at: sg.date,
      key_facts: [
        `合作模式：${sg.deal_model_label || DEAL_MODEL_LABEL[sg.deal_model] || '未披露'}`,
        `规模与预计开业：${sg.rooms_text || '未披露'} / ${sg.expected_open || '待定'}`,
        sg.partner ? `合作方：${sg.partner}` : null,
      ].filter(Boolean),
      sources: sg.source_url
        ? [{ name: sg.source_name || '行业信源', tier: 'T1', title: sg.summary, url: sg.source_url }]
        : [],
    });
  }

  function draw() {
    const filtered = items.filter((sg) => {
      if (filter.country !== 'all' && sg.country_iso !== filter.country) return false;
      if (filter.camp !== 'all' && sg.group_camp !== filter.camp) return false;
      if (filter.model !== 'all' && sg.deal_model !== filter.model) return false;
      return true;
    });

    const tableRows = filtered.map((sg) => `
      <tr class="is-clickable" data-sg-id="${esc(sg.id)}">
        <td style="white-space:nowrap;">${esc(sg.date)}</td>
        <td>
          <div class="cell-primary">${esc(sg.group_name)}</div>
          <div class="cell-secondary">${esc(sg.brand)}</div>
        </td>
        <td>
          <div class="cell-primary">${esc(sg.country_zh || countryName(sg.country_iso))}</div>
          <div class="cell-secondary">${esc(sg.city)}</div>
        </td>
        <td>
          <span class="status-cell ${statusClass(sg)}">${esc(sg.action_label || '签约')}</span>
          <div class="cell-secondary">${esc(sg.deal_model_label || DEAL_MODEL_LABEL[sg.deal_model] || '')}</div>
        </td>
        <td>
          <div class="cell-primary">${esc(sg.rooms_text || '未披露')}</div>
          <div class="cell-secondary">预计 ${esc(sg.expected_open || '待定')}</div>
        </td>
        <td>
          <div>${esc(sg.summary)}</div>
          <div class="cell-secondary">${esc(CAMP_LABEL[sg.group_camp] || '')}${sg.partner && sg.partner !== '未披露' ? ` · 合作方 ${esc(sg.partner)}` : ''}</div>
        </td>
      </tr>
    `).join('');

    const mobileRows = filtered.map((sg) => `
      <button class="mobile-ledger-row" type="button" data-sg-id="${esc(sg.id)}">
        <div class="story-row-meta">
          <span>${esc(sg.date)} · ${esc(sg.country_zh || countryName(sg.country_iso))} ${esc(sg.city)}</span>
          <span class="status-cell ${statusClass(sg)}">${esc(sg.action_label || '签约')}</span>
        </div>
        <div class="story-row-title">${esc(sg.group_name)} · ${esc(sg.brand)}</div>
        <div class="story-row-summary">${esc(sg.summary)}</div>
        <div class="cell-secondary" style="margin-top:6px;">
          ${esc(sg.deal_model_label || '')} · ${esc(sg.rooms_text || '未披露')} · 预计 ${esc(sg.expected_open || '待定')}
        </div>
      </button>
    `).join('');

    const campBtns = [
      ['all', '全部阵营'],
      ['global', '国际巨头'],
      ['sea_local', '东南亚主力'],
      ['china', '中国出海'],
    ].map(([val, label]) => `
      <button class="seg-btn ${filter.camp === val ? 'is-active' : ''}" type="button" data-camp="${val}">${label}</button>
    `).join('');

    container.innerHTML = `
      <div class="page-shell">
        <div class="section-head">
          <h2 class="section-title">东南亚签约与开业台账</h2>
          <p class="section-sub">滚动追踪近 ${esc(signingsData?.window_days || 90)} 天酒店签约、翻牌转换、合资落地与新开业项目，点击任意记录查看完整报道与地图定位。</p>
        </div>

        <div class="filter-toolbar">
          <div class="filter-group">
            <div class="filter-segment" role="group" aria-label="集团阵营筛选">
              ${campBtns}
            </div>
            <label class="sr-only" for="sg-country-filter">按国家筛选</label>
            <select class="filter-select" id="sg-country-filter">
              <option value="all">全部国家</option>
              ${countries.map((iso) => `<option value="${esc(iso)}" ${filter.country === iso ? 'selected' : ''}>${esc(countryName(iso))}</option>`).join('')}
            </select>
            <label class="sr-only" for="sg-model-filter">按合作模式筛选</label>
            <select class="filter-select" id="sg-model-filter">
              <option value="all">全部合作模式</option>
              ${models.map((m) => `<option value="${esc(m)}" ${filter.model === m ? 'selected' : ''}>${esc(DEAL_MODEL_LABEL[m] || m)}</option>`).join('')}
            </select>
          </div>
          <div class="filter-count">当前匹配 ${filtered.length} / ${items.length} 条记录</div>
        </div>

        ${filtered.length ? `
          <div class="table-wrap desktop-ledger">
            <table class="data-table">
              <thead>
                <tr>
                  <th>日期</th>
                  <th>集团与品牌</th>
                  <th>落点市场</th>
                  <th>动作与模式</th>
                  <th>规模与开业</th>
                  <th>项目要点</th>
                </tr>
              </thead>
              <tbody>${tableRows}</tbody>
            </table>
          </div>
          <div class="mobile-ledger">${mobileRows}</div>
        ` : `<div class="empty-state">当前筛选条件下暂无匹配签约记录。</div>`}
      </div>
    `;

    container.querySelectorAll('[data-camp]').forEach((btn) => {
      btn.addEventListener('click', () => {
        filter.camp = btn.getAttribute('data-camp');
        draw();
      });
    });

    const countrySel = container.querySelector('#sg-country-filter');
    if (countrySel) {
      countrySel.addEventListener('change', (e) => {
        filter.country = e.target.value;
        draw();
      });
    }

    const modelSel = container.querySelector('#sg-model-filter');
    if (modelSel) {
      modelSel.addEventListener('change', (e) => {
        filter.model = e.target.value;
        draw();
      });
    }

    const byId = new Map(filtered.map((x) => [x.id, x]));
    container.querySelectorAll('[data-sg-id]').forEach((el) => {
      el.addEventListener('click', () => {
        const sg = byId.get(el.getAttribute('data-sg-id'));
        if (sg) handleSelectSigning(sg);
      });
    });
  }

  draw();
}
