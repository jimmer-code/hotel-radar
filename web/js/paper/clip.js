// 剪报：点标题或撕下客票副券，把一篇动态剪成单栏长文阅读（原文要点、深度拆解与出海启示）。
import { D } from './data.js';
import { $, $$, esc, cnDate, kick, srcLine, dateline } from './util.js';

const paras = (t) => (t || '').split('\n').filter(Boolean).map((p) => `<p>${esc(p)}</p>`).join('');
const part = (t, body) => (body ? `<h4>${t}</h4>${body}` : '');

export function openClip(id) {
  const s = D.SID[id];
  if (!s) return;
  $('#paper').innerHTML = `<button class="close" id="clipX" type="button">收起剪报 ×</button>
    <div class="ch"><span>旅界雷达 · 剪报</span><span>${cnDate(s.edition || D.edition)}</span></div>
    ${kick(s)}<h2 class="ink-h">${esc(s.title)}</h2>
    ${s.lede ? `<div class="lede">${esc(s.lede)}</div>` : ''}
    <p>${dateline(s)}${esc(s.summary)}</p>
    ${s.key_facts.length ? `<ul class="facts">${s.key_facts.map((f) => `<li>${esc(f)}</li>`).join('')}</ul>` : ''}
    ${part('交易结构', paras(s.deal_structure))}${part('竞争影响', paras(s.competitive_impact))}${part('中国酒管打法', paras(s.china_playbook))}${part('风险红线', paras(s.risk_redlines))}
    ${s.outbound_angle ? `<div class="note"><b>出海启示</b>${esc(s.outbound_angle)}</div>` : ''}
    ${srcLine(s)}
    ${s.sources.filter((x) => x.url).map((x) => `<p class="orig"><a href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">阅读原文：${esc(x.title || x.name)}</a></p>`).join('')}`;
  const dlg = $('#clip');
  dlg.showModal();
  $('#paper').scrollTop = 0;
  $('#clipX').onclick = () => dlg.close();
}

export function initClip() {
  const dlg = $('#clip');
  dlg.addEventListener('click', (e) => { if (e.target === dlg) dlg.close(); });
  dlg.addEventListener('close', () => $$('.tk.torn').forEach((t) => t.classList.remove('torn')));
}
