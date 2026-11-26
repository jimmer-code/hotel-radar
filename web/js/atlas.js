// 旅界雷达 · Canvas 2D 点阵战略图引擎（零 d3 依赖，支持四套浅色主题即时换肤与研报小图绘制）
import { getTheme, DEFAULT_THEME } from './themes.js';

const D2R = Math.PI / 180;
const merc = (lat) => Math.log(Math.tan(Math.PI / 4 + (Math.max(-80, Math.min(80, lat)) * D2R) / 2));

const BOX = { lon0: 95.6, lon1: 126.4, lat0: -10.4, lat1: 32.4 };

export const PAL = {
  ocean: 0, land: 1, ice: 2, china: 3, global: 4, sea_local: 5, ion: 6, home: 7,
};

const LV = 32;
const ALPHA = Array.from({ length: LV }, (_, l) => (l / (LV - 1)) ** 2);
const qa = (a) => Math.max(0, Math.min(LV - 1, Math.round(Math.sqrt(Math.max(0, Math.min(1, a))) * (LV - 1))));
const buildFill = (t) => t.rgb.map(([r, g, b]) => ALPHA.map((a) => `rgba(${r},${g},${b},${a.toFixed(4)})`));

let T = getTheme(DEFAULT_THEME).atlas;
let FILL = buildFill(T);

export function setPalette(themeId) {
  const next = getTheme(themeId).atlas;
  if (next === T) return false;
  T = next;
  FILL = buildFill(T);
  return true;
}

const FOCUS = new Set(['CHN', 'VNM', 'THA', 'MYS', 'IDN', 'SGP', 'PHL']);
const ALIAS = { TWN: 'CHN' };

const noise = (x, y) =>
  0.5 + 0.22 * Math.sin(x * 0.031 + y * 0.017) + 0.18 * Math.sin(y * 0.047 - x * 0.012 + 1.7) + 0.1 * Math.sin((x + y) * 0.09);

function prepareFeatures(fc) {
  const out = [];
  for (const f of fc.features || []) {
    const iso = f.properties && f.properties.iso;
    const g = f.geometry;
    if (!iso || !g) continue;
    const polys = g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : [];
    const rings = [];
    let minLon = 999, maxLon = -999, minLat = 99, maxLat = -99;
    for (const poly of polys) {
      for (const ring of poly) {
        let rmin = 999, rmax = -999;
        for (const [lon] of ring) { if (lon < rmin) rmin = lon; if (lon > rmax) rmax = lon; }
        if (rmax - rmin > 180) continue;
        const arr = new Float64Array(ring.length * 2);
        ring.forEach(([lon, lat], i) => {
          arr[i * 2] = lon * D2R;
          arr[i * 2 + 1] = merc(lat);
          if (lon < minLon) minLon = lon; if (lon > maxLon) maxLon = lon;
          if (lat < minLat) minLat = lat; if (lat > maxLat) maxLat = lat;
        });
        rings.push(arr);
      }
    }
    if (!rings.length || maxLon < 40 || minLon > 190 || maxLat < -55 || minLat > 75) continue;
    out.push({ iso, alias: ALIAS[iso] || iso, rings });
  }
  return out;
}

export class Atlas {
  constructor(root, opts = {}) {
    this.root = root;
    this.canvas = root.querySelector('.atlas-canvas');
    this.ctx = this.canvas.getContext('2d');
    this.fitEl = root.querySelector('.atlas-fit');
    this.opts = opts;
    this.features = null;
    this.mode = { tint: {}, focusA: 0.5, otherA: 0.16, heat: {}, origin: null };
    this.reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.p = { x: -999, y: -999, tx: -999, ty: -999, s: 0, ts: 0 };
    this.waves = [];
    this.hoverCode = 0;
    this.hoverFade = 0;
    this.trans = null;
    this.running = false;
    this.ready = false;
    this._frame = this._frame.bind(this);
    this._bind();
  }

  setGeo(fc) {
    this.features = prepareFeatures(fc);
    this.codeIso = [''];
    const codeOf = {};
    for (const f of this.features) {
      if (!codeOf[f.alias]) { codeOf[f.alias] = this.codeIso.length; this.codeIso.push(f.alias); }
      f.code = codeOf[f.alias];
    }
    this.codeOf = codeOf;
    this.layout(true);
  }

  _fit() {
    const r = this.root.getBoundingClientRect();
    const f = this.fitEl.getBoundingClientRect();
    const fx = f.left - r.left, fy = f.top - r.top, fw = Math.max(80, f.width), fh = Math.max(80, f.height);
    const lonSpan = (BOX.lon1 - BOX.lon0) * D2R, mSpan = merc(BOX.lat1) - merc(BOX.lat0);
    this.k = Math.min(fw / lonSpan, fh / mSpan);
    this.cx = fx + fw / 2;
    this.cy = fy + fh / 2;
    this.lonC = ((BOX.lon0 + BOX.lon1) / 2) * D2R;
    this.mC = (merc(BOX.lat0) + merc(BOX.lat1)) / 2;
    this.fitRect = { x: fx, y: fy, w: fw, h: fh };
  }

  project(lon, lat) {
    return [this.cx + this.k * (lon * D2R - this.lonC), this.cy - this.k * (merc(lat) - this.mC)];
  }

  layout(force) {
    if (!this.features) return;
    const W = Math.round(this.root.clientWidth), H = Math.round(this.root.clientHeight);
    if (!force && W === this.W && Math.abs(H - this.H) < 2) return;
    this.W = W; this.H = H;
    this.dpr = Math.min(2, window.devicePixelRatio || 1);
    this.canvas.width = Math.round(W * this.dpr);
    this.canvas.height = Math.round(H * this.dpr);
    this.canvas.style.width = `${W}px`;
    this.canvas.style.height = `${H}px`;
    this._fit();
    this._sample();
    this.base = this._renderBase(this.mode);
    this.trans = null;
    this.ready = true;
    this._draw(performance.now());
    this.opts.onLayout && this.opts.onLayout();
  }

  _sample() {
    const { W, H } = this;
    const sp = W < 640 ? 4.5 : Math.max(5, Math.min(8.5, Math.round(W / 230)));
    this.sp = sp;
    const cols = Math.floor((W - 2) / sp) + 1, rows = Math.floor((H - 2) / sp) + 1;
    const ox = (W - (cols - 1) * sp) / 2, oy = (H - (rows - 1) * sp) / 2;
    Object.assign(this, { cols, rows, ox, oy });

    const off = document.createElement('canvas');
    off.width = W; off.height = H;
    const c = off.getContext('2d', { willReadFrequently: true });
    const { k, cx, cy, lonC, mC } = this;
    for (const f of this.features) {
      c.fillStyle = `rgb(${f.code},0,0)`;
      c.beginPath();
      for (const ring of f.rings) {
        for (let i = 0; i < ring.length; i += 2) {
          const x = cx + k * (ring[i] - lonC), y = cy - k * (ring[i + 1] - mC);
          if (i === 0) c.moveTo(x, y); else c.lineTo(x, y);
        }
        c.closePath();
      }
      c.fill('evenodd');
    }
    const img = c.getImageData(0, 0, W, H).data;
    const n = cols * rows;
    const cell = new Uint8Array(n);
    for (let j = 0; j < rows; j++) {
      const y = Math.min(H - 1, Math.round(oy + j * sp));
      for (let i = 0; i < cols; i++) {
        const x = Math.min(W - 1, Math.round(ox + i * sp));
        const o = (y * W + x) * 4;
        cell[j * cols + i] = img[o + 3] > 140 ? img[o] : 0;
      }
    }
    const flag = new Uint8Array(n);
    for (let j = 0; j < rows; j++) {
      for (let i = 0; i < cols; i++) {
        const id = j * cols + i, v = cell[id];
        if (!v) continue;
        let fl = 0;
        const nb = [i > 0 ? cell[id - 1] : 0, i < cols - 1 ? cell[id + 1] : 0, j > 0 ? cell[id - cols] : 0, j < rows - 1 ? cell[id + cols] : 0];
        for (const u of nb) { if (u === 0) fl |= 2; else if (u !== v) fl |= 1; }
        flag[id] = fl;
      }
    }
    this.cell = cell; this.flag = flag;
    const lists = new Map();
    for (let id = 0; id < n; id++) {
      const v = cell[id];
      if (!v) continue;
      let l = lists.get(v);
      if (!l) lists.set(v, (l = []));
      l.push(id);
    }
    this.lists = lists;
    this.cPal = new Uint8Array(n); this.cLv = new Uint8Array(n); this.cS = new Float32Array(n);
  }

  _styleCells(mode) {
    const { cols, rows, sp, cell, flag, cPal, cLv, cS, W, H } = this;
    const fc = this.fitRect;
    const mx = fc.x + fc.w / 2, my = fc.y + fc.h / 2, md = Math.max(W, H) * 0.72;
    for (let j = 0; j < rows; j++) {
      for (let i = 0; i < cols; i++) {
        const id = j * cols + i, v = cell[id];
        const x = this.ox + i * sp, y = this.oy + j * sp;
        if (!v) {
          const d = Math.min(1, Math.hypot(x - mx, y - my) / md);
          cPal[id] = PAL.ocean;
          cLv[id] = qa((0.12 * (1 - d) ** 1.4 + 0.01) * T.oceanK);
          cS[id] = sp * 0.16;
          continue;
        }
        const iso = this.codeIso[v];
        const t = mode.tint[iso];
        let pal, a;
        if (t) { pal = t.pal; a = t.a * T.tintK; }
        else if (FOCUS.has(iso)) { pal = PAL.ice; a = mode.focusA * (mode.heat[iso] || 1) * T.landK; }
        else { pal = PAL.land; a = mode.otherA * T.otherK; }
        const nz = noise(x, y);
        let s = sp * 0.4 * (0.8 + 0.4 * nz) * T.sizeK;
        a *= 0.82 + 0.3 * nz;
        const fl = flag[id];
        if (fl & 1) { a *= 0.32; s *= 0.66; }
        else if (fl & 2) { a = Math.min(1, a * 1.22); }
        cPal[id] = pal; cLv[id] = qa(a); cS[id] = s;
      }
    }
  }

  _renderBase(mode) {
    this._styleCells(mode);
    const { cols, rows, sp, cPal, cLv, cS, dpr } = this;
    const cv = document.createElement('canvas');
    cv.width = this.canvas.width; cv.height = this.canvas.height;
    const c = cv.getContext('2d');
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    const buckets = new Map();
    for (let j = 0; j < rows; j++) {
      for (let i = 0; i < cols; i++) {
        const id = j * cols + i, lv = cLv[id];
        if (!lv) continue;
        const key = cPal[id] * LV + lv;
        let b = buckets.get(key);
        if (!b) buckets.set(key, (b = []));
        b.push(this.ox + i * sp, this.oy + j * sp, cS[id]);
      }
    }
    for (const [key, b] of buckets) {
      c.fillStyle = FILL[(key / LV) | 0][key % LV];
      for (let q = 0; q < b.length; q += 3) {
        const s = b[q + 2];
        c.fillRect(b[q] - s / 2, b[q + 1] - s / 2, s, s);
      }
    }
    return cv;
  }

  setTheme(themeId) {
    if (!setPalette(themeId) || !this.ready) return;
    this.base = this._renderBase(this.mode);
    this.trans = null;
    this._draw(performance.now());
    this._kick();
  }

  setMode(mode) {
    this.mode = { ...this.mode, ...mode };
    if (!this.ready) return;
    const prev = this.base;
    this.base = this._renderBase(this.mode);
    if (this.reduced || !prev) { this.trans = null; this._draw(performance.now()); return; }
    const o = this.mode.origin || [this.fitRect.x + this.fitRect.w / 2, this.fitRect.y + this.fitRect.h / 2];
    const far = Math.max(Math.hypot(o[0], o[1]), Math.hypot(this.W - o[0], o[1]), Math.hypot(o[0], this.H - o[1]), Math.hypot(this.W - o[0], this.H - o[1]));
    this.trans = { prev, t0: performance.now(), dur: 820, o, far };
    this.waves.push({ x: o[0], y: o[1], t0: performance.now(), pal: this.mode.wavePal ?? PAL.ion, speed: far / 820 });
    this._kick();
  }

  // 从登机牌或研报定位某个城市，荡开一圈聚焦波纹
  pulseGeo(lon, lat, pal = PAL.china) {
    if (!this.ready || this.reduced) return;
    const [x, y] = this.project(lon, lat);
    this.waves.push({ x, y, t0: performance.now(), pal, speed: 0.72, max: 380 });
    this._kick();
  }

  _bind() {
    const root = this.root;
    const inMap = (e) => e.target === this.canvas || (e.target.closest && e.target.closest('.atlas-overlay'));
    root.addEventListener('pointermove', (e) => {
      if (!this.ready || e.pointerType === 'touch') return;
      const r = root.getBoundingClientRect();
      const x = e.clientX - r.left, y = e.clientY - r.top;
      if (!inMap(e)) { this._leave(); return; }
      this.p.tx = x; this.p.ty = y;
      if (this.p.x < -900) { this.p.x = x; this.p.y = y; }
      this.p.ts = this.reduced ? 0 : 1;
      this._hover(e.target === this.canvas ? this.codeAt(x, y) : 0);
      this._kick();
    }, { passive: true });
    root.addEventListener('pointerleave', () => this._leave());
    this.canvas.addEventListener('click', (e) => {
      if (!this.ready) return;
      const r = root.getBoundingClientRect();
      const x = e.clientX - r.left, y = e.clientY - r.top;
      if (!this.reduced) { this.waves.push({ x, y, t0: performance.now(), pal: PAL.ion, speed: 0.75, max: 420 }); this._kick(); }
      const code = this.codeAt(x, y);
      const iso = code ? this.codeIso[code] : null;
      if (iso && FOCUS.has(iso) && this.opts.onClickCountry) this.opts.onClickCountry(iso, e);
    });
  }

  _leave() {
    if (this.p.ts === 0 && !this.hoverCode) return;
    this.p.ts = 0;
    this._hover(0);
    this._kick();
  }

  codeAt(x, y) {
    if (!this.cell) return 0;
    const i = Math.round((x - this.ox) / this.sp), j = Math.round((y - this.oy) / this.sp);
    if (i < 0 || j < 0 || i >= this.cols || j >= this.rows) return 0;
    return this.cell[j * this.cols + i];
  }

  _hover(code) {
    const iso = code ? this.codeIso[code] : null;
    const valid = iso && FOCUS.has(iso) ? code : 0;
    if (valid === this.hoverCode) return;
    this.hoverCode = valid;
    this.root.classList.toggle('is-pointing', !!valid);
    this.opts.onHoverCountry && this.opts.onHoverCountry(valid ? this.codeIso[valid] : null);
  }

  highlight(iso) {
    const code = iso ? this.codeOf[iso] || 0 : 0;
    if (code === this.hoverCode) return;
    this.hoverCode = code;
    this._kick();
  }

  _kick() {
    if (this.running || !this.ready) return;
    this.running = true;
    this._last = performance.now();
    requestAnimationFrame(this._frame);
  }

  _frame(now) {
    const more = this._draw(now);
    if (more && !document.hidden) requestAnimationFrame(this._frame);
    else this.running = false;
  }

  _draw(now) {
    const { ctx, dpr, W } = this;
    const dt = Math.min(64, now - (this._last || now));
    this._last = now;
    const e = 1 - Math.pow(1 - 0.2, dt / 16.7);
    const p = this.p;
    p.x += (p.tx - p.x) * e; p.y += (p.ty - p.y) * e;
    p.s += (p.ts - p.s) * (1 - Math.pow(1 - 0.12, dt / 16.7));
    if (Math.abs(p.ts - p.s) < 0.01) p.s = p.ts;
    const hf = this.hoverCode ? 1 : 0;
    this.hoverFade += (hf - this.hoverFade) * e;
    if (Math.abs(hf - this.hoverFade) < 0.02) this.hoverFade = hf;
    let more = false;

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    if (this.trans) {
      const t = Math.max(0, Math.min(1, (now - this.trans.t0) / this.trans.dur));
      const ee = 1 - Math.pow(1 - t, 3);
      ctx.drawImage(this.trans.prev, 0, 0);
      ctx.save();
      ctx.beginPath();
      ctx.arc(this.trans.o[0] * dpr, this.trans.o[1] * dpr, Math.max(0, ee * this.trans.far * dpr) + 1, 0, Math.PI * 2);
      ctx.clip();
      ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
      ctx.drawImage(this.base, 0, 0);
      ctx.restore();
      if (t >= 1) this.trans = null; else more = true;
    } else {
      ctx.drawImage(this.base, 0, 0);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const { sp, cols, rows, ox, oy, cS } = this;
    if (this.hoverFade > 0.01 && (this.hoverCode || this._lastHover)) {
      const code = this.hoverCode || this._lastHover;
      const list = this.lists.get(code) || [];
      ctx.globalCompositeOperation = T.blend;
      ctx.fillStyle = FILL[PAL.ion][qa(T.hoverA * this.hoverFade)];
      for (const id of list) {
        const i = id % cols, j = (id / cols) | 0, s = cS[id] * 1.05;
        ctx.fillRect(ox + i * sp - s / 2, oy + j * sp - s / 2, s, s);
      }
      ctx.globalCompositeOperation = 'source-over';
      if (this.hoverFade !== hf) more = true;
    }
    if (this.hoverCode) this._lastHover = this.hoverCode;

    if (this.waves.length) {
      ctx.globalCompositeOperation = T.blend;
      this.waves = this.waves.filter((w) => {
        const el = now - w.t0;
        if (el < 0) return true;
        const r = el * w.speed;
        const maxR = w.max || 4000;
        const life = Math.max(0, 1 - el / (w.max ? 1250 : 1050));
        if (life <= 0 || r > maxR + 40) return false;
        const band = w.max ? 22 : 34;
        const i0 = Math.max(0, Math.floor((w.x - r - band - ox) / sp)), i1 = Math.min(cols - 1, Math.ceil((w.x + r + band - ox) / sp));
        const j0 = Math.max(0, Math.floor((w.y - r - band - oy) / sp)), j1 = Math.min(rows - 1, Math.ceil((w.y + r + band - oy) / sp));
        for (let j = j0; j <= j1; j++) {
          const y = oy + j * sp, dy = y - w.y;
          for (let i = i0; i <= i1; i++) {
            const x = ox + i * sp, dx = x - w.x;
            const dd = Math.abs(Math.sqrt(dx * dx + dy * dy) - r);
            if (dd > band) continue;
            const id = j * cols + i;
            const land = this.cell[id] !== 0;
            const f = (1 - dd / band) * life * (land ? 0.85 : 0.36);
            const s = (land ? cS[id] : sp * 0.22) * (1 + f * 0.88);
            ctx.fillStyle = FILL[w.pal][qa(f)];
            ctx.fillRect(x - s / 2, y - s / 2, s, s);
          }
        }
        return true;
      });
      ctx.globalCompositeOperation = 'source-over';
      if (this.waves.length) more = true;
    }

    if (p.s > 0.005) {
      const R = Math.max(70, Math.min(126, W * 0.075));
      const cxp = p.x, cyp = p.y;
      ctx.save();
      ctx.beginPath();
      ctx.arc(cxp, cyp, R, 0, Math.PI * 2);
      ctx.clip();
      ctx.clearRect(cxp - R - 2, cyp - R - 2, R * 2 + 4, R * 2 + 4);
      const i0 = Math.max(0, Math.floor((cxp - R - ox) / sp)), i1 = Math.min(cols - 1, Math.ceil((cxp + R - ox) / sp));
      const j0 = Math.max(0, Math.floor((cyp - R - oy) / sp)), j1 = Math.min(rows - 1, Math.ceil((cyp + R - oy) / sp));
      const { cPal, cLv, cell } = this;
      for (let j = j0; j <= j1; j++) {
        const y = oy + j * sp, dy = y - cyp;
        for (let i = i0; i <= i1; i++) {
          const x = ox + i * sp, dx = x - cxp;
          const d = Math.sqrt(dx * dx + dy * dy);
          if (d > R + sp) continue;
          const id = j * cols + i;
          const q = Math.max(0, 1 - d / R);
          const f = q * q * (3 - 2 * q) * p.s;
          const g = 1 - f * 0.24;
          const X = cxp + dx * g, Y = cyp + dy * g;
          const land = cell[id] !== 0;
          const s = cS[id] * (1 + f * (land ? 0.72 : 1.5));
          if (cLv[id]) {
            ctx.fillStyle = FILL[cPal[id]][cLv[id]];
            ctx.fillRect(X - s / 2, Y - s / 2, s, s);
          }
          if (f > 0.04) {
            ctx.fillStyle = FILL[PAL.ion][qa(f * (land ? 0.52 : 0.18))];
            ctx.fillRect(X - s / 2, Y - s / 2, s, s);
          }
        }
      }
      ctx.restore();
      if (Math.abs(p.tx - p.x) > 0.3 || Math.abs(p.ty - p.y) > 0.3 || p.s !== p.ts) more = true;
    } else if (p.s !== p.ts) more = true;

    return more;
  }

  // 全屏研报侧栏的点阵定位小图（零 d3 依赖）
  renderMini(canvas, { focus = [], points = [], pal = PAL.ion, box } = {}) {
    if (!this.features) return false;
    const W = canvas.clientWidth || 280;
    const H = canvas.clientHeight || 190;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    const b = box || BOX;
    const lonSpan = Math.max(2, (b.lon1 - b.lon0)) * D2R;
    const mSpan = Math.max(0.05, merc(b.lat1) - merc(b.lat0));
    const pad = 14;
    const k = Math.min((W - pad * 2) / lonSpan, (H - pad * 2) / mSpan);
    const lonC = ((b.lon0 + b.lon1) / 2) * D2R;
    const mC = (merc(b.lat0) + merc(b.lat1)) / 2;
    const P = (lon, lat) => [W / 2 + k * (lon * D2R - lonC), H / 2 - k * (merc(lat) - mC)];

    const off = document.createElement('canvas');
    off.width = W; off.height = H;
    const oc = off.getContext('2d', { willReadFrequently: true });
    for (const f of this.features) {
      oc.fillStyle = `rgb(${f.code},0,0)`;
      oc.beginPath();
      for (const ring of f.rings) {
        for (let i = 0; i < ring.length; i += 2) {
          const x = W / 2 + k * (ring[i] - lonC), y = H / 2 - k * (ring[i + 1] - mC);
          if (i === 0) oc.moveTo(x, y); else oc.lineTo(x, y);
        }
        oc.closePath();
      }
      oc.fill('evenodd');
    }
    const img = oc.getImageData(0, 0, W, H).data;
    const c = canvas.getContext('2d');
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.clearRect(0, 0, W, H);
    const sp = W < 360 ? 4 : 4.5;
    const focusSet = new Set(focus);
    for (let y = sp / 2; y < H; y += sp) {
      for (let x = sp / 2; x < W; x += sp) {
        const o = ((y | 0) * W + (x | 0)) * 4;
        const code = img[o + 3] > 140 ? img[o] : 0;
        let fill, s;
        if (!code) { fill = FILL[PAL.ocean][qa(0.08)]; s = sp * 0.16; }
        else {
          const iso = this.codeIso[code];
          const nz = noise(x * 1.6, y * 1.6);
          if (focusSet.has(iso)) { fill = FILL[pal][qa(0.78 * (0.8 + 0.3 * nz))]; s = sp * 0.5; }
          else if (FOCUS.has(iso)) { fill = FILL[PAL.ice][qa(0.32)]; s = sp * 0.42; }
          else { fill = FILL[PAL.land][qa(0.15)]; s = sp * 0.36; }
        }
        c.fillStyle = fill;
        c.fillRect(x - s / 2, y - s / 2, s, s);
      }
    }
    for (const pt of points) {
      const [x, y] = P(pt.lon, pt.lat);
      c.strokeStyle = FILL[pt.pal ?? PAL.china][qa(0.9)];
      c.lineWidth = 1.25;
      c.beginPath(); c.arc(x, y, 7, 0, Math.PI * 2); c.stroke();
      c.fillStyle = pt.color || T.pin;
      c.beginPath(); c.arc(x, y, 2.8, 0, Math.PI * 2); c.fill();
      if (pt.label) {
        c.font = '600 10.5px JBM, -apple-system, BlinkMacSystemFont, sans-serif';
        c.lineWidth = 3; c.strokeStyle = T.halo; c.lineJoin = 'round';
        const tx = x + 10 > W - 56 ? x - 10 : x + 10;
        c.textAlign = x + 10 > W - 56 ? 'right' : 'left';
        c.strokeText(pt.label, tx, y + 3.5);
        c.fillStyle = T.label;
        c.fillText(pt.label, tx, y + 3.5);
        c.textAlign = 'left';
      }
    }
    return true;
  }
}

export const ATLAS_BOX = BOX;
