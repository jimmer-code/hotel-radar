// 第一版 要闻：通栏标题、头条（含数字框与要点）、导读、今日数字、签约摘登、次条、简讯与本报评论。
import { D } from './data.js';
import { esc, fmt, cut, sec, kick, srcLine, dateline, place, groupName, cnMonth, TREND } from './util.js';

const tocItem = (pg, t, label) => `<li><button data-go="${pg}"><span class="t">${t}</span><span class="lead"></span><span class="pg">${label}</span></button></li>`;
const note = (label, text) => (text ? `<div class="note"><b>${label}</b>${esc(text)}</div>` : '');

function numbox(sg) {
  if (!sg) return '';
  const rows = [
    sg.properties_count && `<div><span>签约酒店</span><b>${sg.properties_count}<small> 家</small></b></div>`,
    sg.rooms && `<div><span>客房</span><b>${fmt(sg.rooms)}</b></div>`,
    sg.expected_open && `<div><span>开业窗口</span><b class="sm">${esc(sg.expected_open)}</b></div>`,
    sg.partner && `<div><span>合作方</span><b class="xs">${esc(sg.partner)}</b></div>`,
  ].filter(Boolean);
  return rows.length ? `<div class="numbox">${rows.join('')}</div>` : '';
}

function lead(s) {
  if (!s) return '<p class="empty">今日暂无精选动态。</p>';
  const ds = (s.deal_structure || '').split('\n').filter(Boolean)[0];
  return `${kick(s)}
    <button class="hl" data-story="${s.id}"><h3 class="h1 ink-h press">${esc(s.title)}</h3></button>
    ${s.lede ? `<p class="sub">${esc(s.lede)}</p>` : ''}
    <div class="body cols2">
      <p class="drop">${esc(s.summary)}</p>
      ${numbox(D.SIGN[s.id])}
      ${ds ? `<p>${esc(cut(ds, 260))}</p>` : ''}
      ${s.key_facts.length ? `<ul class="facts">${s.key_facts.map((f) => `<li>${esc(f)}</li>`).join('')}</ul>` : ''}
      ${note('出海启示', s.outbound_angle)}
      ${srcLine(s)}
      <p class="go-on"><button class="more" data-story="${s.id}">阅读全文${s.read_minutes ? ` · 约 ${s.read_minutes} 分钟` : ''}</button></p>
    </div>`;
}

function toc(briefs) {
  const M = D.M, items = [tocItem('a1', `要闻 · 头条与次条 ${Math.min(4, D.ST.length)} 篇 · 简讯 ${briefs} 则`, '第一版'),
    tocItem('a2', `本周签约客票 ${D.signings.length} 张${M ? ` · 交易券 ${M.tx.length} 张` : ''}`, '第二版')];
  if (M) items.push(tocItem('a2', `开业时刻表 ${M.watch.length + M.jj.projects.length} 项 · 竞品动向`, '第二版'));
  items.push(tocItem('a3', `经营晴雨表 · 市场温度计${Object.keys(D.fx).length ? ' · 兑换水单' : ''}`, '第三版'),
    tocItem('a4', `${D.groups.length} 集团客房榜 · 双雄擂台 · 品牌分布`, '第四版'));
  if (M) items.push(tocItem('m', `月刊${cnMonth(M.month)}号 · 要点 ${M.highlights.length} 则${M.stress ? ' · 压力测试' : ''}`, '增刊'));
  return items.join('');
}

export function render() {
  const m = D.metrics, top = D.ST[0], sec3 = D.ST.slice(1, 4), briefs = D.ST.slice(4), ins = D.insights;
  const rooms = D.signings.reduce((a, s) => a + (s.rooms || 0), 0);
  return `
  <div class="row"><div class="c12 banner">
    <div class="kick"><span class="cat">今日主线</span>　${fmt(m.stories_count)} 篇精选中 ${fmt(m.sea_stories_count)} 篇涉东南亚，本周签约开业 ${fmt(D.signings.length)} 则</div>
    <h2 class="hb ink-h press">${esc(D.headline)}</h2>
    <p class="sub body">${esc(D.overview)}</p>
  </div></div>
  <div class="row thick">
    <div class="c8">${lead(top)}</div>
    <aside class="c4 vr stack">
      <section>${sec('本期导读')}<ul class="toc">${toc(briefs.length)}</ul></section>
      <section>${sec('今日数字')}
        <div class="figs">
          <div><b>${fmt(m.stories_count)}</b><span>精选动态</span></div>
          <div><b>${fmt(m.sea_stories_count)}</b><span>涉东南亚</span></div>
          <div><b>${fmt(D.signings.length)}</b><span>本周签约 / 开业</span></div>
          <div><b>${fmt(rooms)}</b><span>本周可核验客房</span></div>
          <div><b>${fmt(m.operating_signals_count)}</b><span>经营信号</span></div>
          <div><b>${fmt(D.source_health.ok)}<small>/${fmt(D.source_health.total)}</small></b><span>信源可用</span></div>
        </div></section>
      <section>${sec('本周签约客票摘登', '详见第二版')}
        ${D.signings.length ? `<ul class="mini">${D.signings.map((s) => `<li><span>${esc(groupName(s.group_name))} <span class="tag">${esc(s.origin_code || '—')}→${esc(s.iata_code || '—')}</span> ${esc(place(s))}</span><span class="num">${s.rooms ? fmt(s.rooms) + ' 间' : esc(s.action_label)}</span></li>`).join('')}</ul>` : '<p class="empty">本周无新签约或开业。</p>'}
      </section>
    </aside>
  </div>
  ${sec3.length ? `<div class="row">${sec3.map((s, i) => `<article class="c4${i ? ' vr' : ''}">
      ${kick(s)}
      <button class="hl" data-story="${s.id}"><h3 class="h2 ink-h">${esc(s.title)}</h3></button>
      <div class="body mt6"><p>${dateline(s)}${esc(s.summary)}</p></div>
      ${note('启示', s.outbound_angle)}
      ${srcLine(s)}
    </article>`).join('')}</div>` : ''}
  <div class="row">
    <section class="c8">
      ${briefs.length ? `${sec('简讯', `${briefs.length} 则 · 点标题看全文`)}
      <div class="cols2">${briefs.map((s) => `<div class="brief">
        <div><button class="hl" data-story="${s.id}"><span class="h3 ink-h">${esc(s.title)}</span></button></div>
        <p>${dateline(s)}${esc(cut(s.summary, 96))}　<span class="tag">${esc(s.category_label)} · <span class="trend${s.heat_trend === 'flat' ? ' flat' : ''}">${TREND[s.heat_trend] || ''}</span></span></p>
      </div>`).join('')}</div>` : ''}
    </section>
    <aside class="c4 vr stack">
      ${ins[0] ? `<section>${sec('本报评论')}
        <h3 class="h2 ink-h comment">${esc(ins[0].title)}</h3>
        <div class="body mt6 small"><p>${esc(ins[0].thesis)}</p></div>
        ${note('打法', cut(ins[0].action_for_china, 120))}
        ${ins[0].risk_watch ? note('留意', cut(ins[0].risk_watch, 80)) : ''}
      </section>` : ''}
      ${ins.length > 1 ? `<section><div class="kick">另有评论 ${ins.length - 1} 篇</div>
        <ul class="mini">${ins.slice(1).map((o) => `<li><span>${esc(o.title)}</span></li>`).join('')}</ul></section>` : ''}
      <div class="ad"><b>本报启事</b>每日北京时间七时二十分出版<br>RSS 与 llms.txt 同步刊行<div class="en"><a href="feed.xml">feed.xml</a> · <a href="llms.txt">llms.txt</a></div></div>
    </aside>
  </div>`;
}
