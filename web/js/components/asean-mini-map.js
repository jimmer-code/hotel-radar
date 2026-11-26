// 中国母港（深圳 SZX）× 东南亚六国纯平缩略选区图：海盐底 + 板块高亮，无飞线；与航站板双向联动

import { ALL_HUBS, COUNTRY_SHORT, SIX } from '../util.js';

const W = 260;
const H = 330;
// 用角点 MultiPoint 拟合（Polygon 绕向在球面上会被解释成补集）；北界含粤港澳深圳母港
const BOX = { type: 'MultiPoint', coordinates: [[92, -11], [127.5, 26.8], [92, 26.8], [127.5, -11]] };
const LABEL_AT = {
  CHN: [113.8, 24.4],
  VNM: [107.2, 14.6], THA: [100.6, 15.6], MYS: [102.1, 4.4], IDN: [113.8, -1.2], SGP: [103.82, 1.35], PHL: [122.4, 12.2],
};

let cachedFeatures = null;

export async function loadCountries() {
  if (cachedFeatures) return cachedFeatures;
  const res = await fetch('data/countries.json', { cache: 'force-cache' });
  if (!res.ok) throw new Error(`countries.json HTTP ${res.status}`);
  const geo = await res.json();
  cachedFeatures = geo.features || [];
  return cachedFeatures;
}

export function createMiniMap(container, { features, selected = null, counts = {}, onSelect }) {
  const d3 = window.d3;
  if (!container || !d3 || !d3.geoMercator) return { setSelected() {} };

  const projection = d3.geoMercator().fitExtent([[10, 10], [W - 10, H - 14]], BOX);
  const path = d3.geoPath(projection);
  const [[bx0, by0], [bx1, by1]] = [[90, -13], [132, 30]];
  const near = features.filter((f) => {
    const [[x0, y0], [x1, y1]] = d3.geoBounds(f);
    return x1 >= bx0 && x0 <= bx1 && y1 >= by0 && y0 <= by1;
  });

  const isoOf = (f) => f.properties?.iso || f.id;
  const hubSet = new Set(ALL_HUBS);

  container.innerHTML = '';
  const svg = d3.select(container).append('svg')
    .attr('class', 'mm-svg')
    .attr('viewBox', `0 0 ${W} ${H}`)
    .attr('role', 'group')
    .attr('aria-label', '中国母港与东南亚六国缩略选区图，点击板块筛选');

  svg.append('defs').append('clipPath').attr('id', 'mm-frame-clip')
    .append('rect').attr('width', W).attr('height', H).attr('rx', 14);

  svg.append('rect').attr('class', 'mm-sea').attr('width', W).attr('height', H).attr('rx', 14);

  const stage = svg.append('g').attr('clip-path', 'url(#mm-frame-clip)');

  const grat = d3.geoGraticule().step([10, 10]);
  stage.append('path').attr('class', 'mm-grat').attr('d', path(grat()));

  stage.append('g').selectAll('path')
    .data(near.filter((f) => !hubSet.has(isoOf(f))))
    .join('path').attr('class', 'mm-land').attr('d', path);

  const hubs = stage.append('g').selectAll('path')
    .data(near.filter((f) => hubSet.has(isoOf(f)) && isoOf(f) !== 'SGP'))
    .join('path')
    .attr('class', (f) => `mm-six${isoOf(f) === 'CHN' ? ' mm-chn' : ''}`)
    .attr('d', path)
    .attr('data-iso', isoOf)
    .attr('tabindex', 0)
    .attr('role', 'button')
    .attr('aria-label', (f) => `筛选 ${isoOf(f) === 'CHN' ? '中国内地大本营' : COUNTRY_SHORT[isoOf(f)]}`);

  // 深圳总部母港标点 SZX
  const szx = projection([114.06, 22.54]);
  const szDot = stage.append('circle').attr('class', 'mm-six mm-home-dot').attr('cx', szx[0]).attr('cy', szx[1]).attr('r', 5)
    .attr('data-iso', 'CHN').attr('tabindex', 0).attr('role', 'button').attr('aria-label', '筛选 中国内地（深圳母港）');

  const sgp = projection([103.82, 1.35]);
  const sgDot = stage.append('circle').attr('class', 'mm-six mm-sgp').attr('cx', sgp[0]).attr('cy', sgp[1]).attr('r', 5.5)
    .attr('data-iso', 'SGP').attr('tabindex', 0).attr('role', 'button').attr('aria-label', '筛选 新加坡');

  const labels = stage.append('g').attr('class', 'mm-labels').selectAll('g')
    .data(['CHN', ...SIX]).join('g')
    .attr('class', (d) => `mm-label${d === 'CHN' ? ' is-home' : ''}`)
    .attr('data-iso', (d) => d)
    .attr('transform', (d) => {
      const [x, y] = projection(LABEL_AT[d]);
      return d === 'SGP' ? `translate(${x - 2},${y + 18})` : `translate(${x},${y})`;
    });
  labels.append('text').attr('class', 'mm-code').attr('text-anchor', 'middle').attr('y', -2).text((d) => (d === 'CHN' ? 'SZX·CHN' : d));
  labels.append('text').attr('class', 'mm-zh').attr('text-anchor', 'middle').attr('y', 11)
    .text((d) => `${d === 'CHN' ? '母港' : COUNTRY_SHORT[d]}${counts[d] ? ' · ' + counts[d] : ''}`);

  const pick = (iso) => { if (onSelect) onSelect(iso); };
  const bind = (sel, getIso) => {
    sel.on('click', (ev, d) => pick(getIso(d)))
      .on('keydown', (ev, d) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); pick(getIso(d)); } });
  };
  bind(hubs, isoOf);
  bind(szDot, () => 'CHN');
  bind(sgDot, () => 'SGP');
  labels.style('cursor', 'pointer').on('click', (ev, d) => pick(d));

  function setSelected(iso) {
    svg.classed('has-sel', Boolean(iso));
    svg.selectAll('[data-iso]').classed('is-sel', function () { return this.getAttribute('data-iso') === iso; });
  }
  setSelected(selected);
  return { setSelected };
}
