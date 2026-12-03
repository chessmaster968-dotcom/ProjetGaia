window.addEventListener('message', async event => {
  const request = event.data;
  if (event.source !== window || event.origin !== location.origin ||
      request?.type !== 'projet-gaia:import-bga') return;

  let result;
  try {
    result = await chrome.runtime.sendMessage({url: request.url});
  } catch {
    result = {error: 'Recharge le simulateur après avoir activé l’extension.'};
  }
  window.postMessage({
    type: 'projet-gaia:position-bga',
    id: request.id,
    result
  }, location.origin);
});

document.documentElement.setAttribute('data-gaia-bga-extension', '');
