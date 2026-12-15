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
  await Promise.all(['analyse','objectifs','factions','puissance','conversions','boosters','notation','evaluation','sequences','report','plans','actions','bga','comparer_coups'].map(async name => {
    // Revalider les modules même si la page du simulateur était en cache.
    const response = await fetch(name + '.py?v=gaia-222', {cache:'no-cache'});
    if (!response.ok) throw Error('Module indisponible : ' + name);
    py.FS.writeFile(name + '.py', await response.text());
  }));
  py.runPython('import sys, os; sys.path.insert(0, os.getcwd())');
  return py;
}
onmessage = async ({data}) => {
  try {
    const py = await (runtime ||= initialiser());
    if(data?.type==='duel'){
      py.globals.set('duel_json',JSON.stringify(data));
      const sortie=py.runPython(`
import json
from comparer_coups import comparer
demande=json.loads(duel_json)
json.dumps(comparer(demande['position'],demande['selection']))
`);
      postMessage({resultats:JSON.parse(sortie)});
      return;
    }
    if(data?.type==='alliance-cible'){
      py.globals.set('requete',JSON.stringify(data));
      py.runPython(`
import json
from analyse import distance
from factions import federations_with_satellites
requete=json.loads(requete)
position=requete['position']
routes=federations_with_satellites(position,str(position['gamestate']['active_player']),
           distance,cible=list(map(tuple,requete['sites'])),borne=requete.get('borne'))
premiere=next(routes,None)
sites=premiere[0] if premiere else []
resultats=[premiere[1]] if premiere else []
resultats.extend(sat for _,sat in routes)
`);
      postMessage({type:'trajets',sites:JSON.parse(py.runPython('json.dumps(sites)')),total:py.runPython('len(resultats)'),satellites:JSON.parse(py.runPython('json.dumps(resultats[0] if resultats else [])')),index:0});
      return;
    }
    if(data?.type==='trajet'){
      py.globals.set('indice',data.index);
      postMessage({type:'trajet',index:data.index,satellites:JSON.parse(py.runPython('json.dumps(resultats[indice])'))});
      return;
    }
    if(data?.type==='sequences'){
      try {
        py.globals.set('toutes_suites',data.toutesSuites===true);
        let lot=[],dernier=-Infinity,horizonInitial,attendreHorizon=false;
        py.globals.set('publier_plan',(texte,traites,total)=>{
          const ligne=JSON.parse(texte);
          lot.push(ligne);
          // Ne retenir le lot que lors du basculement depuis des plans courts.
          horizonInitial ??= ligne.horizon_passage===true;
          attendreHorizon ||= !horizonInitial && ligne.horizon_passage===true;
          if(!attendreHorizon && performance.now()-dernier>1500){
            postMessage({type:'sequences',coups:lot,traites,total});
            lot=[];dernier=performance.now();
          }
        });
        const nombre=py.runPython(`
from plans import plans_complets
lignes_plan = plans_complets(position, notes, lambda ligne, i, n: publier_plan(json.dumps(ligne), i, n),
                            effets, toutes_suites=toutes_suites, budget_secondes=75, progressif=True)
len(lignes_plan)
`);
        postMessage({type:'sequences',coups:lot,done:true,nombre,modeLimite:true});
      }catch(error){
        postMessage({ type:'sequences', error:String(error.message).split('\n').filter(Boolean).pop() });
      }
      return;
    }
    const rapide=typeof data==='string'||data.rapide!==false;
    const moteur=py.runPython('from report import VERSION_INITIATIVE; VERSION_INITIATIVE');
    postMessage({type:'progression', moteur, rapide, message:'Recherche des coups légaux…'});
    py.globals.set('export_bga', typeof data==='string'?data:data.source);
    py.globals.set('notation_rapide', rapide);
    py.globals.set('signaler_progression', message=>postMessage({type:'progression',message}));
    py.globals.set('signaler_coups', texte=>postMessage({type:'coups', ...JSON.parse(texte)}));
    const result = py.runPython(`
import json
from notation import noter, ordre_adverse, statut_adverse
from boosters import description
from objectifs import synthese
from actions import identifiant, decision_strategique
from bga import lire_phase
position = lire_phase(json.loads(export_bga))
p = position['players'][str(position['gamestate']['active_player'])]
diagnostics = []
effets = {}
def decisions():
    resultat = {}
    for (g,l),e in effets.items():
        resultat.setdefault(g,{})[l]=decision_strategique(g,l,e)
    return resultat
moves, notes = noter(position, diagnostics, lambda coups: signaler_coups(json.dumps({'moves':coups,'decisions':decisions()})), effets, rapide=notation_rapide, progression=signaler_progression)
for (g,l),e in effets.items():
    if l in notes.get(g,{}):
        notes[g][l]['id']=identifiant(g,e)
json.dumps({'adversaires': [(a.get('name') or j,statut_adverse(a)) for j,a in ordre_adverse(position)], 'moves': moves, 'decisions': decisions(), 'notes': notes, 'diagnostics': diagnostics, 'score': synthese(position) if int(p['raceId'])>0 else None, 'booster': description(int(p.get('boosterId') or 0), p,
           bool(position['board'].get('config', {}).get('lostFleet')))})
`);
    postMessage(JSON.parse(result));
  } catch (err) {
    postMessage({error:String(err.message).split('\n').filter(Boolean).pop()});
  }
};
