// 第三版 气象·汇市：经营晴雨表（六项经营要素）、市场温度计（今日热度）、外汇兑换水单，月报在时加央行利率、六国行情与成本风险。
import { D, UI } from './data.js';
import { $, $$, esc, fmt, sgn, cut, md, sec, stamp, wxIcon, setPressed, ORD, SCORE, WXL, sigOf } from './util.js';

const avgScore = () => (D.factors.length ? D.factors.reduce((a, f) => a + (SCORE[f.signal] ?? 0), 0) / D.factors.length : 0);
const scoreOf = (k) => (k === 'all' ? avgScore() : SCORE[D.factors.find((f) => f.key === k)?.signal] ?? 0);
const pt = (a, r) => [170 + r * Math.sin((a * Math.PI) / 180), 170 - r * Math.cos((a * Math.PI) / 180)];

function baroSVG() {
  let o = '<circle cx="170" cy="170" r="164" class="bz-ring" stroke-width="2.4"/><circle cx="170" cy="170" r="158" class="bz-ring" stroke-width=".8"/><circle cx="170" cy="170" r="120" class="bz-ring" stroke-width=".6"/>';
  for (let a = -135; a <= 135; a += 3) {
    const m = a % 15 === 0, [x1, y1] = pt(a, m ? 140 : 146), [x2, y2] = pt(a, 154);
    o += `<line class="bz-tick${m ? ' m' : ''}" x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}"/>`;
  }
  // 「多云」中间留一格，指针竖直时从两字之间穿过
  [[-135, '风暴', 'STORMY', 92], [-90, '阴雨', 'RAIN', 96], [0, '多　云', 'CHANGE', 100], [90, '晴', 'FAIR', 96], [135, '大晴', 'VERY DRY', 92]].forEach(([a, zh, en, r]) => {
    const [x, y] = pt(a, r);
    o += `<text class="bz-lab" x="${x.toFixed(1)}" y="${(y + 2).toFixed(1)}">${zh}</text><text class="bz-en" x="${x.toFixed(1)}" y="${(y + 14).toFixed(1)}">${en}</text>`;
  });
  o += '<circle cx="170" cy="170" r="44" class="bz-ring" stroke-width=".6"/><circle cx="170" cy="170" r="40" class="bz-ring" stroke-width=".4" stroke-dasharray="1 2"/>';
  o += '<text class="bz-mk" x="170" y="298">旅界雷达 · 经营晴雨表</text><text class="bz-mk en" x="170" y="311">Est. 2026</text>';
  o += `<g id="refhand" style="transform:rotate(${avgScore() * 90}deg)"><line x1="170" y1="170" x2="170" y2="36" stroke="#9A2818" stroke-width="1.2"/><circle cx="170" cy="40" r="3" fill="#9A2818"/></g>`;
  o += `<g id="needle" style="transform:rotate(-128deg)">
    <path d="M170 34 L175 60 L171.4 62 L172.5 190 L167.5 190 L168.6 62 L165 60 Z" fill="#261C13"/>
    <path d="M170 102 l6 10 l-6 10 l-6 -10 z" fill="#DFCAA3" stroke="#261C13" stroke-width="1.2"/>
    <circle cx="170" cy="204" r="11" fill="none" stroke="#261C13" stroke-width="3"/></g>
    <circle cx="170" cy="170" r="8" fill="#261C13"/><circle cx="170" cy="170" r="3" fill="#DFCAA3"/>`;
  return `<svg viewBox="0 0 340 340" role="img" aria-label="经营晴雨表，六项综合读数${WXL[sigOf(avgScore())]}">${o}</svg>`;
}

function baroReport() {
  if (UI.baro === 'all') {
    const by = (sig) => D.factors.filter((f) => f.signal === sig);
    const counts = ['positive', 'mixed', 'neutral', 'negative'].map((s) => [WXL[s], by(s).length]).filter(([, n]) => n).map(([w, n]) => `${w} ${n}`).join(' · ');
    const list = (sig, w) => (by(sig).length ? `${w}：${by(sig).map((f) => esc(f.label)).join('、')}。` : '');
    return `<b>气象台综合</b><div class="h3 ink-h">${counts}，指针停在「${WXL[sigOf(avgScore())]}」</div><p>${list('positive', '晴')}${list('negative', '阴雨')}红色细针是六项综合读数；点右边任一要素，黑针摆到它的读数。</p>`;
  }
  const f = D.factors.find((x) => x.key === UI.baro);
  return `<b>${esc(f.label)}</b><div class="h3 ink-h">${WXL[f.signal] || '—'} · ${esc(f.signal_label)}</div><p>${esc(f.summary)}</p>`;
}

function thermoSVG(d, i) {
  const top = 16, bot = 176, y = (v) => bot - (Math.max(0, Math.min(100, v || 0)) / 100) * (bot - top);
  let ticks = '';
  for (let v = 0; v <= 100; v += 20) ticks += `<line x1="15" y1="${y(v)}" x2="21" y2="${y(v)}" stroke="#261C13" stroke-width=".8"/><text x="13" y="${y(v) + 3}" text-anchor="end">${v}</text>`;
  return `<svg viewBox="-8 0 58 214" aria-hidden="true">${ticks}<rect class="tube" x="22" y="8" width="12" height="176" rx="6"/><circle class="tube" cx="28" cy="196" r="12"/>
    <rect class="hg" style="--i:${i}" x="25" y="${y(d.heat)}" width="6" height="${bot - y(d.heat) + 14}"/><circle cx="28" cy="196" r="9" class="bulb"/></svg>`;
}
function thermoReport() {
  const d = D.destinations.find((x) => x.iso === UI.thermo);
  if (!d) return '';
  const parts = [`今日相关动态 ${d.stories_count || 0} 篇、签约 ${d.signings_count || 0} 则${d.new_rooms ? `、新增 ${fmt(d.new_rooms)} 间` : ''}`];
  if (d.top_groups?.length) parts.push(`活跃集团：${d.top_groups.map(esc).join('、')}`);
  return `<b>${esc(d.zh)} · ${esc(d.hub_code)}</b><div class="h3 ink-h">热度 ${fmt(d.heat)} · ${esc(d.pulse_label)}</div><p>${parts.join('；')}。${esc(cut(d.market_note, 60))}</p>`;
}

const fxList = () => ORD.map((iso) => D.fx[{ MYS: 'MYR', IDN: 'IDR', VNM: 'VND', THA: 'THB', SGP: 'SGD', PHL: 'PHP' }[iso]]).filter(Boolean);
const fmtOut = (v) => fmt(v, v >= 1000 ? 0 : v >= 10 ? 1 : 3);
function miniSpark(s) {
  if (!s || s.length < 2) return '';
  const v = s.map((p) => p[1]), lo = Math.min(...v), hi = Math.max(...v), w = 96, h = 24;
  const d = v.map((x, i) => `${i ? 'L' : 'M'}${((i * (w - 4)) / (v.length - 1) + 2).toFixed(1)} ${(h - 3 - ((x - lo) / (hi - lo || 1)) * (h - 6)).toFixed(1)}`).join('');
  return `<svg viewBox="0 0 ${w} ${h}" aria-hidden="true"><path d="${d}" fill="none" stroke="#27345C" stroke-width="1.1"/></svg>`;
}
const memoRows = () => fxList().map((f) => `<tr data-fxrow="${f.code}" aria-selected="${UI.fx === f.code}">
    <td>${esc(f.name)} <span class="tag">${f.code}</span></td><td class="r big" data-out="${f.code}">${fmtOut(UI.amt * f.cny_to_local)}</td>
    <td class="r ty">${sgn(f.change_7d_pct, 2)}%</td><td>${miniSpark(f.series)}</td></tr>`).join('');

function fxBig() {
  const f = D.fx[UI.fx];
  if (!f) return '';
  const s = f.series || [], w = 520, h = 210, L = 54, R = 16, T = 18, B = 26;
  if (s.length < 2) return `<div class="h3 ink-h">${esc(f.name)}</div><p class="src">暂无足够的历史汇率数据。</p>`;
  const v = s.map((p) => p[1]), lo = Math.min(...v), hi = Math.max(...v), pad = (hi - lo) * 0.12 || 1, last = v.length - 1;
  const x = (i) => L + (i * (w - L - R)) / last, y = (val) => T + ((hi + pad - val) / (hi - lo + 2 * pad)) * (h - T - B);
  const d = v.map((val, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(val).toFixed(1)}`).join('');
  const dp = v[last] > 1000 ? 0 : 3;
  return `<div class="fxbig"><div class="h3 ink-h">1 美元兑${esc(f.name)}　<span class="num red">${fmt(v[last], dp)}</span><span class="tag">　${md(s[last][0])}</span></div>
  <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(f.name)}对美元走势">
    ${[lo, (lo + hi) / 2, hi].map((g) => `<line class="gl" x1="${L}" x2="${w - R}" y1="${y(g)}" y2="${y(g)}"/><text x="${L - 6}" y="${y(g) + 4}" text-anchor="end">${fmt(g, dp)}</text>`).join('')}
    <path class="ar" d="${d}L${x(last)} ${h - B}L${L} ${h - B}Z"/><path class="ln" d="${d}"/>
    <circle cx="${x(last)}" cy="${y(v[last])}" r="3.5" fill="#9A2818"/>
    ${[0, Math.floor(last / 2), last].map((i) => `<text x="${x(i)}" y="${h - 8}" text-anchor="${i === 0 ? 'start' : i === last ? 'end' : 'middle'}">${md(s[i][0])}</text>`).join('')}
  </svg></div>
  <p class="src">曲线向上表示${esc(f.name)}走弱。${esc(f.note || '')}</p>`;
}

const rateStamp = (r) => (r.change_bps > 0 ? stamp('high', `加息 ${r.change_bps}bp`) : r.change_bps < 0 ? stamp('low', `降息 ${-r.change_bps}bp`) : stamp('low', '按兵不动'));

function memo() {
  const fx = fxList();
  if (!fx.length) return '';
  const asof = [...new Set(fx.map((f) => f.asof).filter(Boolean))].join(' / ');
  const wins = [...new Set(fx.map((f) => f.win).filter(Boolean))];
  return `<div class="row">
    <section class="c7">
      ${sec('外汇兑换水单', '输入人民币金额，六国货币同步折算')}
      <div class="memo">
        <div class="memo-h"><b>外汇兑换水单</b><span>EXCHANGE MEMO · FOR REFERENCE</span><span class="ty">${esc(asof)}</span></div>
        <div class="memo-in"><label for="amt">兑出人民币 CNY</label>
          <span class="amt">¥<input id="amt" inputmode="decimal" autocomplete="off" value="${UI.amt}"></span>
          <span class="pre">${[1, 100, 10000].map((v) => `<button data-amt="${v}" aria-pressed="${UI.amt === v}">¥${v === 10000 ? '1万' : v}</button>`).join('')}</span></div>
        <table class="mt"><thead><tr><th>币种</th><th class="r">兑入金额</th><th class="r">七日</th><th>近期走势</th></tr></thead><tbody>${memoRows()}</tbody></table>
        <p class="memo-note">按 ${esc(asof)} 汇率折算。七日为本币对美元涨跌，正数表示本币走强${wins.length ? `，口径 ${esc(wins.join('；'))}` : ''}。点任一行，右边换成该币走势。</p>
        <div class="memo-stamp grit">旅界雷达<br>仅供参考<br>不作结算</div>
      </div>
    </section>
    <section class="c5 vr">${sec('汇市走势', '月报汇率序列')}<div id="fxBig">${fxBig()}</div></section>
  </div>`;
}

function monthlyRows() {
  const M = D.M, MK = D.MK, rated = M.markets.filter((m) => m.rate);
  return `
  ${rated.length ? `<div class="row"><section class="c12">
    ${sec('央行利率', `有公开政策利率的 ${rated.length} 国`)}
    <div class="rates">${rated.map((m) => `<div class="risk"><div class="top"><span class="h3 ink-h">${esc(m.zh)} <span class="num">${fmt(m.rate.rate_pct, 2)}%</span></span>${rateStamp(m.rate)}</div><div class="tag">${esc(m.rate.rate_name)}</div><p>${esc(m.rate.note || '')}${m.rate.next_meeting_date ? `；下次议息 <span class="num">${md(m.rate.next_meeting_date)}</span>` : ''}</p></div>`).join('')}</div>
  </section></div>` : ''}
  <div class="row"><section class="c12">
    ${sec('六国行情', '入境、目标进度、中国客源与酒店指标 · 各国口径不同，不做跨国排名')}
    <div class="tw"><table class="tt">
      <thead><tr><th>市场</th><th class="r">入境（万人次）</th><th>统计期</th><th class="r">同比</th><th>全年目标进度</th><th class="r">中国客（万）</th><th class="r">中国占比</th><th>酒店指标</th><th class="r">GDP</th></tr></thead>
      <tbody>${ORD.filter((iso) => MK[iso]).map((iso) => { const m = MK[iso], hm = m.hotel_metrics; return `<tr>
        <td>${esc(m.zh)}</td><td class="r n">${m.arrivals_ytd_m == null ? '—' : fmt(m.arrivals_ytd_m * 100)}</td><td><span class="sm">${esc(m.arrivals_period)}</span></td>
        <td class="r n">${m.arrivals_yoy_pct == null ? '未披露' : sgn(m.arrivals_yoy_pct, 1) + '%'}</td>
        <td class="nw">${m.target_progress_pct ? `<span class="bar"><i style="width:${Math.min(100, m.target_progress_pct)}%"></i></span> <span class="n">${fmt(m.target_progress_pct, 1)}%</span><span class="sm">目标 ${fmt(m.arrivals_target_m * 100)} 万</span>` : '<span class="sm">无同口径目标</span>'}</td>
        <td class="r n">${m.china_arrivals_m ? fmt(m.china_arrivals_m * 100) : '—'}</td><td class="r n">${m.china_share_pct ? fmt(m.china_share_pct, 1) + '%' : '—'}</td>
        <td>${hm ? `入住率 <span class="n">${fmt(hm.occupancy_pct, 1)}%</span>${hm.adr ? ` · ADR <span class="n">${fmt(hm.adr, 0)}</span>` : ''}${hm.revpar ? ` · RevPAR <span class="n">${fmt(hm.revpar, 0)}</span>` : ''}<span class="sm">${esc(hm.period)} · ${esc(hm.scope)}</span>` : '<span class="sm">本期无公开口径</span>'}</td>
        <td class="r n">${m.gdp ? fmt(m.gdp, 2) + '%' : '—'}</td></tr>`; }).join('')}</tbody>
      <tfoot><tr><td colspan="9">GDP 为世界银行最新年度实际增速。月报数据截至 ${esc(M.cutoff)}。</td></tr></tfoot>
    </table></div>
  </section></div>
  <div class="row">
    <section class="c4">${sec('成本压力', '月报')}
      <div class="stack">${M.cost.map((c) => `<div class="risk"><div class="top"><span class="h3 ink-h">${esc(c.label)}</span>${stamp(c.severity)}</div><p>${esc(c.summary)}</p><div class="tag">涉及：${(c.markets || []).map((i) => MK[i]?.zh || i).join('、')}</div></div>`).join('')}</div></section>
    <section class="c4 vr">${sec('风险警报', `${M.risks.length} 条`)}
      <div class="stack">${M.risks.map((r) => `<div class="risk"><div class="top"><span class="h3 ink-h">${esc(r.type_label)} · ${esc(r.region)}</span>${stamp(r.severity)}</div><p>${esc(r.summary)}</p><p class="act"><b>应对</b>　${esc(r.action)}</p></div>`).join('')}</div></section>
    <section class="c4 vr">${sec('九十日行事历', M.next90[0] ? `${md(M.next90[0].date)} 起` : '')}
      <ul class="cal">${M.next90.map((e) => { const [, m, d] = e.date.split('-'); return `<li><div class="d"><b>${+d}</b><span>${+m} 月</span></div><div><div class="t">${esc(e.title)}</div><p>${esc(e.implication)}</p></div></li>`; }).join('')}</ul>
      ${M.events.length ? `<div class="kick sub-h">本月活动</div>
      <ul class="mini">${M.events.map((e) => `<li><span>${esc(e.title)}</span><span class="tag">${esc(e.country_zh)} · ${e.status === 'completed' ? '已结束' : '进行中'}</span></li>`).join('')}</ul>` : ''}</section>
  </div>`;
}

export function render() {
  const sig = sigOf(avgScore());
  return `
  <div class="row">
    <section class="c7">
      ${sec('经营晴雨表', '六项经营要素 · 点要素看指针')}
      ${D.factors.length ? `<div class="baro"><div>${baroSVG()}</div>
        <div><div class="blist">
          <button data-baro="all" aria-pressed="${UI.baro === 'all'}"><span>${wxIcon(sig)}</span><span>六项综合</span><span class="tag">红针</span></button>
          ${D.factors.map((f) => `<button data-baro="${f.key}" aria-pressed="${UI.baro === f.key}"><span>${wxIcon(f.signal)}</span><span>${esc(f.label)}</span><span class="tag">${WXL[f.signal] || '—'}</span></button>`).join('')}
        </div><div class="report" id="baroRep">${baroReport()}</div></div>
      </div>` : '<p class="empty">今日暂无经营要素读数。</p>'}
    </section>
    <section class="c5 vr">
      ${sec('市场温度计', '据今日新闻热度 · 点温度计看详情')}
      <div class="thermo" id="thermo">${D.destinations.map((d, i) => `<button data-thermo="${d.iso}" aria-pressed="${UI.thermo === d.iso}" aria-label="${esc(d.zh)} 热度 ${fmt(d.heat)}"><span class="v">${fmt(d.heat)}</span>${thermoSVG(d, i)}<span>${esc(String(d.zh).replace('中国内地', '中国').replace('印度尼西亚', '印尼'))}</span></button>`).join('')}</div>
      <div class="report" id="thermoRep">${thermoReport()}</div>
    </section>
  </div>
  ${memo()}
  ${D.M ? monthlyRows() : ''}`;
}

// 晴雨表指针从「风暴」摆到读数，温度计水银升起
export function mounted() {
  const n = $('#needle');
  if (n) n.style.transform = `rotate(${scoreOf(UI.baro) * 90}deg)`;
  $('#thermo')?.classList.add('on');
}

function updMemo() {
  fxList().forEach((f) => { const el = $(`[data-out="${f.code}"]`); if (el) el.textContent = fmtOut(UI.amt * f.cny_to_local); });
}

export function onClick(t) {
  const bz = t.closest('[data-baro]');
  if (bz) { UI.baro = bz.dataset.baro; setPressed('data-baro', UI.baro); $('#needle').style.transform = `rotate(${scoreOf(UI.baro) * 90}deg)`; $('#baroRep').innerHTML = baroReport(); return true; }
  const th = t.closest('[data-thermo]');
  if (th) { UI.thermo = th.dataset.thermo; setPressed('data-thermo', UI.thermo); $('#thermoRep').innerHTML = thermoReport(); return true; }
  const am = t.closest('[data-amt]');
  if (am) { UI.amt = +am.dataset.amt; $('#amt').value = UI.amt; setPressed('data-amt', UI.amt); updMemo(); return true; }
  const fr = t.closest('[data-fxrow]');
  if (fr) { UI.fx = fr.dataset.fxrow; $$('[data-fxrow]').forEach((r) => r.setAttribute('aria-selected', String(r.dataset.fxrow === UI.fx))); $('#fxBig').innerHTML = fxBig(); return true; }
  return false;
}

export function onInput(t) {
  if (t.id !== 'amt') return;
  const v = parseFloat(t.value.replace(/[^\d.]/g, ''));
  UI.amt = Number.isFinite(v) ? v : 0;
  setPressed('data-amt', UI.amt);
  updMemo();
}
