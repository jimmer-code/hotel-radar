// 增刊 月刊：封面三条主线、概述、本期要点（附管理建议）、GOP 压力测试四情景与锦江三线。
import { D } from './data.js';
import { esc, fmt, sgn, cut, md, cnDate, sec, stamp } from './util.js';

// 与月报 stress.js 同一口径：单房年收入拆人工/能源/进口食材/其他成本，冲击后看 GOP 率、GOPPAR 与利息覆盖
function stressCompute(b, s, usdDebt) {
  const R0 = (b.base_occupancy_pct / 100) * b.base_adr_usd * 365, m0 = b.base_gop_margin_pct / 100;
  const L0 = (R0 * b.labor_share_of_rev_pct) / 100, E0 = (R0 * b.energy_share_of_rev_pct) / 100, F0 = (R0 * b.import_fnb_share_of_rev_pct) / 100;
  const C0 = R0 * (1 - m0), O0 = C0 - L0 - E0 - F0, d = s.fx / 100;
  const C1 = L0 * (1 + s.labor / 100) + E0 * (1 + s.energy / 100) + F0 * (1 + d) + O0, R1 = R0 * (1 + s.adr / 100);
  const G0 = R0 - C0, G1 = R1 - C1, debt = 55000;
  const I1 = debt * (b.debt_rate_pct / 100 + s.bps / 10000) * (usdDebt ? 1 + d : 1);
  return { m0: m0 * 100, m1: (G1 / R1) * 100, g0: G0 / 365, g1: G1 / 365, cov1: G1 / I1, be: ((G0 + C1) / R0 - 1) * 100 };
}

function stress(b) {
  const sc = [
    ['月报默认', `人工 +${b.default_labor_hike_pct}%、能源 +${b.default_energy_hike_pct}%、汇率 −${b.default_fx_depreciation_pct}%、利率 +${b.default_rate_hike_bps}bp`, { labor: b.default_labor_hike_pct, energy: b.default_energy_hike_pct, fx: b.default_fx_depreciation_pct, bps: b.default_rate_hike_bps, adr: 0 }, false],
    ['马来西亚用工', '最低工资 1,700→2,000 令吉（+17.6%）', { labor: 17.6, energy: b.default_energy_hike_pct, fx: 0, bps: 0, adr: 0 }, false],
    ['印尼汇率利率', '雅加达最低工资 +7.1%、BI +25bp、印尼盾再贬 6%、美元债', { labor: 7.1, energy: b.default_energy_hike_pct, fx: 6, bps: 25, adr: 0 }, true],
    ['复合严峻', '示意性尾部情景，多项冲击同时发生', { labor: 17.6, energy: 20, fx: 10, bps: 100, adr: 0 }, true],
  ].map(([n, note, s, u]) => ({ n, note, ...stressCompute(b, s, u) }));
  return `
    ${sec('压力测试', `基准：入住率 ${b.base_occupancy_pct}% · ADR $${b.base_adr_usd} · GOP 率 ${b.base_gop_margin_pct}% · 融资 ${b.debt_rate_pct}%`)}
    <div class="tw"><table class="tt">
      <thead><tr><th>情景</th><th>冲击假设</th><th class="r">GOP 率</th><th class="r">变动</th><th class="r">GOPPAR</th><th class="r">利息覆盖</th><th class="r">需提价</th></tr></thead>
      <tbody>${sc.map((r) => `<tr><td>${esc(r.n)}</td><td class="sm-cell">${esc(r.note)}</td><td class="r n">${fmt(r.m1, 1)}%</td><td class="r n red">${sgn(r.m1 - r.m0, 1)}</td><td class="r n">$${fmt(r.g1, 2)}</td><td class="r n">${fmt(r.cov1, 2)}×</td><td class="r n">${fmt(r.be, 1)}%</td></tr>`).join('')}</tbody>
      <tfoot><tr><td colspan="7">GOPPAR 为美元 / 可售房 / 天，基准 $${fmt(sc[0].g0, 2)}；利息覆盖按单房贷款 55,000 美元的工具假设；「需提价」为维持基准 GOP 绝对额所需的收入增幅。</td></tr></tfoot>
    </table></div>
    <div class="gop">${sc.map((r) => `<div><span>${esc(r.n)}</span><span class="track"><i style="width:${Math.max(0, (r.m1 / 40) * 100).toFixed(1)}%"></i><u style="left:${((r.m0 / 40) * 100).toFixed(1)}%"></u></span><span class="num r">${fmt(r.m1, 1)}%</span></div>`).join('')}
      <div class="src">斜线条为压力后 GOP 率，红色虚线为基准 ${b.base_gop_margin_pct}%（刻度 0–40%）。</div></div>`;
}

const JJS = { opened: '已开业', signed: '已签约', announced: '已发布' };

export function render() {
  const M = D.M;
  if (!M) return '<p class="empty">本月月刊尚未出版。</p>';
  const jp = M.jj.projects;
  return `
  <div class="cover">
    <div><div class="big ink-h press">月刊</div><div class="iss">${cnDate(M.month + '-01').replace(/一日$/, '')}号 · 东南亚市场洞察 · 数据截至 ${md(M.cutoff)}</div></div>
    <div class="lines">${M.focus.map((f, i) => `<div class="ink-h"><span>${['壹', '贰', '叁', '肆', '伍'][i] || i + 1}</span>${esc(f)}</div>`).join('')}</div>
  </div>
  <div class="row flush">
    <div class="c12 body cols2 lead-m"><p class="drop">${esc(M.overview)}</p>${M.jj.overview ? `<p>${esc(M.jj.overview)}</p>` : ''}</div>
  </div>
  ${M.highlights.length ? `<div class="row thick"><section class="c12">
    ${sec('本期要点', `${M.highlights.length} 则 · 每则附管理建议`)}
    <div class="hlg">${M.highlights.map((h) => `<article>
      <div class="no">${esc(String(h.id).replace('hl-', 'Nº '))} · ${esc(h.tag)}</div>${stamp(h.severity)}
      <h3 class="h2 ink-h">${esc(h.title)}</h3>
      <p class="body fact">${esc(h.fact)}</p>
      <p class="imp">${esc(h.management_implication)}</p>
    </article>`).join('')}</div>
  </section></div>` : ''}
  <div class="row">
    <section class="c7">${M.stress ? stress(M.stress) : ''}</section>
    <aside class="c5 vr stack">
      ${jp.length ? `<section>${sec('锦江三线')}
        <ul class="cal">${jp.map((p) => `<li><div class="d st"><span>${esc(JJS[p.status] || p.status)}</span></div><div><div class="t ink-h">${esc(p.hotel_name)}</div><p>${esc(p.country_zh)}·${esc(p.city)}${p.rooms ? ` · <span class="num">${p.rooms}</span> 间` : ''} · ${esc(p.timeline)}</p><p>${esc(cut(p.summary, 70))}</p></div></li>`).join('')}</ul>
      </section>` : ''}
      ${M.jj.playbook ? `<section><div class="quote">${esc(M.jj.playbook)}</div><div class="qsrc">—— 月刊 · 给东南亚团队的沟通口径</div></section>` : ''}
    </aside>
  </div>`;
}
