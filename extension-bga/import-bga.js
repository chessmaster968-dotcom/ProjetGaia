chrome.runtime.onMessage.addListener((request, sender, respond) => {
  if (!sender.url) return;
  const source = new URL(sender.url);
  if (source.origin !== 'https://chessmaster968-dotcom.github.io' ||
      !['/ProjetGaia/', '/ProjetGaia/index.html'].includes(source.pathname) ||
      typeof request.url !== 'string') return;

  readPosition(request.url).then(
    json => respond({json}),
    error => respond({error: error.message})
  );
  return true;
});

async function readPosition(address) {
  const url = new URL(address);
  const table = url.searchParams.get('table');
  if (url.protocol !== 'https:' || !/(^|\.)boardgamearena\.com$/i.test(url.hostname) ||
      url.username || url.password || url.port || !/^\d+$/.test(table ?? '')) {
    throw Error('Lien de table BGA invalide.');
  }

  // BGA's table summary can be shared separately from the playable page.
  if (['/table', '/table/'].includes(url.pathname)) {
    url.pathname = '/gamepanel';
    url.search = new URLSearchParams({game: 'gaiaproject', table});
  }
  const tab = await chrome.tabs.create({url: url.href, active: false});
  const deadline = Date.now() + 25000;

  while (Date.now() < deadline) {
    await new Promise(resolve => setTimeout(resolve, 600));
    const current = await chrome.tabs.get(tab.id);
    if (current.status !== 'complete') continue;

    const frames = await chrome.scripting.executeScript({
      target: {tabId: tab.id},
      world: 'MAIN',
      args: [table],
      func: tableId => {
        if (new URL(location.href).searchParams.get('table') !== tableId) return null;
        const position = window.gameui?.gamedatas;
        if (!position?.players || !position.board || !position.map ||
            !position.gamestate) return null;
        return JSON.stringify(position);
      }
    }).catch(() => []);
    if (frames[0]?.result) return frames[0].result;
  }
  throw Error('Position introuvable. Vérifie dans l’onglet BGA que tu es connecté et que le lien ouvre bien le plateau de Projet Gaia.');
}
