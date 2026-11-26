// 旅界雷达前端主入口：数据加载、视图路由、历史版次切换与地图联动

import { createDetailDrawer } from './detail.js';
import { createAtlasMap } from './map.js';
import { initThemeToggle } from './theme.js';
import { countryName, esc } from './util.js';
import { renderBrandsView } from './views/brands.js';
import { renderFactorsView } from './views/factors.js';
import { renderOverview } from './views/overview.js';
import { renderScaleView } from './views/scale.js';
import { renderSigningsView } from './views/signings.js';

const VIEWS = ['overview', 'signings', 'factors', 'scale', 'brands'];

const appState = {
  view: 'overview',
  edition: null,
  catalog: null,
  signings: null,
  index: null,
  countries: null,
  selectedCountry: null,
};

async function fetchJson(url) {
  const res = await fetch(url, { cache: 'no-cache' });
  if (!res.ok) throw new Error(`HTTP ${res.status} (${url})`);
  return res.json();
}

function getHashView() {
  const hash = (window.location.hash || '').replace(/^#/, '');
  return VIEWS.includes(hash) ? hash : 'overview';
}

async function init() {
  initThemeToggle(document.getElementById('theme-toggle'));

  const mapFilterBanner = document.getElementById('map-filter-banner');
  const mapFilterText = document.getElementById('map-filter-text');
  const mapFilterClear = document.getElementById('map-filter-clear');

  let atlasMap = null;

  const drawer = createDetailDrawer({
    onLocateStory(story) {
      switchView('overview');
      if (atlasMap && story) {
        atlasMap.setHighlightedStory(story.id, true);
      }
      const stage = document.getElementById('map-stage');
      if (stage) stage.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    },
    onSelectStory(storyId) {
      const st = (appState.edition?.stories || []).find((s) => s.id === storyId);
      if (st) drawer.openStory(st);
    },
  });

  function updateCountryFilterUI() {
    if (!mapFilterBanner || !mapFilterText) return;
    if (appState.selectedCountry) {
      mapFilterText.textContent = `已筛选：${countryName(appState.selectedCountry)}`;
      mapFilterBanner.hidden = false;
    } else {
      mapFilterBanner.hidden = true;
    }
  }

  function refreshOverview() {
    updateCountryFilterUI();
    renderOverview({
      edition: appState.edition,
      selectedCountry: appState.selectedCountry,
      onHoverStory(story, shouldFly) {
        if (atlasMap) atlasMap.setHighlightedStory(story ? story.id : null, shouldFly);
      },
      onOpenStory(story) {
        drawer.openStory(story);
      },
    });
  }

  function renderAllViews() {
    refreshOverview();

    renderSigningsView({
      container: document.getElementById('view-signings'),
      signingsData: appState.signings,
      edition: appState.edition,
      onOpenStory: (st) => drawer.openStory(st),
    });

    renderFactorsView({
      container: document.getElementById('view-factors'),
      edition: appState.edition,
      onOpenStory: (st) => drawer.openStory(st),
    });

    renderScaleView({
      container: document.getElementById('view-scale'),
      catalog: appState.catalog,
    });

    renderBrandsView({
      container: document.getElementById('view-brands'),
      catalog: appState.catalog,
      edition: appState.edition,
      signingsData: appState.signings,
      onOpenBrand: (brand, ctx) => drawer.openBrand(brand, ctx),
    });

    updateFooter();
  }

  function updateFooter() {
    const healthEl = document.getElementById('footer-health');
    const updatedEl = document.getElementById('footer-updated');
    const health = appState.edition?.source_health;
    if (healthEl && health) {
      healthEl.textContent = `${health.ok}/${health.total} 信源正常 · 监测 ${health.items_fetched || 0} 条原始情报`;
    }
    if (updatedEl && appState.edition?.edition) {
      updatedEl.textContent = `当前版次 ${appState.edition.edition}`;
    }
  }

  function switchView(nextView, pushHash = true) {
    const view = VIEWS.includes(nextView) ? nextView : 'overview';
    appState.view = view;

    document.querySelectorAll('.nav-tab').forEach((btn) => {
      const active = btn.getAttribute('data-view') === view;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-selected', active ? 'true' : 'false');
    });

    document.querySelectorAll('.view-panel').forEach((panel) => {
      const active = panel.getAttribute('data-view-panel') === view;
      panel.hidden = !active;
      panel.classList.toggle('is-active', active);
    });

    if (pushHash && window.location.hash !== `#${view}`) {
      history.replaceState(null, '', `#${view}`);
    }

    if (view === 'overview' && atlasMap) {
      requestAnimationFrame(() => atlasMap.resize());
    }
  }

  // 初始化交互地图
  atlasMap = createAtlasMap({
    canvas: document.getElementById('atlas-canvas'),
    stage: document.getElementById('map-stage'),
    tooltipEl: document.getElementById('map-tooltip'),
    onSelectStory(story) {
      drawer.openStory(story);
    },
    onSelectCountry(iso) {
      appState.selectedCountry = iso;
      atlasMap.setSelectedCountry(iso);
      refreshOverview();
    },
  });

  if (mapFilterClear) {
    mapFilterClear.addEventListener('click', () => {
      appState.selectedCountry = null;
      atlasMap.setSelectedCountry(null);
      refreshOverview();
    });
  }

  // 地图图层切换
  document.querySelectorAll('#map-lens .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const lens = btn.getAttribute('data-lens');
      document.querySelectorAll('#map-lens .seg-btn').forEach((b) => {
        b.classList.toggle('is-active', b === btn);
      });
      atlasMap.setLens(lens);
    });
  });

  // 地图区域快捷视角
  document.querySelectorAll('#map-regions .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const region = btn.getAttribute('data-region');
      document.querySelectorAll('#map-regions .seg-btn').forEach((b) => {
        b.classList.toggle('is-active', b === btn);
      });
      atlasMap.setRegion(region);
    });
  });

  // 缩放按钮
  const zoomInBtn = document.getElementById('map-zoom-in');
  const zoomOutBtn = document.getElementById('map-zoom-out');
  const zoomResetBtn = document.getElementById('map-zoom-reset');
  if (zoomInBtn) zoomInBtn.addEventListener('click', () => atlasMap.zoomBy(1.35));
  if (zoomOutBtn) zoomOutBtn.addEventListener('click', () => atlasMap.zoomBy(0.74));
  if (zoomResetBtn) {
    zoomResetBtn.addEventListener('click', () => {
      document.querySelectorAll('#map-regions .seg-btn').forEach((b) => {
        b.classList.toggle('is-active', b.getAttribute('data-region') === 'sea');
      });
      atlasMap.setRegion('sea');
    });
  }

  // 顶部导航绑定
  document.querySelectorAll('.nav-tab').forEach((btn) => {
    btn.addEventListener('click', () => switchView(btn.getAttribute('data-view')));
  });
  const brandHome = document.getElementById('brand-home');
  if (brandHome) {
    brandHome.addEventListener('click', (e) => {
      e.preventDefault();
      switchView('overview');
    });
  }
  window.addEventListener('hashchange', () => switchView(getHashView(), false));

  // 并行加载全部数据
  try {
    const [latest, catalog, signings, index, countries] = await Promise.all([
      fetchJson('data/latest.json'),
      fetchJson('data/catalog.json'),
      fetchJson('data/signings.json'),
      fetchJson('data/index.json'),
      fetchJson('data/countries.json'),
    ]);

    appState.edition = latest;
    appState.catalog = catalog;
    appState.signings = signings;
    appState.index = index;
    appState.countries = countries;

    // 填充版次日期选择器
    const editionSel = document.getElementById('edition-select');
    if (editionSel) {
      const editions = Array.isArray(index.editions) && index.editions.length
        ? index.editions
        : [{ edition: latest.edition, path: 'data/latest.json' }];

      editionSel.innerHTML = editions.map((ed) => (
        `<option value="${esc(ed.path)}" ${ed.edition === latest.edition ? 'selected' : ''}>${esc(ed.edition)}</option>`
      )).join('');

      editionSel.addEventListener('change', async (e) => {
        const path = e.target.value;
        try {
          const nextEdition = await fetchJson(path);
          appState.edition = nextEdition;
          appState.selectedCountry = null;
          atlasMap.setSelectedCountry(null);
          atlasMap.setData({ edition: nextEdition });
          renderAllViews();
        } catch (err) {
          console.error('切换版次失败:', err);
        }
      });
    }

    atlasMap.setData({ countries, edition: latest });
    renderAllViews();
    switchView(getHashView(), false);
  } catch (err) {
    console.error('数据加载失败:', err);
    const headerEl = document.getElementById('rail-header');
    if (headerEl) {
      headerEl.innerHTML = `
        <h1 class="briefing-headline">数据加载异常</h1>
        <p class="briefing-overview">未能读取今日情报数据，请刷新页面重试。</p>
      `;
    }
  }
}

init();
