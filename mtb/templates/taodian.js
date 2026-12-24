(() => {
  if (document.readyState !== 'complete') return {error: 'not ready'}
  try {
    const profile = localStorage.getItem('mtb.taodian.profile')
    if (!profile || !localStorage.getItem('autoLoginProcessed')) return {error: 'not ready'}
    const rows = JSON.parse(localStorage.getItem('mall4uni_cart'))
    if (!Array.isArray(rows)) return {error: 'missing cart'}
    const cart = Object.create(null)
    for (const row of rows) {
      const {skuId, prodCount} = row
      if (typeof skuId !== 'string' || !/^[1-9][0-9]{0,11}$/.test(skuId)
          || skuId in cart || !Number.isSafeInteger(prodCount) || prodCount < 1) {
        return {error: 'invalid cart entry'}
      }
      cart[skuId] = prodCount
    }
    return {ref: 'mall', profile, app: {cart}}
  } catch {
    return {error: 'invalid cart'}
  }
})()
