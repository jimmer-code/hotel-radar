// 浅色（默认 Porcelain & Lagoon Atlas）与深色主题管理

const STORAGE_KEY = 'hradar-theme';
const listeners = new Set();

export function getTheme() {
  return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
}

export function isDarkTheme() {
  return getTheme() === 'dark';
}

export function setTheme(theme) {
  const next = theme === 'dark' ? 'dark' : 'light';
  if (next === 'dark') {
    document.documentElement.setAttribute('data-theme', 'dark');
  } else {
    document.documentElement.removeAttribute('data-theme');
  }
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) {
    meta.setAttribute('content', next === 'dark' ? '#09111A' : '#F6F8FA');
  }
  try {
    localStorage.setItem(STORAGE_KEY, next);
  } catch (_) {}
  for (const fn of listeners) {
    try { fn(next); } catch (_) {}
  }
}

export function onThemeChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function initThemeToggle(btnEl) {
  if (!btnEl) return;
  btnEl.addEventListener('click', () => {
    setTheme(isDarkTheme() ? 'light' : 'dark');
  });
}

export function getMapPalette(dark = isDarkTheme()) {
  if (dark) {
    return {
      oceanTop: '#0B1622',
      oceanBottom: '#071019',
      graticule: 'rgba(238, 243, 247, 0.045)',
      landOther: '#111E2C',
      landOtherStroke: 'rgba(238, 243, 247, 0.09)',
      landSeaBase: '#182C3E',
      landSeaStroke: 'rgba(56, 178, 172, 0.38)',
      landHoverStroke: '#4FD1C5',
      landSelectedStroke: '#E2A857',
      heatRgb: [56, 178, 172],
      accent: '#38B2AC',
      amber: '#E2A857',
      coral: '#EB6B7A',
      indigo: '#7FA4D4',
      pinHalo: 'rgba(16, 27, 39, 0.88)',
      labelBg: 'rgba(16, 27, 39, 0.90)',
      labelBorder: 'rgba(238, 243, 247, 0.16)',
      labelText: '#EEF3F7',
      labelSub: '#9AAEC2',
      countryLabel: 'rgba(238, 243, 247, 0.34)',
      countryLabelSea: 'rgba(238, 243, 247, 0.56)',
    };
  }
  return {
    oceanTop: '#EAF2F8',
    oceanBottom: '#DCE9F4',
    graticule: 'rgba(15, 29, 44, 0.045)',
    landOther: '#F5F8FA',
    landOtherStroke: 'rgba(15, 29, 44, 0.11)',
    landSeaBase: '#FFFFFF',
    landSeaStroke: 'rgba(13, 122, 114, 0.32)',
    landHoverStroke: '#0D7A72',
    landSelectedStroke: '#B46924',
    heatRgb: [13, 122, 114],
    accent: '#0D7A72',
    amber: '#B46924',
    coral: '#C24354',
    indigo: '#3D5A80',
    pinHalo: 'rgba(255, 255, 255, 0.94)',
    labelBg: 'rgba(255, 255, 255, 0.92)',
    labelBorder: 'rgba(15, 29, 44, 0.12)',
    labelText: '#0F1D2C',
    labelSub: '#516275',
    countryLabel: 'rgba(15, 29, 44, 0.30)',
    countryLabelSea: 'rgba(15, 29, 44, 0.56)',
  };
}
