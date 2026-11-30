// 报纸各版共用的小工具与小部件：格式化、中文日期、大写金额、天气图标、印章、栏目头。

export const $ = (s, root = document) => root.querySelector(s);
export const $$ = (s, root = document) => [...root.querySelectorAll(s)];
export const RM = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

export const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
export const fmt = (n, d = 0) => (n == null || Number.isNaN(Number(n)) ? '—' : Number(n).toLocaleString('zh-CN', { minimumFractionDigits: d, maximumFractionDigits: d }));
export const sgn = (n, d = 1) => (n == null ? '—' : (n > 0 ? '+' : n < 0 ? '−' : '±') + fmt(Math.abs(n), d));
export const cut = (s, n) => (!s ? '' : s.length > n ? s.slice(0, n).replace(/[，、；：,.。]$/, '') + '……' : s);
export const wan = (n) => (n >= 1e6 ? fmt(n / 1e4, 0) : fmt(n / 1e4, 1));

const CN = '〇一二三四五六七八九';
export const cnN = (n) => (n < 10 ? CN[n] : n === 10 ? '十' : n < 20 ? '十' + CN[n % 10] : CN[Math.floor(n / 10)] + '十' + (n % 10 ? CN[n % 10] : ''));
export const cnDate = (iso) => { const [y, m, d] = iso.split('-').map(Number); return `${String(y).split('').map((c) => CN[c]).join('')}年${cnN(m)}月${cnN(d)}日`; };
export const cnMonth = (ym) => `${cnN(Number(ym.split('-')[1]))}月`;
export const week = (iso) => { const [y, m, d] = iso.split('-').map(Number); return '星期' + '日一二三四五六'[new Date(Date.UTC(y, m - 1, d)).getUTCDay()]; };
export const md = (iso) => { const p = String(iso).split('-'); return `${+p[1]}月${+p[2]}日`; };

// 金额大写：交易券券面用
const DX = '零壹贰叁肆伍陆柒捌玖', U4 = ['仟', '佰', '拾', ''];
function sec4(n) {
  let s = '', z = false;
  [Math.floor(n / 1000) % 10, Math.floor(n / 100) % 10, Math.floor(n / 10) % 10, n % 10].forEach((v, i) => {
    if (!v) { if (s) z = true; } else { if (z) { s += '零'; z = false; } s += DX[v] + U4[i]; }
  });
  return s;
}
export function daxie(n) {
  n = Math.round(n);
  if (!n) return '零';
  const yi = Math.floor(n / 1e8), w = Math.floor((n % 1e8) / 1e4), g = n % 1e4;
  let s = '';
  if (yi) s += daxie(yi) + '亿';
  if (w) s += (yi && w < 1000 ? '零' : '') + sec4(w) + '万';
  if (g) s += ((yi || w) && g < 1000 ? '零' : '') + sec4(g);
  return s;
}

export const ORD = ['MYS', 'IDN', 'VNM', 'THA', 'SGP', 'PHL'];
export const SHORT = { MYS: '马', IDN: '印', VNM: '越', THA: '泰', SGP: '新', PHL: '菲' };
export const CAMP = { global: '国际巨头', sea_local: '东南亚本土', china: '中国出海' };
export const CAMPS = { global: '国际', sea_local: '本土', china: '中资' };
export const CAMPEN = { global: 'GLOBAL MAJOR', sea_local: 'ASEAN LOCAL', china: 'CHINA CORRIDOR' };
export const TREND = { new: '新', up: '升温', flat: '持平', down: '降温' };
export const CLS = { luxury: 'F', upper_upscale: 'C', upscale: 'W', midscale: 'Y', economy: 'E', lifestyle: 'L', serviced_apt: 'S' };
export const SCORE = { positive: 1, mixed: 0, neutral: 0, negative: -1 };
export const WXL = { positive: '晴', mixed: '多云', neutral: '阴', negative: '阴雨' };
export const sigOf = (v) => (v > 0.33 ? 'positive' : v < -0.33 ? 'negative' : 'mixed');
export const groupName = (n) => (n && n !== 'unknown' ? n : '集团未披露');

export function wxIcon(sig) {
  const sun = (cx, cy, r) => `<circle cx="${cx}" cy="${cy}" r="${r}"/>` + [0, 45, 90, 135, 180, 225, 270, 315].map((a) => `<line x1="${cx}" y1="${cy - r - 4}" x2="${cx}" y2="${cy - r - 1.6}" transform="rotate(${a} ${cx} ${cy})"/>`).join('');
  const cloud = (y) => `<path d="M6.5 ${y}h11a3.5 3.5 0 0 0 .2-7 5 5 0 0 0-9.5 1.3A2.9 2.9 0 0 0 6.5 ${y}z" style="fill:var(--kraft)"/>`;
  const body = sig === 'positive' ? sun(12, 12, 4.2)
    : sig === 'mixed' ? sun(9, 8.5, 3) + cloud(18)
    : sig === 'neutral' ? cloud(17)
    : cloud(15) + '<line x1="8.5" y1="17.5" x2="7.5" y2="21"/><line x1="12.5" y1="17.5" x2="11.5" y2="21"/><line x1="16.5" y1="17.5" x2="15.5" y2="21"/>';
  return `<svg class="wx" viewBox="0 0 24 24" aria-hidden="true">${body}</svg>`;
}

export const stamp = (sev, txt) => `<span class="stamp grit${sev === 'high' ? '' : ' ink'}">${txt || (sev === 'high' ? '高风险' : sev === 'medium' ? '中风险' : '留意')}</span>`;
export const sec = (t, sub) => `<div class="sh"><b>${t}</b>${sub ? `<span>${sub}</span>` : ''}</div>`;
const where = (s) => `${esc(s.country_zh || '')}${s.city ? '·' + esc(s.city) : ''}`;
export const kick = (s) => `<div class="kick"><span class="cat">【${esc(s.category_label)}】</span>${where(s)}　<span class="trend${s.heat_trend === 'flat' ? ' flat' : ''}">${TREND[s.heat_trend] || ''}</span></div>`;
export const srcLine = (s) => `<div class="src">来源：${s.sources.map((x) => `${esc(x.name)}（${esc(x.tier)}）`).join('、') || '—'}　重要度 <span class="num">${s.importance ?? '—'}</span></div>`;
export const dateline = (s) => { const p = (s.city || s.country_zh || '').split(' / ')[0]; return p ? `〔${esc(p)}〕` : ''; };

// 客票目的地：取第一个城市，多城加「等」，城市已带国名时不重复
const CSHORT = { 印度尼西亚: '印尼', 中国内地: '中国' };
export function place(s) {
  const cn = CSHORT[s.country_zh] || s.country_zh || '';
  if (!s.city) return cn || '未披露';
  const parts = s.city.split(/\s*\/\s*|及/), c = parts[0];
  return (c.startsWith(cn) ? c : `${cn}·${c}`) + (parts.length > 1 ? '等' : '');
}

// 客票防伪底纹：几组交错正弦线
export function guilloche(color) {
  const w = 360, h = 120;
  let paths = '';
  for (let k = 0; k < 9; k++) {
    let d = '';
    for (let x = 0; x <= w; x += 4) d += (x ? 'L' : 'M') + x + ' ' + (h / 2 + Math.sin((x / w) * Math.PI * 4 + k * 0.7) * h * 0.32 * Math.cos((x / w) * Math.PI * 2 + k * 0.35)).toFixed(1);
    paths += `<path d='${d}'/>`;
  }
  return `url("data:image/svg+xml;utf8,${encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' width='${w}' height='${h}'><g fill='none' stroke='${color}' stroke-width='.55' opacity='.5'>${paths}</g></svg>`)}")`;
}

// 客房榜图示：一座小楼 = 10 万间。写进 style 属性，所以外层用单引号、SVG 内用双引号（编码成 %22）
export const ICON = (c) => `url('data:image/svg+xml;utf8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="15" height="16" viewBox="0 0 15 16"><path d="M1 16V5l6-3.6L13 5v11z" fill="${c}"/><g fill="#DFCAA3"><rect x="3" y="6" width="2.2" height="2.2"/><rect x="8.8" y="6" width="2.2" height="2.2"/><rect x="3" y="10" width="2.2" height="2.2"/><rect x="8.8" y="10" width="2.2" height="2.2"/><rect x="6" y="13" width="2" height="3"/></g></svg>`)}')`;

export const setPressed = (attr, val) => $$(`[${attr}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(attr) === String(val))));
