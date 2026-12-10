// Apply the saved preference before React/CSS paints to avoid a theme flash.
(() => {
  let preference = 'system';
  try {
    const saved = localStorage.getItem('urjachitra-theme');
    if (['light', 'dark', 'system'].includes(saved)) preference = saved;
  } catch {}
  const dark = preference === 'dark' || (preference === 'system' && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  document.documentElement.style.colorScheme = dark ? 'dark' : 'light';
})();
