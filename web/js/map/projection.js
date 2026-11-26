// 亚洲与东南亚地图投影与视角控制（基于 d3.geoMercator）

import { clamp } from '../util.js';

export const REGION_PRESETS = {
  sea: { lng: 109.2, lat: 8.8, zoom: 1.0 },
  corridor: { lng: 111.5, lat: 18.2, zoom: 0.72 },
  apac: { lng: 113.5, lat: 14.5, zoom: 0.48 },
};

export const ZOOM_BOUNDS = [0.42, 4.2];
export const LNG_BOUNDS = [55, 165];
export const LAT_BOUNDS = [-26, 48];

export function createAtlasProjection(state) {
  const proj = d3.geoMercator();
  const graticule = d3.geoGraticule().step([15, 15])();

  function baseScale() {
    // 使 zoom=1.0 时在桌面和移动端都恰当框住东南亚核心（泰国-印尼-菲律宾-新加坡）
    const w = state.w || 900;
    const h = state.h || 640;
    const minDim = Math.min(w * 0.92, h * 1.18);
    return Math.max(320, minDim * 1.12);
  }

  function sync() {
    const s = baseScale() * state.view.zoom;
    proj
      .center([state.view.lng, state.view.lat])
      .scale(s)
      .translate([state.w / 2, state.h / 2]);
  }

  function project(lng, lat) {
    if (!Number.isFinite(lng) || !Number.isFinite(lat)) return null;
    const pt = proj([lng, lat]);
    if (!pt || !Number.isFinite(pt[0]) || !Number.isFinite(pt[1])) return null;
    return { x: pt[0], y: pt[1] };
  }

  function invert(x, y) {
    const ll = proj.invert([x, y]);
    if (!ll || !Number.isFinite(ll[0]) || !Number.isFinite(ll[1])) return null;
    return ll;
  }

  function clampView() {
    state.view.zoom = clamp(state.view.zoom, ZOOM_BOUNDS[0], ZOOM_BOUNDS[1]);
    state.view.lng = clamp(state.view.lng, LNG_BOUNDS[0], LNG_BOUNDS[1]);
    state.view.lat = clamp(state.view.lat, LAT_BOUNDS[0], LAT_BOUNDS[1]);
  }

  function degPerPx() {
    const s = baseScale() * state.view.zoom;
    const cosLat = Math.max(0.35, Math.cos((state.view.lat * Math.PI) / 180));
    return (180 / (Math.PI * s)) / cosLat;
  }

  return {
    proj,
    graticule,
    sync,
    project,
    invert,
    clampView,
    degPerPx,
  };
}
