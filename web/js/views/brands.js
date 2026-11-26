// 品牌矩阵视图：7 大档次 x 3 大阵营东南亚酒店品牌交互图谱

import { CAMP_LABEL, countryName, esc } from '../util.js';

const SEA_FILTER_COUNTRIES = ['THA', 'VNM', 'IDN', 'SGP', 'MYS', 'PHL', 'KHM', 'LAO'];

export function renderBrandsView({ container, catalog, edition, signingsData, onOpenBrand }) {
  if (!container || !catalog) return;

  const tiers = [...(catalog.tiers || [])].sort((a, b) => (a.order || 0) - (b.order || 0));
  const brands = Array.isArray(catalog.brands) ? catalog.brands : [];
  const groupsById = new Map((catalog.groups || []).map((g) => [g.id, g]));
  const stories = (edition && Array.isArray(edition.stories)) ? edition.stories : [];
  const signings = (signingsData && Array.isArray(signingsData.items))
    ? signingsData.items
    : ((edition && edition.signings_today) || []);

  // 判断品牌是否与今日动态或签约相关联
  function matchRelated(brand) {
    const tokens = [brand.name_zh, brand.name_en]
      .join('/')
      .split(/[/、\s]+/)
      .map((t) => t.trim().toLowerCase())
      .filter((t) => t.length >= 2);

    const relatedStories = stories.filter((st) => {
      if (Array.isArray(st.groups) && st.groups.includes(brand.group_id)) {
        const hay = `${st.title} ${st.summary} ${(st.brands || []).join(' ')}`.toLowerCase();
        return tokens.some((tk) => hay.includes(tk));
      }
      return false;
    });

    const relatedSignings = signings.filter((sg) => {
      if (sg.group_id !== brand.group_id) return false;
      const hay = `${sg.brand} ${sg.summary}`.toLowerCase();
      return tokens.some((tk) => hay.includes(tk));
    });

    return { relatedStories, relatedSignings };
  }

  const state = {
    camp: 'all',
    country: 'all',
    query: '',
  };

  function draw() {
    const q = state.query.trim().toLowerCase();
    const filtered = brands.filter((b) => {
      if (state.camp !== 'all' && b.camp !== state.camp) return false;
      if (state.country !== 'all' && !(b.sea_countries || []).includes(state.country)) return false;
      if (q) {
        const hay = `${b.name_zh} ${b.name_en} ${b.group_name} ${b.positioning} ${b.sea_note}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const campBtns = [
      ['all', '全部阵营'],
      ['global', '国际巨头'],
      ['sea_local', '东南亚主力'],
      ['china', '中国出海'],
    ].map(([val, label]) => `
      <button class="seg-btn ${state.camp === val ? 'is-active' : ''}" type="button" data-brand-camp="${val}">${label}</button>
    `).join('');

    const sectionsHtml = tiers.map((tier) => {
      const list = filtered.filter((b) => b.tier === tier.key);
      if (!list.length) return '';

      const cardsHtml = list.map((b) => {
        const { relatedStories, relatedSignings } = matchRelated(b);
        const hasToday = relatedStories.length > 0 || relatedSignings.length > 0;
        const cList = (b.sea_countries || []).map((iso) => countryName(iso)).join(' · ');

        return `
          <button class="brand-item" type="button" data-brand-id="${esc(b.id)}">
            <div class="brand-item-top">
              <span class="brand-name">${esc(b.name_zh)}</span>
              ${hasToday ? '<span class="brand-active-mark">今日有动态</span>' : ''}
            </div>
            <div class="brand-en">${esc(b.name_en)} · ${esc(b.group_name)} · ${esc(CAMP_LABEL[b.camp] || '')}</div>
            <div class="brand-pos">${esc(b.positioning)}</div>
            <div class="brand-foot">${esc(cList)}</div>
          </button>
        `;
      }).join('');

      return `
        <section class="tier-section">
          <div class="tier-head">
            <h3 class="tier-title">${esc(tier.label)}（${list.length}）</h3>
            <span class="tier-band">参考房价带 ${esc(tier.adr_band_usd)}</span>
          </div>
          <div class="brand-grid">${cardsHtml}</div>
        </section>
      `;
    }).join('');

    container.innerHTML = `
      <div class="page-shell">
        <div class="section-head">
          <h2 class="section-title">东南亚酒店品牌矩阵</h2>
          <p class="section-sub">覆盖奢华至经济型、生活方式与服务式公寓七大档次，点击任意品牌查看东南亚落点观察与今日关联动态。</p>
        </div>

        <div class="filter-toolbar">
          <div class="filter-group">
            <div class="filter-segment" role="group" aria-label="品牌阵营">
              ${campBtns}
            </div>
            <label class="sr-only" for="brand-country-filter">按东南亚覆盖国家筛选</label>
            <select class="filter-select" id="brand-country-filter">
              <option value="all">全部东南亚市场</option>
              ${SEA_FILTER_COUNTRIES.map((iso) => `<option value="${iso}" ${state.country === iso ? 'selected' : ''}>${esc(countryName(iso))}</option>`).join('')}
            </select>
            <label class="sr-only" for="brand-search">搜索品牌或集团</label>
            <input class="search-input" id="brand-search" type="search" placeholder="搜索品牌、集团或定位..." value="${esc(state.query)}">
          </div>
          <div class="filter-count">当前显示 ${filtered.length} / ${brands.length} 个品牌</div>
        </div>

        ${sectionsHtml || '<div class="empty-state">未找到匹配的品牌，请放宽筛选条件。</div>'}
      </div>
    `;

    container.querySelectorAll('[data-brand-camp]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.camp = btn.getAttribute('data-brand-camp');
        draw();
      });
    });

    const countrySel = container.querySelector('#brand-country-filter');
    if (countrySel) {
      countrySel.addEventListener('change', (e) => {
        state.country = e.target.value;
        draw();
      });
    }

    const searchInput = container.querySelector('#brand-search');
    if (searchInput) {
      searchInput.addEventListener('input', (e) => {
        state.query = e.target.value;
        const caret = e.target.selectionStart;
        draw();
        const nextInput = container.querySelector('#brand-search');
        if (nextInput) {
          nextInput.focus();
          if (caret != null) nextInput.setSelectionRange(caret, caret);
        }
      });
    }

    const byId = new Map(filtered.map((b) => [b.id, b]));
    container.querySelectorAll('[data-brand-id]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const brand = byId.get(btn.getAttribute('data-brand-id'));
        if (brand && onOpenBrand) {
          const { relatedStories, relatedSignings } = matchRelated(brand);
          onOpenBrand(brand, {
            group: groupsById.get(brand.group_id),
            relatedStories,
            relatedSignings,
          });
        }
      });
    });
  }

  draw();
}
