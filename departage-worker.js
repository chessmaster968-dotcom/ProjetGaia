// Le moteur habituel n'est ni redémarré ni modifié par ce calcul à la demande.
importScripts('lecteur.js?v=gaia-219-plans-progressifs');
let moteurDepartage;
onmessage=async({data})=>{
 try{
  if(data?.type==='charger'){
   const py=await initialiser();
   const source=await fetch('departage.py?v=2');
   if(!source.ok)throw Error('Module de comparaison indisponible');
   py.FS.writeFile('departage.py',await source.text());
   py.runPython('from departage import comparer_trois_actions');
   moteurDepartage=py;
   postMessage({type:'pret'});
   return;
  }
  if(data?.type!=='comparer'||!moteurDepartage)return;
  moteurDepartage.globals.set('compare_json',JSON.stringify(data));
  moteurDepartage.globals.set('compare_progress',payload=>postMessage({type:'palier',...JSON.parse(payload)}));
  const result=moteurDepartage.runPython(`
import json
compare_requete=json.loads(compare_json)
json.dumps(comparer_trois_actions(compare_requete['position'],compare_requete['selection'],
    budget=compare_requete['budget'], publier=lambda palier: compare_progress(json.dumps(palier))))
`);
  postMessage({type:'resultat',...JSON.parse(result)});
 }catch{
  postMessage({type:'erreur'});
 }
};
