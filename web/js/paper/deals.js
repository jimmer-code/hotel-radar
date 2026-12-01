// 第二版 签约·交易：签约印成老客票（撕副券读全文），资产交易印成交易券（点券翻面），另有开业时刻表、城市在建榜与竞品动向。
import { D } from './data.js';
import { esc, fmt, cut, sec, stamp, place, groupName, daxie, CAMP, CAMPEN, CLS } from './util.js';

function ticket(s, i) {
  const st = D.SID[s.story_id] || {}, camp = s.group_camp in CAMP ? s.group_camp : 'global';
  const no = String(s.id || '').replace(/^sg-20/, 'HR-'), cls = CLS[s.tier] || 'Y';
  const from = st.origin_city || s.origin_code || '待核实', tier = st.sources?.[0]?.tier || '—';
  const rot = [-0.5, 0.4, -0.25, 0.55, -0.4, 0.3, -0.3][i % 7];
  const deep = st.deal_structure || st.competitive_impact || st.china_playbook;
  const endorse = `业主 ${s.partner || '待核实'} · ${s.deal_model_label || '模式待核实'}`;
  return `<article class="tk" style="--rot:${rot}deg" data-camp="${camp}">
    <div class="tk-main">
      <div class="tk-band"><span>● ${CAMPEN[camp]} · ${CAMP[camp]}</span><span>${esc(s.action_label)}</span></div>
      <div class="tk-head"><b>签约客票</b><span>DEAL TICKET · 旅界雷达</span><span class="ty">№ ${esc(no)}</span></div>
      <div class="tk-route">
        <div><i>自 FROM · 发起方总部</i><b>${esc(from)}</b><code>${esc(s.origin_code || '—')}</code></div>
        <div class="tk-fly"><svg viewBox="0 0 92 16" aria-hidden="true"><line x1="2" y1="9" x2="90" y2="9" stroke-dasharray="3 3"/><path d="M40 9l-5-5h3l6 5-6 5h-3z" class="plane"/></svg>${esc(String(s.date || '').slice(5).replace('-', '/'))}</div>
        <div class="r"><i>至 TO · 落地市场</i><b title="${esc(s.country_zh)} · ${esc(s.city)}">${esc(place(s))}</b><code>${esc(s.iata_code || '—')}</code></div>
      </div>
      <div class="tk-grid">
        <div><i>旅客 / GROUP</i><b>${esc(groupName(s.group_name))}</b></div>
        <div class="w2"><i>承运品牌 / BRANDS</i><b title="${esc(s.brand)}">${esc(s.brand || '品牌待核实')}</b></div>
        <div><i>舱位 / CLASS</i><b><span class="ty">${cls}</span> ${esc(s.tier_label || D.TZ[s.tier] || '')}</b></div>
        <div><i>客房 / ROOMS</i><b class="ty">${s.rooms ? fmt(s.rooms) : '房量待核实'}</b></div>
        <div><i>件数 / PCS</i><b>${s.properties_count ? s.properties_count + ' 家' : '—'}</b></div>
        <div><i>开业 / VALID</i><b class="ty">${esc(s.expected_open || '待定')}</b></div>
        <div class="w2"><i>签注 / ENDORSEMENTS</i><b title="${esc(endorse)}">${esc(endorse)}</b></div>
      </div>
      <div class="tk-stamp grit"><span>已核验</span><b>${esc(tier)}</b><small>${esc(s.source_name)}</small></div>
    </div>
    <div class="tk-stub">
      <div class="tk-band"><span>乘机联 · COUPON 1</span></div>
      <i>至 TO</i><code class="tk-iata">${esc(s.iata_code || '—')}</code>
      <div class="tk-sm">${esc(place(s))}</div>
      <div class="tk-sm"><span class="ty">${cls}</span> 舱 · ${s.rooms ? `<span class="ty">${fmt(s.rooms)}</span> 间` : '房量待核实'}</div>
      ${s.seen ? `<div class="tk-sm">本报收录 <span class="ty">${esc(s.seen.slice(5).replace('-', '/'))}</span></div>` : ''}
      <div class="tk-serial ty">${esc(no.replace(/-/g, ' '))}</div>
      ${D.SID[s.story_id] ? `<button class="tk-tear" data-tear="${esc(s.story_id)}" aria-label="撕下副券，阅读这一笔签约的全文">撕下副券 ${deep ? '读拆解' : '读全文'}</button>` : ''}
    </div>
  </article>`;
}

function notice() {
  const ss = D.signings, rooms = ss.reduce((a, s) => a + (s.rooms || 0), 0), by = (c) => ss.filter((s) => s.group_camp === c).length;
  return `<div class="tk-notice${ss.length % 2 ? '' : ' wide'}">
    <b>售票处告示</b>
    <div class="tk-sum"><span>本栏 <b>${ss.length}</b> 张客票</span><span>合计 <b>${fmt(rooms)}</b> 间可核验客房</span></div>
    <div class="tk-sum"><span>国际 <b>${by('global')}</b></span><span>中资 <b>${by('china')}</b></span><span>本土 <b>${by('sea_local')}</b></span><span>其中翻牌 <b>${ss.filter((s) => s.action === 'conversion' || s.deal_model === 'conversion').length}</b></span></div>
    <p>舱位代号：${D.tiers.filter((t) => CLS[t.key]).map((t) => `<span class="ty">${CLS[t.key]}</span> ${esc(t.label)}`).join(' · ')}</p>
    <p>客房数待核实的签约不计入合计。撕下副券，读这一笔签约的原文要点与出海启示。</p>
  </div>`;
}

const CPC = [['#D6E0C7', '#35553A'], ['#EBD0C6', '#7A2E22'], ['#CBD7DF', '#2B4A63'], ['#EADAAB', '#6A4C12']];
const CUR = { THB: '泰铢', SGD: '新元', MYR: '令吉', USD: '美元', IDR: '印尼盾', VND: '越南盾', PHP: '比索' };
function coupon(t, i) {
  const [bg, ink] = CPC[i % 4], yr = String(t.date || D.M.month).slice(0, 4);
  const over = /逾/.test(t.deal_value_display || ''), hasLocal = t.deal_value_local > 0;
  const face = hasLocal ? (over ? '逾' : '') + daxie(t.deal_value_local) : (t.deal_value_display || '金额未披露');
  const fs = Math.min(26, Math.floor(150 / face.length)), city = String(t.city || t.country_zh || '').replace(/（.*?）/, '');
  return `<button class="cp" data-cp style="--cpbg:${bg};--cpink:${ink}" aria-label="${esc(t.property_name)} 交易券，点击翻面">
    <span class="cp-card">
      <span class="cp-f">
        <span class="cp-orn l">❖</span><span class="cp-orn r">❖</span>
        <span class="cp-top">旅界雷达 · 交易券</span><span class="cp-yr">${yr.split('').map((c) => '〇一二三四五六七八九'[c]).join('')}年度 · ${esc(t.deal_type_label || '资产交易')}</span>
        <span class="cp-face" style="font-size:${fs}px">${esc(face)}</span><span class="cp-unit">${hasLocal ? esc(CUR[t.currency] || t.currency) : '　'}</span>
        <span class="cp-name">${esc(t.property_name)}</span>
        <span class="cp-foot"><span>${esc(city)} 通用</span><span class="ty">№ ${esc(D.M.month.replace('-', '').slice(2))}${String(i + 1).padStart(2, '0')}</span></span>
      </span>
      <span class="cp-b">
        <span class="cp-top c">券　背</span>
        ${t.deal_value_usd_m ? `<span>折合约 <b class="ty">US$${fmt(t.deal_value_usd_m, 1)}M</b></span>` : ''}
        ${t.buyer ? `<span>买方：${esc(t.buyer)}</span>` : ''}${t.seller ? `<span>卖方：${esc(t.seller)}</span>` : ''}
        <span>${esc(cut(t.conversion_note || t.summary, 50))}</span>
        <span class="cp-src">来源：${esc(t.source_name)}${t.conversion_lead ? ' · 有翻牌线索' : ''}</span>
      </span>
    </span></button>`;
}

function openKey(s) {
  if (!s) return '9999';
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
  if (/^\d{4}-\d{2}$/.test(s)) return s + '-28';
  const q = s.match(/(\d{4})\s*Q(\d)/); if (q) return `${q[1]}-${String(q[2] * 3).padStart(2, '0')}-30`;
  const h = s.match(/(\d{4})\s*H(\d)/); if (h) return `${h[1]}-${h[2] === '1' ? '06' : '12'}-30`;
  const y = s.match(/(\d{4})年(\d+)月/); if (y) return `${y[1]}-${y[2].padStart(2, '0')}-15`;
  return '9998';
}
const JJS = { opened: '已开业', signed: '已签约', announced: '已发布' };

function monthlyRows() {
  const M = D.M;
  const rows = [
    ...M.watch.map((w) => ({ open: w.expected_open_label || w.expected_open || '待定', key: openKey(w.expected_open), name: w.hotel_name, group: w.group_name, city: `${w.country_zh}·${w.city}`, tier: D.TZ[w.tier], rooms: w.rooms, status: w.status_label, note: w.progress_note, jj: false })),
    ...M.jj.projects.map((p) => ({ open: p.timeline, key: openKey(p.timeline), name: p.hotel_name, group: '锦江国际', city: `${p.country_zh}·${p.city}`, tier: p.brand, rooms: p.rooms, status: JJS[p.status] || p.status, note: p.summary, jj: true })),
  ].sort((a, b) => a.key.localeCompare(b.key));
  const cs = M.city_supply, maxR = Math.max(1, ...cs.map((c) => c.rooms || 0));
  return `
  <div class="row">
    <section class="c8">
      ${sec('开业时刻表', `月报观察名单 ${M.watch.length} 项 + 锦江项目 ${M.jj.projects.length} 项 · 按开业时间`)}
      <div class="tw"><table class="tt">
        <thead><tr><th>预计开业</th><th>酒店</th><th>集团</th><th>城市</th><th>档次 / 品牌</th><th class="r">客房</th><th>状态</th></tr></thead>
        <tbody>${rows.map((r) => `<tr class="${r.jj ? 'jj' : ''}"><td class="n">${esc(r.open)}</td><td>${esc(r.name)}${r.note ? `<span class="sm">${esc(cut(r.note, 40))}</span>` : ''}</td><td>${esc(r.group)}</td><td>${esc(r.city)}</td><td>${esc(r.tier || '')}</td><td class="r n">${r.rooms ? fmt(r.rooms) : '—'}</td><td>${r.status === '已开业' ? stamp('high', '已开业') : `<span class="tag ink2">${esc(r.status)}</span>`}</td></tr>`).join('')}</tbody>
        <tfoot><tr><td colspan="7">「日期待核实」表示集团尚未公布开业时间；锦江项目以浅底红线标出。数据截至 ${esc(M.cutoff)}。</td></tr></tfoot>
      </table></div>
    </section>
    <aside class="c4 vr stack">
      ${M.tx.length ? `<section>${sec('交易券', `${M.tx.length} 宗资产交易 · 点券翻面`)}
        <div class="cps">${M.tx.map(coupon).join('')}</div>
        <div class="cp-hint">券面是交易额的大写金额；翻到背面看折合美元、买卖双方和翻牌线索。</div>
      </section>` : ''}
      ${cs.length ? `<section>${sec('城市在建榜', '观察名单客房数')}
        ${cs.map((c) => `<div class="hbar"><span>${esc(String(c.city).replace('新加坡·', ''))}</span><span class="b${c.dominant_tier === '奢华' ? ' lux' : ''}" style="width:${((c.rooms / maxR) * 100).toFixed(1)}%"></span><span class="r num">${fmt(c.rooms)}</span></div>`).join('')}
        <div class="src">实心 = 以奢华为主；斜线 = 其他档次。</div>
      </section>` : ''}
    </aside>
  </div>
  <div class="row">
    ${[['国际集团', M.peers.global], ['东南亚本土', M.peers.local], ['中资同行', M.peers.china]].map(([t, arr], i) => `<section class="c4${i ? ' vr' : ''}">
      ${sec('竞品动向', t)}
      <div class="stack">${arr.map((g) => `<div><div class="h3 ink-h">${esc(g.group_name)}</div><p class="body peer">${esc(g.latest_moves)}</p>${g.entry_model ? `<div class="tag">进入方式：${esc(g.entry_model)}</div>` : ''}</div>`).join('')}</div>
    </section>`).join('')}
  </div>`;
}

export function render() {
  return `
  <div class="row"><section class="c12">
    ${sec('本周签约客票', `${D.week.from.slice(5).replace('-', '/')}—${D.week.to.slice(5).replace('-', '/')} 收录 · ${D.signings.length} 张 · 新收录在前 · 撕下副券读全文`)}
    ${D.signings.length ? `<div class="tickets">${D.signings.map(ticket).join('')}${notice()}</div>` : '<p class="empty">本周无新签约或开业，往期签约见每日 RSS。</p>'}
  </section></div>
  ${D.M ? monthlyRows() : ''}`;
}

export function onClick(t) {
  const cp = t.closest('[data-cp]');
  if (cp) { cp.classList.toggle('flip'); return true; }
  return false;
}
