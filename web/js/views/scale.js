// 头部规模视图：16 大国际、东南亚本土与中国出海酒店集团规模与在建管线对比

import { CAMP_LABEL, countryName, esc, fmtNum, fmtWan } from '../util.js';

export function renderScaleView({ container, catalog }) {
  if (!container || !catalog) return;

  const allGroups = Array.isArray(catalog.groups) ? catalog.groups : [];
  const state = {
    camp: 'all',
    sortBy: 'global_rooms',
  };

  function barClass(camp) {
    if (camp === 'china') return 'is-china';
    if (camp === 'sea_local') return 'is-sea';
    return '';
  }

  function campStatusClass(camp) {
    if (camp === 'china') return 'status-coral';
    if (camp === 'sea_local') return 'status-amber';
    return 'status-accent';
  }

  function draw() {
    const filtered = allGroups
      .filter((g) => state.camp === 'all' || g.camp === state.camp)
      .sort((a, b) => Number(b[state.sortBy] || 0) - Number(a[state.sortBy] || 0));

    const maxRooms = Math.max(1, ...allGroups.map((g) => Number(g.global_rooms || 0)));
    const maxPipePct = Math.max(60, ...allGroups.map((g) => Number(g.pipeline_ratio_pct || 0)));

    const campBtns = [
      ['all', '全部集团'],
      ['global', '国际巨头'],
      ['sea_local', '东南亚主力'],
      ['china', '中国出海'],
    ].map(([val, label]) => `
      <button class="seg-btn ${state.camp === val ? 'is-active' : ''}" type="button" data-scale-camp="${val}">${label}</button>
    `).join('');

    const rowsHtml = filtered.map((g) => {
      const roomPct = Math.max(3, Math.round((Number(g.global_rooms || 0) / maxRooms) * 100));
      const pipeBarPct = Math.max(4, Math.round((Number(g.pipeline_ratio_pct || 0) / maxPipePct) * 100));
      const focusStr = (g.sea_focus_countries || []).map((iso) => countryName(iso)).join('、');

      return `
        <tr>
          <td>
            <div class="cell-primary">${esc(g.name_zh)}</div>
            <div class="cell-secondary">${esc(g.name_en)} · ${esc(g.hq_country)}${g.ticker ? ` · ${esc(g.ticker)}` : ''}</div>
          </td>
          <td>
            <span class="status-cell ${campStatusClass(g.camp)}">${esc(g.camp_label || CAMP_LABEL[g.camp])}</span>
            <div class="cell-secondary">旗下约 ${esc(g.brand_count)} 品牌</div>
          </td>
          <td class="bar-cell">
            <div class="bar-value">${esc(fmtWan(g.global_rooms))} 间</div>
            <div class="bar-track"><div class="bar-fill ${barClass(g.camp)}" style="width:${roomPct}%"></div></div>
            <div class="cell-secondary">${esc(fmtNum(g.global_properties))} 家门店</div>
          </td>
          <td class="bar-cell">
            <div class="bar-value">${esc(Number(g.pipeline_ratio_pct || 0).toFixed(1))}%</div>
            <div class="bar-track"><div class="bar-fill ${barClass(g.camp)}" style="width:${pipeBarPct}%"></div></div>
            <div class="cell-secondary">在建约 ${esc(fmtWan(g.pipeline_rooms))} 间</div>
          </td>
          <td>
            <div>${esc(g.sea_presence)}</div>
            <div class="cell-secondary">重点市场：${esc(focusStr)}</div>
          </td>
          <td>
            <div>${esc(g.expansion_model)}</div>
            <div class="cell-secondary">${esc(g.as_of)} · ${esc(g.source)}</div>
          </td>
        </tr>
      `;
    }).join('');

    container.innerHTML = `
      <div class="page-shell">
        <div class="section-head">
          <h2 class="section-title">全球与亚太头部酒店集团规模</h2>
          <p class="section-sub">${esc(catalog.data_note || '按公开年报与行业榜单整理的全球开业规模与在建管线比例。')}</p>
        </div>

        <div class="filter-toolbar">
          <div class="filter-group">
            <div class="filter-segment" role="group" aria-label="集团阵营">
              ${campBtns}
            </div>
            <label class="sr-only" for="scale-sort">排序指标</label>
            <select class="filter-select" id="scale-sort">
              <option value="global_rooms" ${state.sortBy === 'global_rooms' ? 'selected' : ''}>按全球客房数排序</option>
              <option value="global_properties" ${state.sortBy === 'global_properties' ? 'selected' : ''}>按全球门店数排序</option>
              <option value="pipeline_ratio_pct" ${state.sortBy === 'pipeline_ratio_pct' ? 'selected' : ''}>按在建管线占比排序</option>
              <option value="pipeline_rooms" ${state.sortBy === 'pipeline_rooms' ? 'selected' : ''}>按在建客房数排序</option>
            </select>
          </div>
          <div class="filter-count">共收录 ${filtered.length} 家代表集团 · 口径复核至 ${esc(catalog.updated_at || '')}</div>
        </div>

        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>酒店集团</th>
                <th>阵营与品牌</th>
                <th>全球客房与门店</th>
                <th>在建占比与管线</th>
                <th>东南亚版图</th>
                <th>核心扩张模式与口径</th>
              </tr>
            </thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        </div>
      </div>
    `;

    container.querySelectorAll('[data-scale-camp]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.camp = btn.getAttribute('data-scale-camp');
        draw();
      });
    });

    const sortSel = container.querySelector('#scale-sort');
    if (sortSel) {
      sortSel.addEventListener('change', (e) => {
        state.sortBy = e.target.value;
        draw();
      });
    }
  }

  draw();
}
