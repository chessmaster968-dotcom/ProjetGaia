// Le calcul tourne hors du fil d’affichage. Le JSON reste dans le navigateur.
let runtime;
async function initialiser() {
  let py;
  for(const base of ['https://cdn.jsdelivr.net/pyodide/v0.27.7/full/',
                     'https://unpkg.com/pyodide@0.27.7/']){
    try{
      importScripts(base+'pyodide.js');
      py=await loadPyodide({indexURL:base});
      break;
    }catch(error){
      if(base.includes('unpkg.com'))throw Error('Téléchargement de Python impossible : '+error.message);
    }
  }
  await Promise.all(['analyse','objectifs','factions','puissance','conversions','boosters','notation','evaluation','sequences','report'].map(async name => {
    const response = await fetch(name + '.py?v=alliances-batiments-1');
    if (!response.ok) throw Error('Module indisponible : ' + name);
    py.FS.writeFile(name + '.py', await response.text());
  }));
  py.runPython('import sys, os; sys.path.insert(0, os.getcwd())');
  return py;
}
onmessage = async ({data}) => {
  try {
    const py = await (runtime ||= initialiser());
    if(data?.type==='sequences'){
      try {
        const result=py.runPython('from sequences import anticiper; json.dumps(anticiper(position, notes))');
        postMessage({ type:'sequences', result:JSON.parse(result) });
      }catch(error){
        postMessage({ type:'sequences', error:String(error.message).split('\n').filter(Boolean).pop() });
      }
      return;
    }
    postMessage({type:'progression', message:'Recherche des coups légaux…'});
    py.globals.set('export_bga', data);
    py.globals.set('signaler_coups', texte=>postMessage({type:'coups', moves:JSON.parse(texte)}));
    const result = py.runPython(`
import json
from notation import noter, ordre_adverse, statut_adverse
from boosters import description
from objectifs import synthese
position = json.loads(export_bga)
p = position['players'][str(position['gamestate']['active_player'])]
diagnostics = []
moves, notes = noter(position, diagnostics, lambda coups: signaler_coups(json.dumps(coups)))
json.dumps({'adversaires': [(a.get('name') or j,statut_adverse(a)) for j,a in ordre_adverse(position)], 'moves': moves, 'notes': notes, 'diagnostics': diagnostics, 'score': synthese(position) if int(p['raceId'])>0 else None, 'booster': description(int(p.get('boosterId') or 0), p,
           bool(position['board'].get('config', {}).get('lostFleet')))})
`);
    postMessage(JSON.parse(result));
  } catch (err) {
    postMessage({error:String(err.message).split('\n').filter(Boolean).pop()});
  }
};
