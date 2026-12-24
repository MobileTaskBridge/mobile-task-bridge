(() => {
  const env = window.__ENV__;
  if (!env || !window.__ENV_READY__) return {error: 'not ready'};
  try {
    if (!Array.isArray(window.maiGymAcceptedEvents)) {
      if (env.trajectory().length) return {error: 'missing event history'};
      (__MAI_TRAJECTORY__)();
    }
    return {env_id: env.ENV_ID, state: env.getState(), actions: env.trajectory(),
            events: window.maiGymAcceptedEvents};
  } catch (e) {
    return {error: String(e)};
  }
})()
