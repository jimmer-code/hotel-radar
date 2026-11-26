// 日光瓷釉（Porcelain Silk，默认）与暮色沙龙（Evening Salon）主题切换

const STORAGE_KEY = 'hradar-theme';
const META_COLOR = { light: '#FAF7F2', dark: '#0B1219' };
const listeners = new Set();

export function getTheme() {
  return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
}

export function setTheme(theme) {
  const next = theme === 'dark' ? 'dark' : 'light';
  if (next === 'dark') document.documentElement.setAttribute('data-theme', 'dark');
  else document.documentElement.removeAttribute('data-theme');
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute('content', META_COLOR[next]);
  try { localStorage.setItem(STORAGE_KEY, next); } catch (_) { /* 隐私模式 */ }
  document.querySelectorAll('[data-theme-toggle]').forEach((btn) => {
    btn.setAttribute('aria-pressed', String(next === 'dark'));
    btn.setAttribute('aria-label', next === 'dark' ? '切换到日光主题' : '切换到暮色主题');
    btn.title = next === 'dark' ? '日光瓷釉' : '暮色沙龙';
  });
  listeners.forEach((fn) => { try { fn(next); } catch (_) { /* 忽略 */ } });
}

export function onThemeChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function initTheme() {
  setTheme(getTheme());
  document.querySelectorAll('[data-theme-toggle]').forEach((btn) => {
    btn.addEventListener('click', () => setTheme(getTheme() === 'dark' ? 'light' : 'dark'));
  });
}
