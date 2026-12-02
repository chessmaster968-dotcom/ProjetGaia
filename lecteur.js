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
  await Promise.all(['analyse','objectifs','factions','puissance','conversions','boosters','notation','evaluation','sequences','report','plans','actions'].map(async name => {
    const response = await fetch(name + '.py?v=trace-actions-1');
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
        let lot=[],dernier=0;
        py.globals.set('publier_plan',(texte,traites,total)=>{
          lot.push(JSON.parse(texte));
          if(traites===total || performance.now()-dernier>1500){
            postMessage({type:'sequences',coups:lot,traites,total});
            lot=[];dernier=performance.now();
          }
        });
        py.runPython("from plans import plans_complets; plans_complets(position, notes, lambda ligne,i,n: publier_plan(json.dumps(ligne),i,n), effets); None");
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
from actions import identifiant
position = json.loads(export_bga)
p = position['players'][str(position['gamestate']['active_player'])]
diagnostics = []
effets = {}
moves, notes = noter(position, diagnostics, lambda coups: signaler_coups(json.dumps(coups)), effets)
for (g,l),e in effets.items():
    if l in notes.get(g,{}):
        notes[g][l]['id']=identifiant(g,e)
json.dumps({'adversaires': [(a.get('name') or j,statut_adverse(a)) for j,a in ordre_adverse(position)], 'moves': moves, 'notes': notes, 'diagnostics': diagnostics, 'score': synthese(position) if int(p['raceId'])>0 else None, 'booster': description(int(p.get('boosterId') or 0), p,
           bool(position['board'].get('config', {}).get('lostFleet')))})
`);
    postMessage(JSON.parse(result));
  } catch (err) {
    postMessage({error:String(err.message).split('\n').filter(Boolean).pop()});
  }
};
