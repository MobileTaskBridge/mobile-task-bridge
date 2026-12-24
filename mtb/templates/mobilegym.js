(() => {
  const state = window.__SIM__?.getState();
  const app = state?.apps?.alipay;
  if (!app || !Array.isArray(app.billSearchHistory) || !app.transferRecords?.length)
    return {error: 'not ready'};
  const images = Array.from(document.images);
  return {
    active: state.os.activeAppId, installed: state.os.installedApps.map(item => item.id),
    registered: Object.keys(state.apps), app,
    visibleTextLength: document.body.innerText.trim().length,
    loadedImages: images.filter(i => i.naturalWidth).length,
    failedImages: images.filter(i => i.complete && !i.naturalWidth).length
  };
})()
