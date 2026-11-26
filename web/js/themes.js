// 旅界雷达 · 四套成熟浅色主题（无黑夜模式，统一驱动 CSS 令牌与 Canvas 点阵色板）

export const THEME_KEY = 'hotel-radar.theme';
export const DEFAULT_THEME = 'porcelain';

// PAL 索引顺序：0=ocean, 1=land, 2=ice(focus), 3=china, 4=global, 5=sea_local, 6=ion, 7=home
export const THEMES = [
  {
    id: 'porcelain',
    name: '云瓷',
    title: '云瓷蓝 · 清爽现代（Apple / Linear 浅色）',
    meta: '#F6F8FB',
    swatchBg: '#F6F8FB',
    swatchAcc: '#1D4ED8',
    swatchChina: '#D93829',
    atlas: {
      rgb: [
        [148, 163, 184], // ocean
        [148, 163, 184], // land (非重点国家)
        [30, 41, 59],    // ice (中国母港 + 东南亚六国)
        [217, 56, 41],   // china 朱砂红
        [37, 99, 235],   // global 皇家蓝
        [13, 148, 136],  // sea_local 翡翠青
        [29, 78, 216],   // ion 交互钴蓝
        [217, 56, 41],   // home
      ],
      blend: 'source-over',
      oceanK: 0.95, landK: 1.25, otherK: 1.45, tintK: 1.0, hoverA: 0.28, sizeK: 1.12,
      pin: '#D93829',
      label: 'rgba(15, 23, 42, .92)',
      halo: 'rgba(246, 248, 251, .95)',
    },
  },
  {
    id: 'ft',
    name: '粉笺',
    title: '粉笺报 · 金融时报经典纸色',
    meta: '#FFF1E5',
    swatchBg: '#FFF1E5',
    swatchAcc: '#0D7680',
    swatchChina: '#990F3D',
    atlas: {
      rgb: [
        [168, 138, 118], // ocean
        [158, 130, 112], // land
        [46, 38, 34],    // ice
        [153, 15, 61],   // china 勃艮第红
        [15, 84, 153],   // global 牛津蓝
        [26, 122, 94],   // sea_local 碧玉绿
        [13, 118, 128],  // ion FT 孔雀青
        [153, 15, 61],   // home
      ],
      blend: 'source-over',
      oceanK: 0.95, landK: 1.26, otherK: 1.48, tintK: 1.0, hoverA: 0.28, sizeK: 1.12,
      pin: '#990F3D',
      label: 'rgba(31, 29, 27, .92)',
      halo: 'rgba(255, 241, 229, .95)',
    },
  },
  {
    id: 'monocle',
    name: '墨蓝',
    title: '墨蓝宣 · 瑞士杂志印刷风',
    meta: '#F3F3EE',
    swatchBg: '#F3F3EE',
    swatchAcc: '#163A5F',
    swatchChina: '#C83E2B',
    atlas: {
      rgb: [
        [142, 142, 134], // ocean
        [136, 136, 128], // land
        [26, 26, 24],    // ice
        [200, 62, 43],   // china 瑞士朱红
        [36, 83, 132],   // global 普鲁士蓝
        [34, 102, 79],   // sea_local 松林绿
        [22, 58, 95],    // ion 墨蓝
        [200, 62, 43],   // home
      ],
      blend: 'source-over',
      oceanK: 0.92, landK: 1.28, otherK: 1.46, tintK: 1.0, hoverA: 0.28, sizeK: 1.12,
      pin: '#C83E2B',
      label: 'rgba(20, 20, 20, .92)',
      halo: 'rgba(243, 243, 238, .95)',
    },
  },
  {
    id: 'celadon',
    name: '青瓷',
    title: '雾青瓷 · 护眼柔和植物灰绿',
    meta: '#EEF4F1',
    swatchBg: '#EEF4F1',
    swatchAcc: '#0F6B5D',
    swatchChina: '#C64332',
    atlas: {
      rgb: [
        [126, 154, 146], // ocean
        [122, 150, 142], // land
        [22, 42, 38],    // ice
        [198, 67, 50],   // china 窑变红
        [43, 91, 140],   // global 青石蓝
        [26, 127, 100],  // sea_local 竹影绿
        [15, 107, 93],   // ion 青瓷绿
        [198, 67, 50],   // home
      ],
      blend: 'source-over',
      oceanK: 0.95, landK: 1.25, otherK: 1.45, tintK: 1.0, hoverA: 0.28, sizeK: 1.12,
      pin: '#C64332',
      label: 'rgba(19, 35, 32, .92)',
      halo: 'rgba(238, 244, 241, .95)',
    },
  },
];

export const THEME_BY_ID = new Map(THEMES.map((t) => [t.id, t]));

export function getTheme(id) {
  return THEME_BY_ID.get(id) || THEME_BY_ID.get(DEFAULT_THEME);
}

export function currentThemeId() {
  const id = document.documentElement.dataset.theme;
  return THEME_BY_ID.has(id) ? id : DEFAULT_THEME;
}
