// 全局状态、数据索引、关联检索、剪报收藏本（localStorage）与简报文本生成

import { CAMP_LABEL, IATA_ZH, countryName } from './util.js';

export const state = {
  edition: null,
  catalog: null,
  ledger: null,
  index: null,
  country: null,
  view: 'desk',
};

const maps = { story: new Map(), signing: new Map(), group: new Map(), brand: new Map(), tier: new Map() };

// ---------- 事件总线 ----------
const bus = new EventTarget();
export function emit(name, detail) { bus.dispatchEvent(new CustomEvent(name, { detail })); }
export function on(name, fn) { bus.addEventListener(name, (e) => fn(e.detail)); }

// ---------- 数据装载与索引 ----------
export function setEdition(edition) {
  state.edition = edition;
  maps.story = new Map((edition?.stories || []).map((s) => [s.id, s]));
  maps.signing = new Map();
  for (const s of state.ledger?.items || []) maps.signing.set(s.id, s);
  for (const s of edition?.signings_today || []) maps.signing.set(s.id, s);
}

export function setCatalog(catalog, ledger) {
  state.catalog = catalog;
  state.ledger = ledger;
  maps.group = new Map((catalog?.groups || []).map((g) => [g.id, g]));
  maps.brand = new Map((catalog?.brands || []).map((b) => [b.id, b]));
  maps.tier = new Map((catalog?.tiers || []).map((t) => [t.key, t]));
}

export const storyById = (id) => maps.story.get(id) || null;
export const signingById = (id) => maps.signing.get(id) || null;
export const groupById = (id) => maps.group.get(id) || null;
export const brandById = (id) => maps.brand.get(id) || null;
export const tierByKey = (k) => maps.tier.get(k) || null;

export function stories() {
  return [...(state.edition?.stories || [])].sort((a, b) => (b.importance || 0) - (a.importance || 0));
}
export function signingsToday() { return state.edition?.signings_today || []; }
export function ledgerItems() {
  const items = state.ledger?.items?.length ? state.ledger.items : signingsToday();
  return [...items].sort((a, b) => String(b.date).localeCompare(String(a.date)) || String(a.id).localeCompare(String(b.id)));
}
export function signingForStory(storyId) {
  return signingsToday().find((s) => s.story_id === storyId) || ledgerItems().find((s) => s.story_id === storyId) || null;
}
export function brandsOfGroup(groupId) {
  return (state.catalog?.brands || []).filter((b) => b.group_id === groupId);
}
export function iataZh(code, fallback = '') { return IATA_ZH[code] || fallback || code || ''; }

// ---------- 品牌 ↔ 新闻匹配 ----------
const SUFFIX = /\b(hotels?|resorts?|&|by marriott|by hilton|collection|international)\b/gi;
function brandTokens(brand) {
  const parts = [...String(brand.name_en || '').split('/'), ...String(brand.name_zh || '').split('/')];
  return parts
    .map((p) => p.replace(SUFFIX, ' ').replace(/\s+/g, ' ').trim())
    .filter((p) => p.length >= 2);
}
function textHasToken(text, token) {
  if (!text) return false;
  if (/^[\x00-\x7F]+$/.test(token)) {
    const re = new RegExp(`(^|[^A-Za-z])${token.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}([^A-Za-z]|$)`, 'i');
    return re.test(text);
  }
  return text.includes(token);
}
export function brandNews(brand) {
  const tokens = brandTokens(brand);
  const hit = (txt) => tokens.some((t) => textHasToken(txt, t));
  const st = stories().filter((s) => hit((s.brands || []).join(' / ')));
  const sg = signingsToday().filter((s) => hit(s.brand));
  return { stories: st, signings: sg, count: st.length + sg.length };
}

// ---------- 关联脉络 ----------
export function relatedForStory(story) {
  if (!story) return { stories: [], signings: [] };
  const groups = new Set(story.groups || []);
  const st = stories().filter((s) => s.id !== story.id
    && (s.country_iso === story.country_iso || (s.groups || []).some((g) => groups.has(g))));
  const sg = signingsToday().filter((s) => s.story_id !== story.id
    && (s.country_iso === story.country_iso || groups.has(s.group_id)));
  return { stories: st.slice(0, 5), signings: sg.slice(0, 4) };
}
export function newsForGroup(groupId) {
  return {
    stories: stories().filter((s) => (s.groups || []).includes(groupId)),
    signings: signingsToday().filter((s) => s.group_id === groupId),
  };
}

// ---------- 简报文本 ----------
function srcLine(story) {
  const src = (story.sources || []).map((s) => `${s.name}（${s.tier || '—'}）`);
  return src.length ? `信源：${src.join('；')}` : '';
}

export function storyBrief(story) {
  const d = story.deep_analysis;
  const ed = state.edition?.edition || '';
  const lines = [`【旅界雷达 · ${ed} ${d ? '精读' : '快讯'}】${story.title}`];
  lines.push(`地点：${story.country_zh || ''}${story.city ? ' · ' + story.city : ''}${story.iata_code ? `（${story.iata_code}）` : ''}`);
  lines.push(`导读：${d?.lede || story.summary || ''}`);
  if (story.key_facts?.length) {
    lines.push('要点：');
    story.key_facts.forEach((f, i) => lines.push(`  ${i + 1}. ${f}`));
  }
  if (d?.china_playbook) lines.push(`可执行打法：${d.china_playbook}`);
  else if (story.outbound_angle) lines.push(`出海角度：${story.outbound_angle}`);
  if (d?.risk_redlines) lines.push(`风险红线：${d.risk_redlines}`);
  const sl = srcLine(story);
  if (sl) lines.push(sl);
  return lines.join('\n');
}

export function signingBrief(sg) {
  const lines = [`【签约登机牌】${sg.group_name} · ${sg.brand}`];
  lines.push(`航线：${sg.origin_code || sg.origin_iso || ''} → ${sg.iata_code || ''}（${sg.country_zh} · ${sg.city}）`);
  lines.push(`模式：${sg.deal_model_label || '—'}｜客房：${sg.rooms_text || '未披露'}｜开业：${sg.expected_open || '未披露'}｜合作方：${sg.partner || '未披露'}`);
  if (sg.summary) lines.push(`要点：${sg.summary}`);
  if (sg.source_name) lines.push(`信源：${sg.source_name}`);
  return lines.join('\n');
}

export function insightBrief(ins) {
  return [
    `【出海启示】${ins.title}`,
    `核心研判：${ins.thesis}`,
    `中国酒管可执行动作：${ins.action_for_china}`,
    `风险红线：${ins.risk_watch}`,
  ].join('\n');
}

export function insightById(id) {
  return (state.edition?.outbound_insights || []).find((i) => i.id === id) || null;
}

// ---------- 剪报收藏本 ----------
const CLIP_KEY = 'hradar-clips-v1';
let clips = [];
try { clips = JSON.parse(localStorage.getItem(CLIP_KEY) || '[]'); } catch (_) { clips = []; }
if (!Array.isArray(clips)) clips = [];

function persist() {
  try { localStorage.setItem(CLIP_KEY, JSON.stringify(clips)); } catch (_) { /* 隐私模式 */ }
  emit('clips', clips);
}

export function clipSnapshot(key) {
  const [type, id] = String(key).split(':');
  const ed = state.edition?.edition || '';
  if (type === 'story') {
    const s = storyById(id);
    if (!s) return null;
    return { key, type, id, title: s.title, sub: `${s.category_label || ''} · ${s.country_zh || ''}${s.iata_code ? ' ' + s.iata_code : ''}`, text: storyBrief(s), edition: ed };
  }
  if (type === 'signing') {
    const s = signingById(id);
    if (!s) return null;
    return { key, type, id, title: `${s.group_name} · ${s.brand}`, sub: `签约登机牌 · ${s.origin_code || ''} → ${s.iata_code || ''} · ${s.rooms_text || ''}`, text: signingBrief(s), edition: ed, story_id: s.story_id };
  }
  if (type === 'insight') {
    const s = insightById(id);
    if (!s) return null;
    return { key, type, id, title: s.title, sub: '出海启示', text: insightBrief(s), edition: ed };
  }
  return null;
}

export const clipList = () => clips;
export const isClipped = (key) => clips.some((c) => c.key === key);

export function toggleClip(key) {
  if (isClipped(key)) {
    clips = clips.filter((c) => c.key !== key);
    persist();
    return false;
  }
  const snap = clipSnapshot(key);
  if (!snap) return false;
  clips = [{ ...snap, saved_at: new Date().toISOString() }, ...clips];
  persist();
  return true;
}

export function removeClip(key) { clips = clips.filter((c) => c.key !== key); persist(); }
export function clearClips() { clips = []; persist(); }

export function allClipsBrief() {
  const today = new Date();
  const d = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
  const cn = ['一', '二', '三', '四', '五', '六', '七', '八', '九', '十'];
  const head = [`旅界雷达 · 中国与东南亚酒店剪报简报（共 ${clips.length} 条，整理于 ${d}）`, '━━━━━━━━━━━━'];
  const body = clips.map((c, i) => `${cn[i] || i + 1}、${c.text}\n（版次 ${c.edition || '—'}）`);
  return [...head, ...body.flatMap((b) => [b, ''])].join('\n').trim();
}

export function campLabel(camp) { return CAMP_LABEL[camp] || camp || ''; }
export { countryName };
