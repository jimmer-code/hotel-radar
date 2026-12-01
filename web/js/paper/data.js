// 报纸数据层：只读 web/data 下的流水线产物，整理成各版共用的结构 D；不臆造任何数字。
// 每日数据（latest.json）与品牌底库（catalog.json）必需；月报（data/monthly/YYYY-MM.json）可缺，缺时相关栏目不出版。

export const D = {};
// 各版交互状态（切版时保留）
export const UI = { baro: 'all', thermo: null, amt: 100, fx: 'THB', gsort: 'rooms', gcamp: 'all', gpick: 'jinjiang', pkA: 'jinjiang', pkB: 'hworld', mcamp: 'all' };

function get(path) {
  return fetch(path, { credentials: 'same-origin', cache: 'no-cache' }).then((r) => {
    if (!r.ok) throw new Error(`${path} 加载失败（HTTP ${r.status}）`);
    return r.json();
  });
}
const opt = (path) => get(path).catch(() => null);
const prevMonth = (ym) => { let [y, m] = ym.split('-').map(Number); m -= 1; if (!m) { y -= 1; m = 12; } return `${y}-${String(m).padStart(2, '0')}`; };

// 先看 index.json 的月报登记；没有登记时按本期所在月往前找三个月
async function findMonthly(index, edition) {
  const list = index?.monthly || [];
  const entry = list.find((m) => m.month === index.latest_monthly) || list[0];
  if (entry) { const r = await opt(entry.path || `data/monthly/${entry.month}.json`); if (r) return r; }
  let ym = String(edition || '').slice(0, 7);
  if (!/^\d{4}-\d{2}$/.test(ym)) return null;
  for (let i = 0; i < 3; i++, ym = prevMonth(ym)) { const r = await opt(`data/monthly/${ym}.json`); if (r) return r; }
  return null;
}

const FXC = { MYS: 'MYR', IDN: 'IDR', VNM: 'VND', THA: 'THB', SGP: 'SGD', PHL: 'PHP' };
const FXN = { THB: '泰铢', MYR: '林吉特', SGD: '新加坡元', IDR: '印尼盾', VND: '越南盾', PHP: '菲律宾比索' };

function normStory(s) {
  const da = s.deep_analysis || {};
  return { ...s, sources: s.sources || [], key_facts: s.key_facts || [], lede: da.lede, read_minutes: da.read_minutes, china_playbook: da.china_playbook,
    deal_structure: da.deal_structure, competitive_impact: da.competitive_impact, risk_redlines: da.risk_redlines };
}

function normDaily(l) {
  const bj = l.generated_at ? new Date(l.generated_at).toLocaleTimeString('zh-CN', { timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', hour12: false }) : null;
  const stories = (l.stories || []).map(normStory);
  Object.assign(D, {
    edition: l.edition, generated_bj: bj, source_health: l.source_health || {}, headline: l.summary?.headline || '', overview: l.summary?.overview || '',
    metrics: l.summary?.metrics || {}, stories, signings: l.signings_today || [], destinations: l.destinations || [],
    factors: l.operating_factors?.factors || [], insights: l.outbound_insights || [],
  });
}

function normMonthly(m) {
  const mc = m.macro_cost || {}, hist = mc.fx_history?.series || {};
  const rates = Object.fromEntries((mc.policy_rates || []).map((p) => [p.iso, p]));
  const gdp = Object.fromEntries((mc.gdp_growth || []).map((g) => [g.iso, g.actual_latest_pct]));
  const fx = Object.fromEntries((mc.fx_snapshot || []).map((f) => [f.code, { ...f, series: (hist[f.code] || []).map((p) => [p.date, p.usd_rate]), asof: m.cutoff_date }]));
  const cl = m.competitive_landscape || {}, jf = m.jinjiang_focus || {}, ev = m.events_calendar || {}, rr = m.risk_radar || {};
  return {
    fx,
    M: {
      month: m.month, cutoff: m.cutoff_date, overview: m.executive_summary?.overview || '', focus: m.focus_trends || [],
      highlights: m.executive_summary?.key_highlights || [],
      markets: (m.demand_performance?.markets || []).map((x) => ({ ...x, fx: FXC[x.iso], rate: rates[x.iso] || null, gdp: gdp[x.iso] ?? null })),
      watch: m.supply_pipeline?.watchlist_items || [], city_supply: m.supply_pipeline?.city_supply_summary || [],
      tx: m.investment_property?.transactions || [],
      peers: { global: cl.global_groups || [], local: cl.sea_local_groups || [], china: cl.china_peers || [] },
      jj: { overview: jf.overview || '', projects: jf.sea_projects || [], playbook: jf.sea_team_playbook || '' },
      events: ev.items || [], next90: ev.next_90_days?.items || [],
      risks: [...(rr.disruptions || []), ...(rr.regulatory || [])], cost: mc.cost_pressures || [], stress: mc.stress_test_defaults || null,
    },
  };
}

// 汇率：今日数据（destinations）优先，月报快照补币名、美元汇率与历史走势
function mergeFx(monthFx, macroFx) {
  const fx = { ...monthFx };
  // 七日涨跌的实际起止日与数据源（流水线写在 macro.fx 里；旧版次没有就不显示）
  const win = Object.fromEntries((macroFx || []).filter((f) => f.change_7d_from && f.change_7d_to)
    .map((f) => [f.code, `${f.change_7d_from.slice(5)}→${f.change_7d_to.slice(5)} ${f.change_7d_source || ''}`.trim()]));
  D.destinations.forEach((d) => {
    const code = d.fx_code;
    if (!code || code === 'CNY' || d.fx_cny_to_local == null) return;
    fx[code] = { name: FXN[code] || code, series: [], ...fx[code], code, cny_to_local: d.fx_cny_to_local, change_7d_pct: d.fx_7d_pct, asof: D.edition, win: win[code] || null };
  });
  D.fx = fx;
}

// 本周客票：近七天（含本期）各期日报的 signings_today 汇总。每期只收当期首次报道的事件（流水线已按 90 天台账去重），
// 再以 signings.json 台账为准：台账里没有的（已剔除）不出，字段取台账的最新更正版。
const WEEK_DAYS = 7;
const shiftDay = (d, n) => new Date(Date.parse(d + 'T00:00:00Z') + n * 864e5).toISOString().slice(0, 10);
async function loadWeek(index, latest) {
  const from = shiftDay(latest.edition, 1 - WEEK_DAYS);
  const refs = (index?.editions || []).filter((e) => e.edition >= from && e.edition < latest.edition);
  const [ledger, ...past] = await Promise.all([opt('data/signings.json'), ...refs.map((e) => opt(e.path || `data/editions/${e.edition}.json`))]);
  const byId = new Map();
  (ledger?.items || []).forEach((r) => [r.id, ...(r.merged_ids || [])].forEach((id) => byId.set(id, r)));
  const seen = new Set(), rows = [];
  [latest, ...past.filter(Boolean).sort((a, b) => (a.edition < b.edition ? 1 : -1))].forEach((ed) => {
    const sid = Object.fromEntries((ed.stories || []).map((s) => [s.id, s]));
    (ed.signings_today || []).forEach((s) => {
      const r = ledger ? byId.get(s.id) : s;
      if (!r || seen.has(r.id)) return;
      seen.add(r.id);
      rows.push({ ...r, story_id: s.story_id || r.story_id, seen: ed.edition, _story: sid[s.story_id] });
    });
  });
  D.week = { from, to: latest.edition };
  D.signings = rows.map(({ _story, ...r }) => r);
  return rows.map((r) => r._story && { ...normStory(r._story), edition: r.seen }).filter(Boolean);
}

export async function loadPaper() {
  const [index, latest, catalog] = await Promise.all([opt('data/index.json'), get('data/latest.json'), get('data/catalog.json')]);
  normDaily(latest);
  const weekStories = await loadWeek(index, latest);
  const monthly = await findMonthly(index, latest.edition);
  const { fx, M } = monthly ? normMonthly(monthly) : { fx: {}, M: null };
  D.M = M;
  mergeFx(fx, latest.operating_factors?.macro?.fx);
  D.tiers = [...(catalog.tiers || [])].sort((a, b) => a.order - b.order);
  D.groups = catalog.groups || [];
  D.brands = catalog.brands || [];
  D.TZ = Object.fromEntries(D.tiers.map((t) => [t.key, t.label]));
  // 往期客票的原文也要能撕副券读，并入索引（往期故事带 edition，剪报按它写日期）
  D.SID = Object.fromEntries([...weekStories, ...D.stories].map((s) => [s.id, s]));
  D.SIGN = Object.fromEntries(D.signings.map((s) => [s.story_id, s]));
  D.G = Object.fromEntries(D.groups.map((g) => [g.id, g]));
  D.MK = Object.fromEntries((M?.markets || []).map((m) => [m.iso, m]));
  D.ST = [...D.stories].sort((a, b) => (b.importance || 0) - (a.importance || 0));
  // 交互默认值落到真实存在的条目上
  const ids = D.groups.map((g) => g.id);
  if (!ids.includes(UI.gpick)) UI.gpick = ids[0];
  if (!ids.includes(UI.pkA)) UI.pkA = ids[0];
  if (!ids.includes(UI.pkB) || UI.pkB === UI.pkA) UI.pkB = ids.find((x) => x !== UI.pkA);
  const hot = [...D.destinations].sort((a, b) => (b.heat || 0) - (a.heat || 0))[0];
  UI.thermo = hot?.iso || null;
  if (!D.fx[UI.fx]) UI.fx = Object.keys(D.fx)[0] || null;
  return D;
}
