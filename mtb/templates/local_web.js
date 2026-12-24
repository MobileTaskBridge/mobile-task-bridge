(() => {
  if (document.readyState !== 'complete' || typeof window.MTB?.snapshot !== 'function') {
    return {error: 'not ready'}
  }
  try {
    const app = window.MTB.snapshot()
    const plain = value => value && Object.getPrototypeOf(value) === Object.prototype
    if (!plain(app)) return {error: 'expected a state object'}
    const snapshot = JSON.stringify(app, (_, value) => {
      if (value === null || typeof value === 'string' || typeof value === 'boolean'
        || Number.isFinite(value) || plain(value) || Array.isArray(value)) return value
      throw new Error('expected JSON data')
    })
    if (snapshot.length > 131072) return {error: 'snapshot too large'}
    return {ref: '__APP_ID__', app: JSON.parse(snapshot), pageStart: performance.timeOrigin}
  } catch {
    return {error: 'invalid local state'}
  }
})()
