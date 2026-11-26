// 签约登机牌（Boarding Pass）：一笔签约 = 一张实体感票卡，点击打开 Folio 深读

import { campLabel, iataZh, isClipped } from '../store.js';
import { campDot, esc, icon } from '../util.js';

function roomsBlock(sg) {
  if (sg.rooms) {
    const n = Number(sg.rooms).toLocaleString('zh-CN');
    const approx = /约|超/.test(sg.rooms_text || '') ? '<i>约</i>' : '';
    return `<b class="bp-rooms-n">${approx}${n}</b><span class="bp-rooms-u">间客房</span>`;
  }
  return `<b class="bp-rooms-n is-nd">${esc(sg.rooms_text || '未披露')}</b><span class="bp-rooms-u">客房规模</span>`;
}

export function starButton(key, label = '收藏到剪报') {
  const on = isClipped(key);
  return `<button type="button" class="star-btn${on ? ' is-on' : ''}" data-clip="${esc(key)}" aria-pressed="${on}" aria-label="${on ? '取消收藏' : label}" title="${on ? '已收藏 · 点击取消' : label}">${icon('star', 16)}</button>`;
}

export function boardingPass(sg, { dim = false } = {}) {
  if (!sg) return '';
  const destZh = iataZh(sg.iata_code, sg.city);
  const originZh = iataZh(sg.origin_code, sg.origin_iso);
  const props = sg.properties_count ? `${sg.properties_count} 家` : '';
  return `
  <article class="bp camp-${esc(sg.group_camp)}${dim ? ' is-dim' : ''}" role="button" tabindex="0"
    data-open-signing="${esc(sg.id)}" data-country-tag="${esc(sg.country_iso)}"
    aria-label="${esc(`${sg.group_name}签约${sg.country_zh}${sg.city}，${sg.rooms_text || ''}，打开精读拆解`)}">
    <div class="bp-main">
      <header class="bp-head">
        <span class="bp-group">${campDot(sg.group_camp)}<b>${esc(sg.group_name)}</b><em>${esc(campLabel(sg.group_camp))}</em></span>
        <span class="bp-model">${esc(sg.deal_model_label || sg.action_label || '')}</span>
        ${starButton(`signing:${sg.id}`)}
      </header>
      <div class="bp-route">
        <div class="bp-port is-from"><b class="mono">${esc(sg.origin_code || sg.origin_iso || '—')}</b><small>${esc(originZh)}</small></div>
        <div class="bp-path" aria-hidden="true"><span class="bp-line"></span>${icon('plane', 18, 'bp-plane')}<span class="bp-line"></span></div>
        <div class="bp-port is-to"><b class="mono">${esc(sg.iata_code || '—')}</b><small>${esc(destZh)} · ${esc(sg.country_zh)}</small></div>
      </div>
      <p class="bp-brand">${esc(sg.brand)}</p>
      <p class="bp-sum">${esc(sg.summary || '')}</p>
    </div>
    <div class="bp-stub">
      <div class="bp-rooms">${roomsBlock(sg)}</div>
      <dl class="bp-kv">
        <div><dt>业主 / 合作方</dt><dd>${esc(sg.partner || '未披露')}</dd></div>
        <div><dt>预计开业</dt><dd class="mono">${esc(sg.expected_open || '未披露')}</dd></div>
        ${props ? `<div><dt>项目数</dt><dd>${esc(props)}</dd></div>` : ''}
        <div><dt>档次</dt><dd>${esc(sg.tier_label || '—')}</dd></div>
      </dl>
      <span class="bp-cta">精读拆解 ${icon('arrow', 14)}</span>
    </div>
  </article>`;
}

export function passGrid(list, opts = {}) {
  return `<div class="bp-grid${opts.cols ? ' cols-' + opts.cols : ''}">${list.map((s) => boardingPass(s, opts)).join('')}</div>`;
}
