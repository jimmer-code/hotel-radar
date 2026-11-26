// 旅界雷达 · 统一数据层（读取 data/ 下的静态 JSON，建立全站索引，零外部依赖）
const BASE = 'data/';

const getJSON = (name) =>
  fetch(BASE + name, { credentials: 'same-origin' }).then((r) => {
    if (!r.ok) throw new Error(`${name} (${r.status})`);
    return r.json();
  });

export const SEA = ['VNM', 'THA', 'MYS', 'IDN', 'SGP', 'PHL'];
export const FOCUS = ['CHN', ...SEA];

export const COUNTRY_ZH = {
  CHN: '中国', VNM: '越南', THA: '泰国', MYS: '马来西亚', IDN: '印度尼西亚',
  SGP: '新加坡', PHL: '菲律宾', LAO: '老挝', KHM: '柬埔寨', MMR: '缅甸',
};
export const isoZh = (iso) => COUNTRY_ZH[iso] || iso;

// 地图国家标签锚点 (lon, lat)
export const COUNTRY_LABEL = {
  CHN: [111.2, 27.2], VNM: [108.6, 15.6], THA: [101.4, 18.4], MYS: [113.6, 2.6],
  IDN: [113.4, -1.6], SGP: [106.3, -0.5], PHL: [123.6, 12.9],
};

// 集团战略飞线目的国落点
export const COUNTRY_ANCHOR = {
  CHN: { lon: 114.0579, lat: 22.5431, code: 'SZX', city: '深圳' },
  VNM: { lon: 106.6602, lat: 10.7626, code: 'SGN', city: '胡志明市' },
  THA: { lon: 100.5018, lat: 13.7563, code: 'BKK', city: '曼谷' },
  MYS: { lon: 101.6869, lat: 3.139, code: 'KUL', city: '吉隆坡' },
  IDN: { lon: 106.8456, lat: -6.2088, code: 'CGK', city: '雅加达' },
  SGP: { lon: 103.8198, lat: 1.3521, code: 'SIN', city: '新加坡' },
  PHL: { lon: 120.9842, lat: 14.5995, code: 'MNL', city: '马尼拉' },
  LAO: { lon: 102.6331, lat: 17.9757, code: 'VTE', city: '万象' },
  KHM: { lon: 104.9282, lat: 11.5564, code: 'PNH', city: '金边' },
};

// 国家小图取景框（无需 d3.geoBounds）
export const COUNTRY_BOX = {
  CHN: { lon0: 100, lon1: 126, lat0: 17, lat1: 38 },
  VNM: { lon0: 101, lon1: 111.5, lat0: 7.5, lat1: 24 },
  THA: { lon0: 96.5, lon1: 106.5, lat0: 5, lat1: 21 },
  MYS: { lon0: 99, lon1: 120, lat0: 0, lat1: 8.5 },
  IDN: { lon0: 94.5, lon1: 128, lat0: -11.5, lat1: 6.5 },
  SGP: { lon0: 101.5, lon1: 106.2, lat0: -0.6, lat1: 3.2 },
  PHL: { lon0: 116.5, lon1: 127.5, lat0: 4.5, lat1: 21 },
};

export const HUBS = [
  { key: 'SZX', lon: 114.0579, lat: 22.5431, label: '深圳', note: '锦江酒店（中国区）总部 · 出海母港' },
  { key: 'SHA', lon: 121.4737, lat: 31.2304, label: '上海', note: '锦江国际集团 · 华住总部' },
];

export const GROUP_ORIGIN = {
  jinjiang: { lon: 114.0579, lat: 22.5431, code: 'SZX', label: '深圳 · 中国区总部' },
  hworld: { lon: 121.4737, lat: 31.2304, code: 'SHA', label: '上海 · 集团总部' },
  btg: { lon: 116.4074, lat: 39.9042, code: 'PEK', label: '北京 · 集团总部' },
  atour: { lon: 121.4737, lat: 31.2304, code: 'SHA', label: '上海 · 集团总部' },
  sunmei: { lon: 120.3826, lat: 36.0671, code: 'TAO', label: '青岛 · 集团总部' },
  dossen: { lon: 113.2644, lat: 23.1291, code: 'CAN', label: '广州 · 集团总部' },
  ascott: { lon: 103.8198, lat: 1.3521, code: 'SIN', label: '新加坡 · 总部' },
  minor: { lon: 100.5018, lat: 13.7563, code: 'BKK', label: '曼谷 · 总部' },
  centara: { lon: 100.5018, lat: 13.7563, code: 'BKK', label: '曼谷 · 总部' },
  dusit: { lon: 100.5018, lat: 13.7563, code: 'BKK', label: '曼谷 · 总部' },
  archipelago: { lon: 106.8456, lat: -6.2088, code: 'CGK', label: '雅加达 · 总部' },
  marriott: { edge: 'east', code: 'USA', label: '美国总部 · 跨太平洋' },
  hilton: { edge: 'east', code: 'USA', label: '美国总部 · 跨太平洋' },
  wyndham: { edge: 'east', code: 'USA', label: '美国总部 · 跨太平洋' },
  hyatt: { edge: 'east', code: 'USA', label: '美国总部 · 跨太平洋' },
  ihg: { edge: 'north', code: 'GBR', label: '英国总部 · 经欧亚大陆' },
  accor: { edge: 'north', code: 'FRA', label: '法国总部 · 经欧亚大陆' },
};

export const CAMP = {
  china: { label: '中国酒管', short: '中资', color: 'var(--china)' },
  global: { label: '国际巨头', short: '国际', color: 'var(--global)' },
  sea_local: { label: '东南亚本土', short: '本土', color: 'var(--local)' },
};

export const CATEGORY = {
  signing: '签约与开业',
  outbound: '中国酒管出海',
  competitor: '竞品大事件',
  operating: '经营要素',
};

export const SIGNAL = {
  positive: { label: '晴', color: 'var(--pos)', icon: 'sun' },
  mixed: { label: '多云', color: 'var(--mix)', icon: 'cloud' },
  negative: { label: '阵雨', color: 'var(--neg)', icon: 'rain' },
};

export const EVIDENCE = { strong: '强证据', moderate: '中等证据', weak: '弱证据' };
export const TREND = { up: '↑ 升温', flat: '→ 持平', new: '★ 新事件', down: '↓ 降温' };

export const ORIGIN_LABEL = {
  USA: '美国总部', SZX: '深圳总部', LON: '伦敦总部', BKK: '曼谷总部',
  PAR: '巴黎总部', SHA: '上海总部', CHN: '中国总部', CAN: '广州总部',
  SIN: '新加坡总部', CGK: '雅加达总部', GBR: '英国总部', FRA: '法国总部',
};

export async function loadCore() {
  const [latest, catalog, ledger] = await Promise.all([
    getJSON('latest.json'),
    getJSON('catalog.json'),
    getJSON('signings.json').catch(() => null),
  ]);
  return buildModel(latest, catalog, ledger);
}

export const loadGeo = () => getJSON('countries.json');

function buildModel(latest, catalog, ledger) {
  const stories = (latest.stories || []).slice().sort((a, b) => (b.importance || 0) - (a.importance || 0));
  const storyById = new Map(stories.map((s) => [s.id, s]));

  // 合并滚动签约台账与当日签约（按 id 去重）
  const signMap = new Map();
  for (const s of (ledger && ledger.items) || []) signMap.set(s.id, s);
  for (const s of latest.signings_today || []) if (!signMap.has(s.id)) signMap.set(s.id, s);
  const signings = [...signMap.values()].sort((a, b) =>
    (b.date || '').localeCompare(a.date || '') || (b.rooms || 0) - (a.rooms || 0) || a.id.localeCompare(b.id));
  const signingById = new Map(signings.map((s) => [s.id, s]));
  const signingsByStory = new Map();
  for (const sg of signings) {
    if (!signingsByStory.has(sg.story_id)) signingsByStory.set(sg.story_id, []);
    signingsByStory.get(sg.story_id).push(sg);
  }

  const groups = (catalog.groups || []).slice();
  const groupById = new Map(groups.map((g) => [g.id, g]));
  const brands = (catalog.brands || []).slice();
  const brandById = new Map(brands.map((b) => [b.id, b]));
  const tiers = (catalog.tiers || []).slice().sort((a, b) => a.order - b.order);
  const tierByKey = new Map(tiers.map((t) => [t.key, t]));

  const dests = new Map((latest.destinations || []).map((d) => [d.iso, d]));
  const op = latest.operating_factors || {};
  const factors = op.factors || [];
  const factorByKey = new Map(factors.map((f) => [f.key, f]));
  const macro = op.macro || {};
  const fx = macro.fx || [];
  const fxByIso = new Map(fx.map((f) => [f.country_iso, f]));
  const insights = latest.outbound_insights || [];
  const insightById = new Map(insights.map((i) => [i.id, i]));
  const corridors = (latest.map_highlights && latest.map_highlights.corridors) || [];

  const storiesByGroup = new Map();
  for (const s of stories) {
    for (const g of s.groups || []) {
      if (!storiesByGroup.has(g)) storiesByGroup.set(g, []);
      storiesByGroup.get(g).push(s);
    }
  }

  const storiesOfGroup = (gid) => storiesByGroup.get(gid) || [];
  const signingsOfGroup = (gid) => signings.filter((s) => s.group_id === gid);
  const storiesOfCountry = (iso) => stories.filter((s) => s.country_iso === iso);
  const signingsOfCountry = (iso) => signings.filter((s) => s.country_iso === iso);

  const rankOf = (key) => {
    const sorted = groups.slice().sort((a, b) => (b[key] || 0) - (a[key] || 0));
    return (gid) => sorted.findIndex((g) => g.id === gid) + 1;
  };
  const ranks = {
    global_rooms: rankOf('global_rooms'),
    global_properties: rankOf('global_properties'),
    pipeline_rooms: rankOf('pipeline_rooms'),
    pipeline_ratio_pct: rankOf('pipeline_ratio_pct'),
  };

  const model = {
    latest, catalog, edition: latest.edition, generatedAt: latest.generated_at,
    summary: latest.summary || {}, sourceHealth: latest.source_health || {},
    stories, storyById, signings, signingById, signingsByStory,
    groups, groupById, brands, brandById, tiers, tierByKey,
    dests, destByIso: dests, factors, factorByKey, factorOverview: op.overview || '',
    macro, fx, fxByIso, insights, insightById, corridors,
    storiesByGroup, storiesOfGroup, signingsOfGroup, storiesOfCountry, signingsOfCountry, ranks,
  };
  model.sites = buildSites(model);
  model.siteById = new Map(model.sites.map((s) => [s.id, s]));
  return model;
}

function buildSites(M) {
  const items = [];
  for (const sg of M.signings) items.push({ type: 'signing', ref: sg, iso: sg.country_iso, lat: sg.lat, lng: sg.lng });
  for (const s of M.stories) items.push({ type: 'story', ref: s, iso: s.country_iso, lat: s.lat, lng: s.lng });
  const sites = [];
  for (const it of items) {
    if (it.lat == null || it.lng == null) continue;
    let site = sites.find((x) => x.iso === it.iso && Math.hypot(x.lat - it.lat, x.lng - it.lng) < 0.7);
    if (!site) { site = { iso: it.iso, lat: it.lat, lng: it.lng, items: [] }; sites.push(site); }
    site.items.push(it);
  }
  for (const site of sites) {
    const st = site.items.filter((i) => i.type === 'story').map((i) => i.ref);
    const sg = site.items.filter((i) => i.type === 'signing').map((i) => i.ref);
    const primary = st[0] || null;
    let city = (primary?.city || sg[0]?.city || '').split(/\s*[\/·]\s*/)[0];
    let code = primary?.iata_code || sg[0]?.iata_code || '';
    if (site.iso === 'CHN') {
      if (site.lat < 26) { city = '深圳'; code = 'SZX'; site.hq = true; }
      else { city = '上海'; code = 'SHA'; }
    }
    if (code === 'CHN') code = 'SZX';
    site.city = city;
    site.code = code;
    site.id = code.toLowerCase() || `site-${sites.indexOf(site)}`;
    site.stories = st;
    site.signings = sg;
    site.heat = Math.max(0, ...site.items.map((i) => i.ref.heat || M.storyById.get(i.ref.story_id)?.heat || 0));
  }
  return sites;
}

export function matchBrand(M, name) {
  const n = String(name || '').toLowerCase().replace(/\s+/g, ' ').trim();
  if (!n) return null;
  for (const b of M.brands) {
    const ens = (b.name_en || '').toLowerCase().split(/\s*\/\s*/);
    const zhs = (b.name_zh || '').toLowerCase().split(/\s*\/\s*/);
    if (ens.some((e) => e && (n === e || n.startsWith(e) || e.startsWith(n))) || zhs.some((z) => z && n.includes(z))) {
      return b;
    }
  }
  return null;
}

export function shortName(zh = '') {
  let s = zh;
  for (let i = 0; i < 2; i++) s = s.replace(/(酒店集团|国际|集团|酒店|数智)$/, '');
  return s || zh;
}

export const esc = (s) =>
  String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export function fmtNum(n) {
  if (n == null) return '—';
  if (n >= 10000) return `${(n / 10000).toFixed(n >= 1e6 ? 0 : 1).replace(/\.0$/, '')}万`;
  return n.toLocaleString('zh-CN');
}

export function fmtTime(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  const t = new Date(d.getTime() + 8 * 3600e3);
  const p = (x) => String(x).padStart(2, '0');
  return `${t.getUTCMonth() + 1}月${t.getUTCDate()}日 ${p(t.getUTCHours())}:${p(t.getUTCMinutes())}`;
}

export const pct = (v, d = 2) =>
  v == null ? '—' : `${v > 0 ? '+' : v < 0 ? '−' : '±'}${Math.abs(v).toFixed(d)}%`;

export function hashStr(s = '') {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
  return h >>> 0;
}
