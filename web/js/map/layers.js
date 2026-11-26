// 地图各绘制层：海面渐变、经纬网、东南亚热度国家底图、出海弧线与动态标注点

import { SEA_ISOS } from '../util.js';
import { layoutCallouts, spreadPins } from './layout.js';

const ANCHOR_LABELS = [
  { iso: 'CHN', name: '中国', lng: 108.5, lat: 31.2, sea: false },
  { iso: 'THA', name: '泰国', lng: 101.0, lat: 15.6, sea: true },
  { iso: 'VNM', name: '越南', lng: 107.6, lat: 15.2, sea: true },
  { iso: 'MYS', name: '马来西亚', lng: 102.2, lat: 4.3, sea: true },
  { iso: 'IDN', name: '印度尼西亚', lng: 114.2, lat: -2.2, sea: true },
  { iso: 'PHL', name: '菲律宾', lng: 122.4, lat: 12.2, sea: true },
  { iso: 'KHM', name: '柬埔寨', lng: 104.9, lat: 12.6, sea: true },
  { iso: 'LAO', name: '老挝', lng: 102.8, lat: 19.6, sea: true },
  { iso: 'SGP', name: '新加坡', lng: 103.82, lat: 1.35, sea: true },
  { iso: 'IND', name: '印度', lng: 79.5, lat: 21.0, sea: false },
  { iso: 'JPN', name: '日本', lng: 138.2, lat: 36.2, sea: false },
  { iso: 'AUS', name: '澳大利亚', lng: 133.5, lat: -23.0, sea: false },
];

export function pinColor(story, palette) {
  if (story.category === 'signing') return palette.amber;
  if (story.category === 'outbound') return palette.coral;
  if (story.category === 'operating') return palette.indigo;
  return palette.accent;
}

function drawRoundedRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

export function renderAtlasFrame({
  ctx,
  width,
  height,
  projection,
  countries,
  countryStats,
  stories,
  corridors,
  lens,
  palette,
  hoveredIso,
  selectedIso,
  hoveredStoryId,
  highlightedStoryId,
  pulsePhase,
  reducedMotion,
}) {
  const path = d3.geoPath(projection.proj, ctx);

  // 1. 海洋渐变背景
  const oceanGrad = ctx.createLinearGradient(0, 0, 0, height);
  oceanGrad.addColorStop(0, palette.oceanTop);
  oceanGrad.addColorStop(1, palette.oceanBottom);
  ctx.fillStyle = oceanGrad;
  ctx.fillRect(0, 0, width, height);

  // 2. 细腻经纬网
  ctx.beginPath();
  path(projection.graticule);
  ctx.strokeStyle = palette.graticule;
  ctx.lineWidth = 0.75;
  ctx.stroke();

  // 3. 国家陆地与东南亚热度着色
  const [hr, hg, hb] = palette.heatRgb;
  for (const feat of countries) {
    const iso = feat.properties && feat.properties.iso;
    const isSea = SEA_ISOS.has(iso);
    const stat = countryStats[iso];
    const isHover = iso && iso === hoveredIso;
    const isSelected = iso && iso === selectedIso;

    ctx.beginPath();
    path(feat);

    if (isSea) {
      let alpha = 0;
      if (stat && stat.heat > 0) {
        const boost = lens === 'operating' ? 0.30 : 0.22;
        alpha = 0.06 + (Math.min(100, stat.heat) / 100) * boost;
      }
      if (isHover) alpha = Math.max(alpha + 0.10, 0.24);
      if (isSelected) alpha = Math.max(alpha + 0.14, 0.30);

      ctx.fillStyle = palette.landSeaBase;
      ctx.fill();

      if (alpha > 0) {
        ctx.fillStyle = `rgba(${hr}, ${hg}, ${hb}, ${alpha.toFixed(3)})`;
        ctx.fill();
      }
      ctx.strokeStyle = isSelected
        ? palette.landSelectedStroke
        : isHover
          ? palette.landHoverStroke
          : palette.landSeaStroke;
      ctx.lineWidth = isSelected || isHover ? 1.5 : 0.85;
      ctx.stroke();
    } else {
      ctx.fillStyle = palette.landOther;
      ctx.fill();
      ctx.strokeStyle = isHover ? palette.landHoverStroke : palette.landOtherStroke;
      ctx.lineWidth = isHover ? 1.2 : 0.65;
      ctx.stroke();
    }
  }

  // 4. 克制的国家底图地名
  ctx.save();
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = '500 13px -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif';
  for (const item of ANCHOR_LABELS) {
    if (item.iso === 'SGP') continue; // 新加坡通常有高亮标注点，避免文字叠压
    const pt = projection.project(item.lng, item.lat);
    if (!pt || pt.x < 30 || pt.x > width - 30 || pt.y < 30 || pt.y > height - 30) continue;
    ctx.fillStyle = item.sea ? palette.countryLabelSea : palette.countryLabel;
    ctx.fillText(item.name, pt.x, pt.y);
  }
  ctx.restore();

  // 5. 品牌出海与跨国扩展弧线
  const showCorridors = lens === 'all' || lens === 'outbound' || lens === 'signing';
  if (showCorridors && Array.isArray(corridors)) {
    for (let i = 0; i < corridors.length; i += 1) {
      const cor = corridors[i];
      if (lens === 'outbound' && cor.group_camp !== 'china') continue;
      if (lens === 'signing' && cor.group_camp === 'china') {
        // 签约雷达同样保留中国出海签约航线，淡化非签约航线
      }
      const p1 = projection.project(cor.from_lng, cor.from_lat);
      const p2 = projection.project(cor.to_lng, cor.to_lat);
      if (!p1 || !p2) continue;

      const mx = (p1.x + p2.x) / 2;
      const my = (p1.y + p2.y) / 2;
      const dx = p2.x - p1.x;
      const dy = p2.y - p1.y;
      const dist = Math.hypot(dx, dy);
      if (dist < 14) continue;

      // 向东/东北方向轻微拱起，避免弧线交叉僵硬
      const bend = Math.min(90, dist * 0.22);
      const nx = -dy / dist;
      const ny = dx / dist;
      const cx = mx + nx * bend;
      const cy = my + ny * bend;

      const isFocus = cor.story_id && (cor.story_id === hoveredStoryId || cor.story_id === highlightedStoryId);
      const color = cor.group_camp === 'china'
        ? palette.coral
        : cor.group_camp === 'sea_local'
          ? palette.accent
          : palette.amber;

      ctx.save();
      ctx.beginPath();
      ctx.moveTo(p1.x, p1.y);
      ctx.quadraticCurveTo(cx, cy, p2.x, p2.y);
      ctx.strokeStyle = color;
      ctx.globalAlpha = isFocus ? 0.92 : (lens === 'outbound' ? 0.72 : 0.42);
      ctx.lineWidth = isFocus ? 2.4 : (lens === 'outbound' ? 1.85 : 1.35);
      ctx.setLineDash(cor.group_camp === 'china' ? [] : [5, 4]);
      ctx.stroke();
      ctx.setLineDash([]);

      // 起点小锚点
      ctx.beginPath();
      ctx.arc(p1.x, p1.y, 2.8, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.globalAlpha = 0.75;
      ctx.fill();

      // 沿弧线流动的微光脉冲（尊重 prefers-reduced-motion）
      if (!reducedMotion) {
        const t = (pulsePhase * 0.35 + i * 0.27) % 1;
        const inv = 1 - t;
        const px = inv * inv * p1.x + 2 * inv * t * cx + t * t * p2.x;
        const py = inv * inv * p1.y + 2 * inv * t * cy + t * t * p2.y;

        ctx.beginPath();
        ctx.arc(px, py, isFocus ? 4.2 : 3.0, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.globalAlpha = 0.92;
        ctx.fill();
      }
      ctx.restore();
    }
  }

  // 6. 过滤当前图层可见点位并做几何展开
  const visibleStories = stories.filter((st) => {
    if (!Number.isFinite(Number(st.lat)) || !Number.isFinite(Number(st.lng))) return false;
    if (lens === 'signing') return st.category === 'signing' || st.category === 'outbound';
    if (lens === 'outbound') return st.category === 'outbound' || st.origin_iso === 'CHN';
    if (lens === 'operating') return st.category === 'operating' || st.category === 'market_data';
    return true;
  });

  const pins = [];
  for (const st of visibleStories) {
    const pt = projection.project(Number(st.lng), Number(st.lat));
    if (!pt) continue;
    const isHighlighted = st.id === hoveredStoryId || st.id === highlightedStoryId;
    const cityShort = (st.city || st.country_zh || '').split('/')[0].trim();
    const groupShort = (st.group_names && st.group_names[0]) ? `·${st.group_names[0]}` : '';
    pins.push({
      story: st,
      sx: pt.x,
      sy: pt.y,
      x: pt.x,
      y: pt.y,
      importance: st.importance || 70,
      isHighlighted,
      color: pinColor(st, palette),
      labelText: `${cityShort}${groupShort}`,
    });
  }

  spreadPins(pins);

  // 7. 绘制点位圆环与脉冲光晕
  for (const pin of pins) {
    const r = pin.isHighlighted ? 7.2 : 5.4;

    if (pin.isHighlighted && !reducedMotion) {
      const wave = (pulsePhase % 1);
      ctx.save();
      ctx.beginPath();
      ctx.arc(pin.x, pin.y, r + 4 + wave * 14, 0, Math.PI * 2);
      ctx.strokeStyle = pin.color;
      ctx.globalAlpha = (1 - wave) * 0.55;
      ctx.lineWidth = 1.6;
      ctx.stroke();
      ctx.restore();
    }

    ctx.save();
    ctx.beginPath();
    ctx.arc(pin.x, pin.y, r + 2.4, 0, Math.PI * 2);
    ctx.fillStyle = palette.pinHalo;
    ctx.fill();

    ctx.beginPath();
    ctx.arc(pin.x, pin.y, r, 0, Math.PI * 2);
    ctx.fillStyle = pin.color;
    ctx.fill();
    ctx.restore();
  }

  // 8. 碰撞避让后的城市/项目浮标标签
  const callouts = layoutCallouts(pins, { width, height, ctx });

  ctx.save();
  ctx.font = '600 13px -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif';
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'left';

  for (const { pin, rect } of callouts) {
    const cx = rect.x + rect.w / 2;
    const cy = rect.y + rect.h / 2;
    const dist = Math.hypot(cx - pin.x, cy - pin.y);
    if (dist > 28) {
      ctx.beginPath();
      ctx.moveTo(pin.x, pin.y);
      ctx.lineTo(
        Math.max(rect.x, Math.min(rect.x + rect.w, pin.x)),
        Math.max(rect.y, Math.min(rect.y + rect.h, pin.y)),
      );
      ctx.strokeStyle = pin.isHighlighted ? pin.color : palette.labelBorder;
      ctx.lineWidth = 1;
      ctx.stroke();
    }

    drawRoundedRect(ctx, rect.x, rect.y, rect.w, rect.h, 7);
    ctx.fillStyle = palette.labelBg;
    ctx.fill();
    ctx.strokeStyle = pin.isHighlighted ? pin.color : palette.labelBorder;
    ctx.lineWidth = pin.isHighlighted ? 1.4 : 0.85;
    ctx.stroke();

    ctx.fillStyle = pin.isHighlighted ? pin.color : palette.labelText;
    ctx.fillText(pin.labelText, rect.x + 10, rect.y + rect.h / 2 + 0.5);
  }
  ctx.restore();

  return { pins, callouts };
}
