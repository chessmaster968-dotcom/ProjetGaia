// Node >= 18 : vérifie les fonctions réelles du script HTML sans démarrer Pyodide.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const h=readFileSync(new URL('./index.html',import.meta.url),'utf8');
const w=readFileSync(new URL('./lecteur.js',import.meta.url),'utf8');
new Function(h.split('<script>').pop().split('</script>')[0]);
new Function(w);
const atlasCarte=['carte-planetes.webp','carte-batiments.webp'].map(nom=>
 readFileSync(new URL('./assets/'+nom,import.meta.url)));
for(const atlas of atlasCarte){
 assert.equal(atlas.toString('ascii',0,4),'RIFF');
 assert.equal(atlas.toString('ascii',8,12),'WEBP');
}
assert.ok(atlasCarte.reduce((octets,atlas)=>octets+atlas.length,0)<=200*1024,
          'Budget des illustrations de la carte dépassé');
const extract=(s,start,end)=>s.slice(s.indexOf(start),s.indexOf(end,s.indexOf(start)));
const dessinsPlanete=new Function([
 extract(h,'const colors=','const svgNS='),
 "const atlasPlanetes={id:'atlas-planetes'}; const svgElement=(tag,attrs)=>({tag,...attrs});",
 extract(h,'function illustrationCarte(','function dessinerPiece('),
 'return type=>{const dessins=[]; dessinerPlanete({append:node=>dessins.push(node)},type); return dessins;};',
].join('\n'))();
const [secoursProto, illustrationProto]=dessinsPlanete(12);
assert.equal(secoursProto.fill,'#5aabc0');
assert.equal(illustrationProto.href,'#atlas-planetes-11');
assert.match(illustrationProto.class,/\bprotoplanete\b/);
assert.doesNotMatch(dessinsPlanete(11)[1].class,/\bprotoplanete\b/);
assert.doesNotMatch(dessinsPlanete(7)[1].class,/\bprotoplanete\b/);
console.log('Carte : la teinte turquoise cible uniquement la protoplanète, avec et sans atlas.');

const harness=['const rows=[],notes={}; const status={}; const byId=()=>status; const render=()=>{};',
 extract(h,'function lireTrajetAlliance(','function afficherCoups('),
 extract(h,'function signatureDecision(','function render('),
 extract(h,'function afficherSequences(','function showExampleError('),
 'return {rows,notes,appendMove,signatureDecision,variantesAffichables,afficherSequences};'].join('\n');
const api=new Function(harness)();
const d1={signature:['Alliance','tracé',[[0,0],[3,0]],[[1,0],[2,0]]],cases:[[0,0],[1,0],[2,0],[3,0]]};
const d2={signature:['Alliance','tracé',[[0,0],[3,0]],[[1,-1],[2,-1]]],cases:[[0,0],[1,-1],[2,-1],[3,0]]};
api.appendMove('Alliance','(0, 0) · tuile 1','2 jetons','direct',null,null,d1);
api.appendMove('Alliance','(0, 0) · tuile 2','2 jetons','direct',null,null,d1);
api.appendMove('Alliance','(0, 0) · autre tracé','2 jetons','direct',null,null,d2);
api.appendMove('Laboratoire','(1, 0) · technologie 4','3 min','direct');
api.appendMove('Laboratoire','(1, 0) · technologie 5','3 min','direct');
assert.equal(api.signatureDecision(api.rows[0]),api.signatureDecision(api.rows[1]));
assert.notEqual(api.signatureDecision(api.rows[0]),api.signatureDecision(api.rows[2]));
assert.equal(api.rows.filter(r=>r.cases.includes('1,-1')).length,1);
assert.notEqual(api.signatureDecision(api.rows[3]),api.signatureDecision(api.rows[4]));
api.notes.Alliance={A:{id:'same'},B:{id:'same'}};
api.afficherSequences({coups:[{groupe:'Alliance',coup:'A',id:'same',plan:10},{groupe:'Alliance',coup:'B',id:'same',plan:11}],traites:2,total:2});
assert.equal(api.notes.Alliance.A.plan,10);
assert.equal(api.notes.Alliance.B.plan,11);
const noteFor=r=>api.notes[r.group]?.[r.label];
api.notes.Alliance[api.rows[0].label]={plan:5};
api.notes.Alliance[api.rows[1].label]={raison_plan:'Non simulable'};
assert.equal(api.variantesAffichables(api.rows,noteFor,true,false).length,1);
assert.equal(api.variantesAffichables(api.rows,noteFor,true,true).length,5);
assert.equal(api.variantesAffichables(api.rows,noteFor,false,false).length,5);
api.afficherSequences({coups:[{groupe:'Alliance',coup:'B',raison:'Non simulable'}],traites:2,total:2});
assert.equal(api.notes.Alliance.B.plan,undefined);
api.afficherSequences({coups:[{groupe:'Alliance',coup:'B',plan:11}],traites:2,total:2});
assert.equal(api.notes.Alliance.B.raison_plan,undefined);
console.log('Interface : syntaxe et 11 assertions isolées OK.');

assert.deepEqual(api.rows[0].trajet,{sites:d1.signature[2],satellites:d1.signature[3]});
assert.deepEqual(api.rows[2].trajet,{sites:d2.signature[2],satellites:d2.signature[3]});
assert.equal(api.rows[3].trajet,null);
api.appendMove('Alliance sans satellite','(-2, 0) + (-1, 0) + (0, 0) · tuile 1','0','direct');
assert.deepEqual(api.rows.at(-1).trajet,{sites:[[-2,0],[-1,0],[0,0]],satellites:[]});
api.appendMove('Alliance avec satellites','(-2, 0) + (0, 0) · satellites (-1, 0) · tuile 2','1 jeton','direct');
assert.deepEqual(api.rows.at(-1).trajet,{sites:[[-2,0],[0,0]],satellites:[[-1,0]]});
api.appendMove('Alliance via QIC','Réactiver la tuile 2','3 QIC','direct',null,null,
 {signature:['Alliance via QIC','choix','tuile 2'],cases:[],satellites:[]});
assert.equal(api.rows.at(-1).trajet,null);
console.log('Localisation des alliances : tracé exact, différenciation des variantes, ancien tableau et réactivation vérifiés.');

const guide=new Function([
 'const decrireTuiles=x=>x;',
 extract(h,'function presenterCoup(','function appendMove('),
 extract(h,'function actionLisible(','function syntheseDuel('),
 'return guideExecution;'].join('\n'))();
const eclipse=guide({group:'Recherche via Éclipse',label:'Terraformation · +0 PV',cost:'2 connaissances et 3 puissances'},
 {transition:{paiement:['1 minerai → 1 crédit'],complements:[]},suite_plan:'Mine ordinaire · Désert (4, -7) · +2 PV',transition_suite:{manche:3}});
assert.equal(eclipse.cible,null);
assert.equal(eclipse.rechercheEclipse,true);
assert.equal(eclipse.suiteCible,'(4, -7)');
assert.equal(eclipse.etapes.length,3);
assert.match(eclipse.etapes[1],/Éclipse.*recherche/);
assert.match(eclipse.etapes[2],/Terraformation/);
const asteroid=guide({group:'Astéroïde via Éclipse',label:'Astéroïde (2, -3)',cost:'6 crédits'}, {transition:{paiement:[],complements:[]}});
assert.equal(asteroid.cible,'(2, -3)');
assert.equal(asteroid.rechercheEclipse,false);
assert.match(asteroid.etapes[1],/construire la mine/);
const bonus=guide({group:'Recherche',label:'Navigation',cost:'4 connaissances'},{transition:{paiement:[],complements:['Planète perdue : Mine (1, 2)']}});
assert.match(bonus.etapes.at(-1),/Choix immédiat.*Planète perdue/);
console.log('Guide BGA : distinction Éclipse/recherche, mine future, astéroïde et complément immédiat OK.');

const labo=guide({group:'Laboratoire',label:'(-1, 1) · Technologie « 7 PV immédiats » (n° 3) · Terraformation · +7 PV',cost:'5 cr, 3 min'},
 {transition:{paiement:['sacrifier en bol II','1 connaissance → 1 crédit'],complements:[]}});
assert.equal(labo.cible,'(-1, 1)');
assert.equal(labo.etapes.length,5);
assert.match(labo.etapes[2],/améliorer en un laboratoire/);
assert.match(labo.etapes[3],/Choisir Technologie.*7 PV/);
assert.match(labo.etapes[4],/piste de recherche : Terraformation/);
assert.match(h,/id="release-version"[^>]* hidden><\/strong>/);
assert.match(h,/\nafficherVersion\(\);/);
const afficherVersion=new Function('fetch','byId',
 extract(h,'async function afficherVersion(','function showExampleError(')+'\nreturn afficherVersion;');
const referentiel=JSON.parse(readFileSync(new URL('./rules_coverage.json',import.meta.url),'utf8'));
for(const version of [referentiel.version,referentiel.version+1,null]){
 const badge={hidden:true};
 await afficherVersion(async(url,options)=>{
  assert.equal(url,'rules_coverage.json');
  assert.equal(options.cache,'no-store');
  return {ok:true,json:async()=>({version})};
 },id=>{
  assert.equal(id,'release-version');
  return badge;
 })();
 assert.equal(badge.textContent,version===null?'Version indisponible':`Version V${version}`);
 assert.equal(badge.hidden,false);
}
const badgeHorsLigne={hidden:true};
await afficherVersion(async()=>({ok:false}),()=>badgeHorsLigne)();
assert.equal(badgeHorsLigne.textContent,'Version indisponible');
assert.equal(badgeHorsLigne.hidden,false);
console.log('Bandeau : version du référentiel, changement de version et indisponibilité vérifiés.');
assert.match(h,/id="interface-version"[^>]*>Interface · Guide BGA V3/);
console.log('Guide V3 : construction, technologie et recherche séparées.');

 
// Export local : source brute intacte, indépendante de l'archivage et du moteur.
assert.match(h,/id="export-json"[^>]* disabled/);
const texteExport={focus(){this.focused=true;},select(){this.selected=true;}};
const boutonsExport={'save-test-position':{},'export-json':{},'copy-json':{},
 'export-hint':{},'export-status':{},'export-text':texteExport};
const telechargements=[],liberations=[];
let blobExport,blocage=false;
const navigateurExport={};
const apiExport=new Function('byId','URL','document','setTimeout','navigator',
 `let sourceTestPosition, envoiTestEnCours=false;
 ${extract(h,'function actualiserBoutonTest()','byId(\'save-test-position\').onclick=')}
 return {source(s,envoi=false){sourceTestPosition=s;envoiTestEnCours=envoi;actualiserBoutonTest();},clic:byId('export-json').onclick};`)(
 id=>boutonsExport[id],
 {createObjectURL(blob){if(blocage)throw Error('Indisponible');blobExport=blob;return 'blob:position';},revokeObjectURL(url){liberations.push(url);}},
 {body:{append(){}},createElement(tag){assert.equal(tag,'a');return {click(){telechargements.push([this.href,this.download]);},remove(){}};}},
 callback=>callback(),navigateurExport);
apiExport.source(undefined);
assert.equal(boutonsExport['export-json'].disabled,true);
assert.equal(boutonsExport['export-hint'].hidden,false);
assert.equal(boutonsExport['copy-json'].hidden,true);
apiExport.clic();
assert.equal(telechargements.length,0);
const brut='  {"notifications":{"move_nbr":165},"players":{"1":{"name":"Étoile"}}}\n';
apiExport.source(brut,true);
assert.equal(boutonsExport['save-test-position'].disabled,true);
assert.equal(boutonsExport['export-json'].disabled,false);
assert.equal(boutonsExport['export-hint'].hidden,true);
assert.equal(boutonsExport['copy-json'].hidden,false);
apiExport.clic();
assert.deepEqual(telechargements,[['blob:position','gaia-bga-coup-165.json']]);
assert.equal(await blobExport.text(),brut);
assert.equal(blobExport.type,'application/json;charset=utf-8');
assert.deepEqual(liberations,['blob:position']);
const retourExport=boutonsExport['export-status'];
assert.match(retourExport.textContent,/Téléchargement demandé.*gaia-bga-coup-165\.json/);
const copierExport=boutonsExport['copy-json'].onclick;
await copierExport();
assert.equal(texteExport.hidden,false);
assert.equal(texteExport.value,brut);
assert.ok(texteExport.focused&&texteExport.selected);
assert.match(retourExport.textContent,/Ctrl\+C/);
let copie;
navigateurExport.clipboard={async writeText(source){copie=source;}};
await copierExport();
assert.equal(copie,brut);
assert.match(retourExport.textContent,/JSON copié/);
assert.equal(texteExport.hidden,true);
assert.equal(texteExport.value,'');
blocage=true;
apiExport.clic();
assert.match(retourExport.textContent,/Téléchargement impossible/);
assert.equal(texteExport.value,brut);
blocage=false;
let refuser;
navigateurExport.clipboard.writeText=()=>new Promise((resolve,reject)=>{refuser=reject;});
const tardive=copierExport();
apiExport.source(undefined);
apiExport.source('{"players":{}}');
refuser(Error('Refus tardif'));
await tardive;
assert.equal(texteExport.value,'');
assert.equal(texteExport.hidden,true);
assert.equal(retourExport.textContent,'');
apiExport.clic();
assert.equal(telechargements.at(-1)[1],'gaia-bga-coup-inconnu.json');
apiExport.source(undefined);
assert.equal(boutonsExport['export-json'].disabled,true);
assert.equal(boutonsExport['copy-json'].hidden,true);
assert.equal(retourExport.textContent,'');
console.log('Export JSON : source brute, nom, disponibilité et remise à zéro vérifiés.');

// Le numéro du simulateur doit être lisible avant tout import, indépendamment des règles.
const moteur=readFileSync(new URL('./report.py',import.meta.url),'utf8').match(/^VERSION_INITIATIVE=(\d+)$/m)[1];
const entete=extract(h,'<header class="simulator-header">','</header>');
assert.ok(entete.includes('<strong id="app-version">Version V'+moteur+'</strong>'));
assert.ok(!entete.includes('id="release-version"'));
assert.match(h,/Référentiel des règles · <strong id="release-version"/);
assert.match(h,/\nafficherPublication\(\);/);
const publication=new Function('fetch','byId',
 extract(h,'async function afficherPublication(','async function afficherVersion(')+'\nreturn afficherPublication;');
for(const [source,attendu] of [['a'.repeat(40)+' 20260314123456','Rév. aaaaaaa'],
 ['b'.repeat(40)+' 20260501220012','Rév. bbbbbbb'],['20260314123456','Rév. 20260314123456'],
 ['---\n{{ site.github.build_revision }}',null],['<html>',null],[null,null]]){
 const badge={hidden:true};
 await publication(async(url,options)=>{
  assert.equal(url,'publication.txt');
  assert.equal(options.cache,'no-store');
  if(source===null)throw Error('Indisponible');
  return {ok:true,text:async()=>source};
 },id=>{assert.equal(id,'publication');return badge})();
 assert.equal(badge.hidden,attendu===null);
 if(attendu)assert.equal(badge.textContent,attendu);
}
console.log('Version du simulateur distincte des règles, révision publiée et repli local vérifiés.');

// Exécuter le vrai gestionnaire du worker en remplaçant seulement le calcul Pyodide.
async function lotsPlans(horizons){
 const messages=[],variables=new Map();
 let temps=0;
 const python={
  globals:variables,
  runPython(){
   horizons.forEach((horizon_passage,i)=>{
    temps+=2000;
    variables.get('publier_plan')(JSON.stringify({horizon_passage}),i+1,horizons.length);
   });
   return horizons.length;
  }
 };
 const charger=new Function('postMessage','performance','python',
  'let onmessage;\n'+w+'\nruntime=python; return onmessage;');
 await charger(m=>messages.push(m),{now:()=>temps},python)({data:{type:'sequences'}});
 assert.ok(messages.at(-1).done);
 assert.equal(messages.flatMap(m=>m.coups).length,horizons.length);
 return messages.map(m=>m.coups.length);
}
assert.deepEqual(await lotsPlans([true,true,true]),[1,1,1,0]);
assert.deepEqual(await lotsPlans([false,false,true,true]),[1,1,2]);
console.log('Plans à horizon commun publiés immédiatement ou après basculement complet.');
