// 通用格式化、常量与安全转义工具

export const SEA_ISOS = new Set([
  'THA', 'VNM', 'IDN', 'MYS', 'SGP', 'PHL', 'KHM', 'LAO', 'MMR', 'BRN', 'TLS',
]);

export const COUNTRY_ZH = {
  THA: '泰国',
  VNM: '越南',
  IDN: '印度尼西亚',
  MYS: '马来西亚',
  SGP: '新加坡',
  PHL: '菲律宾',
  KHM: '柬埔寨',
  LAO: '老挝',
  MMR: '缅甸',
  BRN: '文莱',
  CHN: '中国',
  JPN: '日本',
  KOR: '韩国',
  IND: '印度',
  AUS: '澳大利亚',
  USA: '美国',
  GBR: '英国',
  FRA: '法国',
  ARE: '阿联酋',
};

export const CAMP_LABEL = {
  global: '国际巨头',
  sea_local: '东南亚主力',
  china: '中国出海',
};

export const DEAL_MODEL_LABEL = {
  new_build: '新建',
  conversion: '翻牌转换',
  franchise: '特许加盟',
  management: '委托管理',
  jv: '合资合作',
  partnership: '战略合作',
  undisclosed: '未披露',
};

export const SIGNAL_CLASS = {
  positive: 'status-pos',
  negative: 'status-neg',
  mixed: 'status-mix',
  neutral: 'status-neu',
};

export function clamp(val, min, max) {
  return Math.max(min, Math.min(max, val));
}

export function esc(str) {
  if (str == null) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function fmtNum(n) {
  if (n == null || !Number.isFinite(Number(n))) return '-';
  return Number(n).toLocaleString('zh-CN');
}

export function fmtWan(n) {
  if (n == null || !Number.isFinite(Number(n))) return '-';
  const num = Number(n);
  if (num >= 10000) {
    return `${(num / 10000).toFixed(1)}万`;
  }
  return num.toLocaleString('zh-CN');
}

export function fmtSignedPct(n, digits = 2) {
  if (n == null || !Number.isFinite(Number(n))) return '-';
  const num = Number(n);
  const sign = num > 0 ? '+' : '';
  return `${sign}${num.toFixed(digits)}%`;
}

export function fmtShortTime(isoStr) {
  if (!isoStr) return '';
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return String(isoStr).slice(0, 10);
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const dd = String(d.getDate()).padStart(2, '0');
  const hh = String(d.getHours()).padStart(2, '0');
  const mi = String(d.getMinutes()).padStart(2, '0');
  return `${mm}-${dd} ${hh}:${mi}`;
}

export function countryName(iso, fallback = '') {
  return COUNTRY_ZH[iso] || fallback || iso || '';
}

export function prefersReducedMotion() {
  return Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}

export function safeUrl(url) {
  if (!url || typeof url !== 'string') return '#';
  try {
    const parsed = new URL(url, window.location.origin);
    if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
      return parsed.href;
    }
  } catch (_) {}
  return '#';
}
