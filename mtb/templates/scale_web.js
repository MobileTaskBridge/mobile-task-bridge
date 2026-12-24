(() => {
  if (!window.AppStore || !document.body || document.readyState !== 'complete') return {error: 'not ready'}
  const fields = __SCALE_FIELDS__
  const app = {}
  for (const index of __SCALE_READS__) {
    const name = fields[index]
    if (!name) return {error: 'invalid field'}
    const [source, key] = name.split(':')
    if (source === 'state') {
      const state = window.AppStore.state
      if (!state || !Object.prototype.hasOwnProperty.call(state, key)) return {error: 'missing state'}
      app[name] = state[key]
    } else if (source === 'local') {
      const raw = localStorage.getItem(key)
      if (raw === null) return {error: 'missing local value'}
      try { app[name] = JSON.parse(raw) } catch { app[name] = raw }
    } else return {error: 'invalid source'}
  }
  const text = document.body.innerText.trim()
  const images = Array.from(document.images)
  return {
    ref: '__APP_ID__', app, pageStart: performance.timeOrigin,
    visibleTextLength: text.length,
    han: (text.match(/[\u4e00-\u9fff]/g) || []).length,
    latin: (text.match(/[a-z]{2,}/ig) || []).length,
    loadedImages: images.filter(i => i.naturalWidth).length,
    failedImages: images.filter(i => i.complete && !i.naturalWidth).length,
    taskList: typeof window.getTasks === 'function', evaluator: typeof window.evaluateTask === 'function'
  }
})()
