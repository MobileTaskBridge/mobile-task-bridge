(() => {
  const state = window.__SIM__?.getState();
  if (!state?.os || !document.getElementById('mtb-ready')) return {error: 'not ready'};
  const id = '__APP_ID__';
  const app = __MTB_STORE__
  const images = Array.from(document.images);
  return {
    active: state.os.activeAppId, installed: state.os.installedApps.map(item => item.id),
    registered: Object.keys(state.apps), app,
    visibleTextLength: document.body.innerText.trim().length,
    loadedImages: images.filter(i => i.naturalWidth).length,
    failedImages: images.filter(i => i.complete && !i.naturalWidth).length
  };
})()
