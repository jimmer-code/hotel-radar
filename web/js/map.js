// 交互式亚洲与东南亚酒店情报地图控制器

import { getMapPalette, onThemeChange } from './theme.js';
import { clamp, countryName, prefersReducedMotion, SEA_ISOS } from './util.js';
import { renderAtlasFrame } from './map/layers.js';
import { createAtlasProjection, REGION_PRESETS, ZOOM_BOUNDS } from './map/projection.js';

export function createAtlasMap({
  canvas,
  stage,
  tooltipEl,
  onSelectStory,
  onSelectCountry,
} = {}) {
  const ctx = canvas.getContext('2d');
  const reducedMotion = prefersReducedMotion();

  const state = {
    w: 900,
    h: 640,
    dpr: Math.min(window.devicePixelRatio || 1, 2),
    view: { ...REGION_PRESETS.sea },
    flight: null,
    countries: [],
    countryStats: {},
    stories: [],
    corridors: [],
    lens: 'all',
    hoveredIso: null,
    selectedIso: null,
    hoveredStoryId: null,
    highlightedStoryId: null,
    lastPins: [],
    lastCallouts: [],
    dragging: false,
    dragMoved: false,
    dragStart: null,
    pinchDist: 0,
    pulsePhase: 0,
    dirty: true,
  };

  const projection = createAtlasProjection(state);

  function resize() {
    const rect = stage.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    state.w = Math.round(rect.width);
    state.h = Math.round(rect.height);
    state.dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(state.w * state.dpr);
    canvas.height = Math.round(state.h * state.dpr);
    projection.sync();
    state.dirty = true;
  }

  function flyTo({ lng, lat, zoom }, duration = 480) {
    if (reducedMotion || duration <= 0) {
      state.view.lng = lng;
      state.view.lat = lat;
      state.view.zoom = zoom;
      projection.clampView();
      state.flight = null;
      state.dirty = true;
      return;
    }
    state.flight = {
      start: performance.now(),
      duration,
      from: { ...state.view },
      to: { lng, lat, zoom },
    };
    state.dirty = true;
  }

  function setRegion(key) {
    const preset = REGION_PRESETS[key] || REGION_PRESETS.sea;
    flyTo(preset, 520);
  }

  function zoomBy(factor) {
    const targetZoom = clamp(state.view.zoom * factor, ZOOM_BOUNDS[0], ZOOM_BOUNDS[1]);
    flyTo({ lng: state.view.lng, lat: state.view.lat, zoom: targetZoom }, 240);
  }

  function setLens(lens) {
    state.lens = lens || 'all';
    state.dirty = true;
  }

  function setSelectedCountry(iso) {
    state.selectedIso = iso || null;
    state.dirty = true;
  }

  function setHighlightedStory(storyId, shouldFly = false) {
    state.highlightedStoryId = storyId || null;
    if (shouldFly && storyId) {
      const st = state.stories.find((s) => s.id === storyId);
      if (st && Number.isFinite(Number(st.lat)) && Number.isFinite(Number(st.lng))) {
        flyTo({
          lng: Number(st.lng),
          lat: Number(st.lat),
          zoom: Math.max(state.view.zoom, 1.45),
        }, 480);
      }
    }
    state.dirty = true;
  }

  function setData({ countries, edition }) {
    if (countries && Array.isArray(countries.features)) {
      state.countries = countries.features;
    }
    if (edition) {
      state.stories = Array.isArray(edition.stories) ? edition.stories : [];
      const hl = edition.map_highlights || {};
      state.corridors = Array.isArray(hl.corridors) ? hl.corridors : [];
      state.countryStats = hl.country_stats || {};
    }
    state.dirty = true;
  }

  function hitTestPin(mx, my) {
    for (let i = state.lastPins.length - 1; i >= 0; i -= 1) {
      const p = state.lastPins[i];
      if (Math.hypot(mx - p.x, my - p.y) <= 13) return p.story;
    }
    for (let i = state.lastCallouts.length - 1; i >= 0; i -= 1) {
      const { pin, rect } = state.lastCallouts[i];
      if (mx >= rect.x && mx <= rect.x + rect.w && my >= rect.y && my <= rect.y + rect.h) {
        return pin.story;
      }
    }
    return null;
  }

  function hitTestCountry(mx, my) {
    const ll = projection.invert(mx, my);
    if (!ll) return null;
    // 优先命中东南亚国家（含新加坡小面积多边形）
    for (const feat of state.countries) {
      const iso = feat.properties && feat.properties.iso;
      if (SEA_ISOS.has(iso) && d3.geoContains(feat, ll)) return feat;
    }
    for (const feat of state.countries) {
      const iso = feat.properties && feat.properties.iso;
      if (!SEA_ISOS.has(iso) && d3.geoContains(feat, ll)) return feat;
    }
    return null;
  }

  function updateTooltip(mx, my, story, countryFeat) {
    if (!tooltipEl) return;
    if (story) {
      const loc = [story.country_zh || countryName(story.country_iso), story.city].filter(Boolean).join(' · ');
      tooltipEl.innerHTML = `
        <div class="tooltip-title">${story.title}</div>
        <div class="tooltip-sub">${loc} · ${story.category_label}</div>
      `;
    } else if (countryFeat && countryFeat.properties) {
      const iso = countryFeat.properties.iso;
      const zh = countryFeat.properties.zh || countryName(iso);
      const stat = state.countryStats[iso];
      if (!stat && !SEA_ISOS.has(iso)) {
        tooltipEl.hidden = true;
        return;
      }
      const sub = stat
        ? `动态 ${stat.stories} 条 · 签约 ${stat.signings} 起 · 热度 ${stat.heat}`
        : '点击筛选该市场动态';
      tooltipEl.innerHTML = `
        <div class="tooltip-title">${zh}</div>
        <div class="tooltip-sub">${sub}</div>
      `;
    } else {
      tooltipEl.hidden = true;
      return;
    }

    tooltipEl.hidden = false;
    const flipLeft = mx > state.w - 280;
    const left = flipLeft ? Math.max(12, mx - 14) : Math.min(state.w - 20, mx);
    tooltipEl.style.left = `${left}px`;
    tooltipEl.style.top = `${clamp(my, 40, state.h - 40)}px`;
    tooltipEl.style.transform = flipLeft ? 'translate(-100%, -50%)' : 'translate(14px, -50%)';
  }

  // Pointer & Wheel Interactions
  function getLocalPos(e) {
    const rect = canvas.getBoundingClientRect();
    return { x: e.clientX - rect.left, y: e.clientY - rect.top };
  }

  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    state.flight = null;
    state.dragging = true;
    state.dragMoved = false;
    state.dragStart = {
      x: e.clientX,
      y: e.clientY,
      lng: state.view.lng,
      lat: state.view.lat,
    };
    canvas.setPointerCapture(e.pointerId);
    canvas.classList.add('is-dragging');
  });

  canvas.addEventListener('pointermove', (e) => {
    const pos = getLocalPos(e);
    if (state.dragging && state.dragStart) {
      const dx = e.clientX - state.dragStart.x;
      const dy = e.clientY - state.dragStart.y;
      if (Math.hypot(dx, dy) > 4) state.dragMoved = true;
      const dpp = projection.degPerPx();
      state.view.lng = state.dragStart.lng - dx * dpp;
      state.view.lat = state.dragStart.lat + dy * dpp * 0.88;
      projection.clampView();
      if (tooltipEl) tooltipEl.hidden = true;
      state.dirty = true;
      return;
    }

    const hitStory = hitTestPin(pos.x, pos.y);
    const hitFeat = hitStory ? null : hitTestCountry(pos.x, pos.y);
    const nextIso = hitFeat && hitFeat.properties ? hitFeat.properties.iso : null;
    const nextStoryId = hitStory ? hitStory.id : null;

    if (nextIso !== state.hoveredIso || nextStoryId !== state.hoveredStoryId) {
      state.hoveredIso = nextIso;
      state.hoveredStoryId = nextStoryId;
      state.dirty = true;
    }

    canvas.classList.toggle('is-pointer', Boolean(hitStory || (nextIso && SEA_ISOS.has(nextIso))));
    updateTooltip(pos.x, pos.y, hitStory, hitFeat);
  });

  canvas.addEventListener('pointerup', (e) => {
    if (!state.dragging) return;
    state.dragging = false;
    canvas.classList.remove('is-dragging');
    try { canvas.releasePointerCapture(e.pointerId); } catch (_) {}

    if (!state.dragMoved) {
      const pos = getLocalPos(e);
      const hitStory = hitTestPin(pos.x, pos.y);
      if (hitStory && onSelectStory) {
        onSelectStory(hitStory);
        return;
      }
      const hitFeat = hitTestCountry(pos.x, pos.y);
      const iso = hitFeat && hitFeat.properties ? hitFeat.properties.iso : null;
      if (iso && SEA_ISOS.has(iso) && onSelectCountry) {
        onSelectCountry(iso === state.selectedIso ? null : iso);
      }
    }
  });

  canvas.addEventListener('pointerleave', () => {
    state.hoveredIso = null;
    state.hoveredStoryId = null;
    canvas.classList.remove('is-pointer');
    if (tooltipEl) tooltipEl.hidden = true;
    state.dirty = true;
  });

  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    state.flight = null;
    const factor = e.deltaY < 0 ? 1.14 : 0.88;
    state.view.zoom = clamp(state.view.zoom * factor, ZOOM_BOUNDS[0], ZOOM_BOUNDS[1]);
    projection.clampView();
    state.dirty = true;
  }, { passive: false });

  // Touch pinch-to-zoom support
  canvas.addEventListener('touchstart', (e) => {
    if (e.touches.length === 2) {
      const [a, b] = e.touches;
      state.pinchDist = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
    }
  }, { passive: true });

  canvas.addEventListener('touchmove', (e) => {
    if (e.touches.length === 2 && state.pinchDist > 0) {
      const [a, b] = e.touches;
      const nextDist = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
      const ratio = nextDist / state.pinchDist;
      state.pinchDist = nextDist;
      state.view.zoom = clamp(state.view.zoom * ratio, ZOOM_BOUNDS[0], ZOOM_BOUNDS[1]);
      projection.clampView();
      state.dirty = true;
    }
  }, { passive: true });

  // Main Animation Loop
  let lastTs = performance.now();
  function tick(ts) {
    const dt = Math.min(0.05, (ts - lastTs) / 1000);
    lastTs = ts;

    if (state.flight) {
      const elapsed = ts - state.flight.start;
      const p = clamp(elapsed / state.flight.duration, 0, 1);
      const ease = 1 - Math.pow(1 - p, 3);
      state.view.lng = state.flight.from.lng + (state.flight.to.lng - state.flight.from.lng) * ease;
      state.view.lat = state.flight.from.lat + (state.flight.to.lat - state.flight.from.lat) * ease;
      state.view.zoom = state.flight.from.zoom + (state.flight.to.zoom - state.flight.from.zoom) * ease;
      if (p >= 1) state.flight = null;
      state.dirty = true;
    }

    if (!reducedMotion && (state.corridors.length > 0 || state.highlightedStoryId || state.hoveredStoryId)) {
      state.pulsePhase += dt * 0.55;
      state.dirty = true;
    }

    if (state.dirty && state.w > 0 && state.h > 0) {
      state.dirty = false;
      projection.sync();
      ctx.save();
      ctx.scale(state.dpr, state.dpr);
      const res = renderAtlasFrame({
        ctx,
        width: state.w,
        height: state.h,
        projection,
        countries: state.countries,
        countryStats: state.countryStats,
        stories: state.stories,
        corridors: state.corridors,
        lens: state.lens,
        palette: getMapPalette(),
        hoveredIso: state.hoveredIso,
        selectedIso: state.selectedIso,
        hoveredStoryId: state.hoveredStoryId,
        highlightedStoryId: state.highlightedStoryId,
        pulsePhase: state.pulsePhase,
        reducedMotion,
      });
      ctx.restore();
      state.lastPins = res.pins;
      state.lastCallouts = res.callouts;
    }

    requestAnimationFrame(tick);
  }

  const ro = new ResizeObserver(resize);
  ro.observe(stage);
  onThemeChange(() => { state.dirty = true; });
  resize();
  requestAnimationFrame(tick);

  return {
    setData,
    setLens,
    setRegion,
    zoomBy,
    setSelectedCountry,
    setHighlightedStory,
    resize,
  };
}
