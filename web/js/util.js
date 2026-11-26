// 通用常量、格式化、安全转义、Toast 与复制工具

export const SIX = ['VNM', 'THA', 'MYS', 'IDN', 'SGP', 'PHL'];
export const ALL_HUBS = ['CHN', ...SIX];

export const COUNTRY_ZH = {
  CHN: '中国内地', THA: '泰国', VNM: '越南', IDN: '印度尼西亚', MYS: '马来西亚', SGP: '新加坡', PHL: '菲律宾',
  KHM: '柬埔寨', LAO: '老挝', MMR: '缅甸', BRN: '文莱', USA: '美国', GBR: '英国', FRA: '法国',
};

export const COUNTRY_SHORT = {
  CHN: '中国', THA: '泰国', VNM: '越南', IDN: '印尼', MYS: '马来', SGP: '新加坡', PHL: '菲律宾', KHM: '柬埔寨', LAO: '老挝',
};

// IATA / 城市三字码中文对照（航站板、登机牌、Folio 共用）
export const IATA_ZH = {
  SZX: '深圳', SHA: '上海', CAN: '广州', BJS: '北京', CHN: '中国内地', HKG: '香港',
  PQC: '富国岛', SGN: '胡志明', HAN: '河内', DAD: '岘港', BKK: '曼谷', HKT: '普吉', KUL: '吉隆坡', PEN: '槟城',
  CGK: '雅加达', DPS: '巴厘岛', SIN: '新加坡', MNL: '马尼拉', CEB: '宿务',
  USA: '美国总部', PAR: '巴黎', LON: '伦敦',
};

export const CAMP_LABEL = { global: '国际巨头', sea_local: '东南亚主力', china: '中国出海' };
export const CAMPS = ['global', 'sea_local', 'china'];

export const SIGNAL_TONE = { positive: 'pos', negative: 'neg', mixed: 'mix', neutral: 'neu' };

export const CATEGORY_LABEL = {
  signing: '签约与开业', competitor: '竞品大事件', operating: '经营要素', outbound: '中国酒管出海', market_data: '行业与业绩数据',
};

export function esc(str) {
  if (str == null) return '';
  return String(str)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

export function num(n) {
  return n != null && n !== '' && Number.isFinite(Number(n));
}

export function fmtNum(n, digits = 0) {
  if (!num(n)) return '—';
  return Number(n).toLocaleString('zh-CN', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function fmtWan(n, digits = 1) {
  if (!num(n)) return '—';
  const v = Number(n);
  if (v >= 10000) return `${(v / 10000).toFixed(digits).replace(/\.0$/, '')}万`;
  return v.toLocaleString('zh-CN');
}

export function fmtPct(n, digits = 2, signed = true) {
  if (!num(n)) return '—';
  const v = Number(n);
  return `${signed && v > 0 ? '+' : ''}${v.toFixed(digits)}%`;
}

export function trendTone(n, eps = 0.05) {
  if (!num(n)) return 'neu';
  if (n > eps) return 'up';
  if (n < -eps) return 'down';
  return 'flat';
}

export function fmtDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso).slice(0, 10);
  return `${d.getMonth() + 1}月${d.getDate()}日`;
}

export function countryName(iso, fallback = '') {
  return COUNTRY_ZH[iso] || fallback || iso || '';
}

export function safeUrl(url) {
  if (!url || typeof url !== 'string') return '#';
  try {
    const u = new URL(url, window.location.origin);
    if (u.protocol === 'http:' || u.protocol === 'https:') return u.href;
  } catch (_) { /* 非法链接 */ }
  return '#';
}

export function debounce(fn, ms = 160) {
  let t = 0;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), ms);
  };
}

export function prefersReducedMotion() {
  return Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}

export function isMobile() {
  return window.matchMedia('(max-width: 768px)').matches;
}

// ---------- Toast ----------
let toastTimer = 0;
export function toast(message) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = message;
  el.hidden = false;
  requestAnimationFrame(() => el.classList.add('is-on'));
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.classList.remove('is-on');
    setTimeout(() => { el.hidden = true; }, 260);
  }, 2200);
}

export async function copyText(text, okMsg = '已复制到剪贴板') {
  let ok = false;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      ok = true;
    }
  } catch (_) { ok = false; }
  if (!ok) {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0';
    document.body.appendChild(ta);
    ta.select();
    try { ok = document.execCommand('copy'); } catch (_) { ok = false; }
    ta.remove();
  }
  toast(ok ? okMsg : '复制失败，请手动选择文本');
  return ok;
}

// ---------- 单线图标 ----------
const ICONS = {
  star: '<path d="M12 3.6l2.5 5.2 5.7.8-4.1 4 1 5.7L12 16.6l-5.1 2.7 1-5.7-4.1-4 5.7-.8z"/>',
  copy: '<rect x="8.5" y="8.5" width="11" height="11" rx="2.2"/><path d="M15.5 8.5V6.2a1.7 1.7 0 0 0-1.7-1.7H6.2a1.7 1.7 0 0 0-1.7 1.7v7.6a1.7 1.7 0 0 0 1.7 1.7h2.3"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  plane: '<path d="M10.2 20.5l1.6-6.2-4.9-.2-1.7 2.1H3.6l1.3-4.2-1.3-4.2h1.6l1.7 2.1 4.9-.2-1.6-6.2h2l3.7 6.3 4.5.1c1 0 1.9.9 1.9 1.9s-.9 1.9-1.9 1.9l-4.5.1-3.7 6.3z"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>',
  bookmark: '<path d="M6.5 4h11v16.2L12 16.6l-5.5 3.6z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6l1.4 1.4M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4L6 18M18 6l1.4-1.4"/>',
  moon: '<path d="M20.5 13.2A8.5 8.5 0 1 1 10.8 3.5a6.6 6.6 0 0 0 9.7 9.7z"/>',
  desk: '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M3.5 9.5h17M9 9.5v10"/>',
  ticket: '<path d="M3.5 7.5a1.5 1.5 0 0 1 1.5-1.5h14a1.5 1.5 0 0 1 1.5 1.5v2a2.5 2.5 0 0 0 0 5v2a1.5 1.5 0 0 1-1.5 1.5H5a1.5 1.5 0 0 1-1.5-1.5v-2a2.5 2.5 0 0 0 0-5z"/><path d="M14.5 6.5v11" stroke-dasharray="1.6 2"/>',
  gauge: '<path d="M4 16.5a8 8 0 1 1 16 0"/><path d="M12 16.5l4-5"/><circle cx="12" cy="16.5" r="1.2"/>',
  bubbles: '<circle cx="8.5" cy="14.5" r="4.5"/><circle cx="16.5" cy="8.5" r="3"/><circle cx="17.5" cy="17" r="1.8"/>',
  card: '<rect x="3.5" y="5.5" width="17" height="13" rx="2.2"/><rect x="6.5" y="9" width="4" height="3.2" rx=".6"/><path d="M6.5 15.5h7"/>',
  link: '<path d="M10 14l4-4M8.5 11.5l-2 2a3 3 0 0 0 4.2 4.2l2-2M15.5 12.5l2-2a3 3 0 0 0-4.2-4.2l-2 2"/>',
  external: '<path d="M14 4.5h5.5V10M19.5 4.5L11 13M17 14v4.5a1 1 0 0 1-1 1H5.5a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1H10"/>',
};

export function icon(name, size = 18, cls = '') {
  return `<svg class="ico ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ''}</svg>`;
}

export function campDot(camp) {
  return `<span class="camp-dot camp-${esc(camp || 'global')}" aria-hidden="true"></span>`;
}

export function emptyState(title, hint = '') {
  return `<div class="empty"><p class="empty-t">${esc(title)}</p>${hint ? `<p class="empty-h">${esc(hint)}</p>` : ''}</div>`;
}
