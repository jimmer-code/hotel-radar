// 纯几何避让布局：确保密集枢纽（新加坡、曼谷、富国岛、吉隆坡等）标注永不重叠

function intersects(a, b, pad = 4) {
  return !(
    a.x + a.w + pad <= b.x ||
    b.x + b.w + pad <= a.x ||
    a.y + a.h + pad <= b.y ||
    b.y + b.h + pad <= a.y
  );
}

// 将同城或极近坐标的点做轻微环形展开，避免点位完全叠在一起
export function spreadPins(pins) {
  const groups = [];
  const threshold = 16;
  for (const pin of pins) {
    let found = null;
    for (const g of groups) {
      const dx = g[0].sx - pin.sx;
      const dy = g[0].sy - pin.sy;
      if (dx * dx + dy * dy <= threshold * threshold) {
        found = g;
        break;
      }
    }
    if (found) found.push(pin);
    else groups.push([pin]);
  }

  for (const g of groups) {
    if (g.length <= 1) continue;
    const radius = 11 + Math.min(g.length, 4) * 2;
    g.forEach((pin, idx) => {
      const angle = -Math.PI / 3 + (idx * Math.PI * 2) / g.length;
      pin.x = pin.sx + Math.cos(angle) * radius;
      pin.y = pin.sy + Math.sin(angle) * radius;
    });
  }
  return pins;
}

// 计算每个点位标签的无碰撞屏幕矩形，并避开四角悬浮控件区
export function layoutCallouts(pins, { width, height, ctx }) {
  const placed = [];

  // 预留四角地图控件安全区（移动端右下缩放栏叠在区域切换上方）
  const isCompact = width < 640;
  const reserved = [
    { x: 0, y: 0, w: Math.min(390, width * 0.85), h: 64 },               // 左上图层切换
    { x: 0, y: height - 66, w: Math.min(340, width * 0.68), h: 66 },     // 左下区域视角
    isCompact
      ? { x: width - 156, y: height - 114, w: 156, h: 114 }              // 移动端右下缩放控件
      : { x: width - 160, y: height - 66, w: 160, h: 66 },               // 桌面端右下缩放控件
  ];

  // 高优先级点位（高亮/高重要性）优先落位
  const ordered = [...pins].sort((a, b) => {
    if (a.isHighlighted !== b.isHighlighted) return a.isHighlighted ? -1 : 1;
    return (b.importance || 0) - (a.importance || 0);
  });

  ctx.save();
  ctx.font = '600 13px -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif';

  const candidates = [
    (p, w, h) => ({ x: p.x + 12, y: p.y - h / 2 }),
    (p, w, h) => ({ x: p.x - w - 12, y: p.y - h / 2 }),
    (p, w, h) => ({ x: p.x - w / 2, y: p.y - h - 13 }),
    (p, w, h) => ({ x: p.x - w / 2, y: p.y + 13 }),
    (p, w, h) => ({ x: p.x + 12, y: p.y - h - 10 }),
    (p, w, h) => ({ x: p.x - w - 12, y: p.y - h - 10 }),
    (p, w, h) => ({ x: p.x + 12, y: p.y + 10 }),
    (p, w, h) => ({ x: p.x - w - 12, y: p.y + 10 }),
    (p, w, h) => ({ x: p.x + 22, y: p.y - h - 22 }),
    (p, w, h) => ({ x: p.x - w - 22, y: p.y + 18 }),
  ];

  const margin = 10;
  const maxLabels = width < 640 ? 6 : 10;

  for (const pin of ordered) {
    if (placed.length >= maxLabels && !pin.isHighlighted) continue;
    if (pin.x < 12 || pin.x > width - 12 || pin.y < 12 || pin.y > height - 12) continue;

    const text = pin.labelText;
    const textW = ctx.measureText(text).width;
    const boxW = Math.ceil(textW + 20);
    const boxH = 26;

    let chosen = null;
    for (const fn of candidates) {
      const pos = fn(pin, boxW, boxH);
      const rect = { x: pos.x, y: pos.y, w: boxW, h: boxH };
      if (
        rect.x < margin ||
        rect.y < margin ||
        rect.x + rect.w > width - margin ||
        rect.y + rect.h > height - margin
      ) {
        continue;
      }
      const hitsReserved = reserved.some((r) => intersects(rect, r, 4));
      if (hitsReserved && !pin.isHighlighted) continue;

      const hitsOther = placed.some((pl) => intersects(rect, pl.rect, 5));
      if (!hitsOther) {
        chosen = rect;
        break;
      }
    }

    if (chosen) {
      placed.push({ pin, rect: chosen });
    }
  }

  ctx.restore();
  return placed;
}
