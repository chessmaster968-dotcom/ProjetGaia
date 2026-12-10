import test from 'node:test';
import assert from 'node:assert/strict';
import {analyzeSetup,compareSetup,distance,estPhaseChoixFaction,normaliserSetup,
 preferenceOrdinale,verifierPlafondsEnchere,WEIGHTS} from './evaluation-factions.mjs';
const d={gamestate:{name:'stateSetupDraft'},board:{roundNum:0,config:{lostFleet:1},draftRaces:[17,2,14]},players:{a:{raceId:0}},map:{0:{0:{q:0,r:0,planetType:12,tileNum:1,buildings:[]},1:{q:0,r:1,planetType:1,tileNum:1,buildings:[]}},2:{0:{q:2,r:0,planetType:7,tileNum:2,buildings:[]}}}};
test('draft, extension, géométrie, immutabilité',()=>{const before=JSON.stringify(d),r=analyzeSetup(d);assert.deepEqual(r.rows.map(x=>x.id),[17,2,14]);assert.deepEqual(r.rows.map(x=>x.homeCount),[1,1,1]);assert.equal(r.rows[0].nearbyMax,2);assert.equal(JSON.stringify(d),before);assert.equal(distance({q:0,r:0},{q:1,r:1}),2);assert.equal(Object.values(WEIGHTS).reduce((a,b)=>a+b),100)});
test('refus hors setup',()=>assert.throws(()=>analyzeSetup({...d,gamestate:{name:'statePlayerTurn'}})));
test('choix normal hors extension et exclusion des couleurs',()=>{const r=analyzeSetup({...d,gamestate:{name:'stateSetupChooseRace'},players:{a:{raceId:2}},board:{...d.board,config:{lostFleet:0},draftRaces:[],bannedRaces:[3]}});assert.equal(r.rows.length,11);assert.ok(!r.rows.some(x=>[1,2,3].includes(x.id)||x.id>14))});

test('tableau : six critères, notes bornées, aucun classement inventé',()=>{
 const r=compareSetup({...d,board:{...d.board,roundBonus:[0,10,2,12,11,8,1],endGameBonus:[9,8]}});
 assert.equal(r.rows.length,3);
 for(const row of r.rows){assert.deepEqual(Object.keys(row.criteria),Object.keys(WEIGHTS));for(const c of Object.values(row.criteria)){assert.ok(c.score===null||(c.score>=0&&c.score<=10));assert.ok(c.reason.length>0)}assert.equal(row.total,null)}
});

test('draft complet : tableau pondéré, artefacts et alliances de la configuration',()=>{
 const setup=exportReference();
 const before=JSON.stringify(setup), r=compareSetup(setup);
 for(const row of r.rows){
  assert.equal(row.coverage,100);
  assert.ok(Number.isFinite(row.total));
  const sum=Object.entries(row.criteria).reduce((n,[k,v])=>n+WEIGHTS[k]*v.score,0);
  assert.equal(row.total,Math.round(sum)/100);
  assert.match(row.criteria.flotte.reason,/5 crédits \+ 2 minerais/);
 }
 assert.match(r.rows[0].criteria.geographie.reason,/Types à 3 étapes : 1, 7, 5/);
 assert.equal(JSON.stringify(setup),before);
});
test('jeu de base : concurrence inconnue neutre et alliances seules',()=>{
 const r=compareSetup({...d,gamestate:{name:'stateSetupChooseRace'},board:{...d.board,draftRaces:[],config:{lostFleet:0},availFedTokens:[0,3,3,3,3,3,3]}});
 const row=r.rows.find(x=>x.id===2);
 assert.equal(row.criteria.concurrence.score,5);
 assert.match(row.criteria.flotte.reason,/alliances seules/);
});

// Export 16 : projection minimale anonymisée, sans identifiants ni noms de joueurs.
function exportReference(){
 const map={};for(const [q,r,planetType,tileNum] of [[0,2,4,3],[0,4,7,2],[0,6,9,2],[0,-2,9,3],[1,0,7,3],[1,2,17,133],[1,4,4,2],[1,-4,8,16],[2,2,4,1],[2,4,12,215],[2,-1,6,3],[2,-4,9,16],[2,-6,1,16],[2,-7,9,16],[2,-3,15,131],[2,-8,11,214],[3,1,5,1],[3,-5,4,16],[3,-2,1,10],[3,-1,11,136],[4,3,2,1],[4,-2,2,10],[4,-4,4,10],[4,-7,5,9],[4,-6,11,135],[5,0,1,1],[5,2,3,1],[5,-8,6,9],[5,-10,3,9],[6,0,9,1],[6,-4,8,10],[6,-6,9,10],[6,-2,18,134],[7,0,11,213],[7,-6,9,10],[7,-9,8,9],[7,-11,9,9],[7,-7,9,212],[8,-11,7,9],[8,-1,3,15],[8,-3,8,15],[8,-8,12,212],[9,-5,7,15],[9,-6,11,211],[11,-4,2,15],[11,-5,9,15],[-2,3,12,137],[-2,4,3,2],[-2,6,5,2],[-2,7,2,2],[-2,-4,12,218],[-1,0,8,3],[-1,2,1,3],[-1,3,6,2],[-6,2,12,216],[-6,4,2,4],[-6,6,7,4],[-6,-1,9,17],[-5,0,8,17],[-5,5,3,4],[-4,1,6,17],[-4,3,5,4],[-4,7,11,217],[-4,-2,8,17],[-3,1,16,132],[-3,2,1,4],[-3,-1,5,17],[-7,4,6,4]]){(map[q]??={})[r]={q,r,planetType,tileNum,buildings:[]}}
 return {gamestate:{name:'stateSetupDraft'},players:{a:{raceId:0},b:{raceId:0},c:{raceId:0}},map,board:{roundNum:0,config:{lostFleet:1},draftRaces:[17,2,14],roundBonus:[0,10,2,12,11,8,1],endGameBonus:[9,8],techs:[5,2,3,7,9,1,6,8,4],advTechs:[13,14,31,20,19,35,22],availFedTokens:[0,3,3,3,2,3,3,0],lostFleet:{MTTerraBoard:[5,7,2,4,1,3,6],ships:[{type:18,availFedTokenId:17,availArtifacts:[10,11,1,0]},{type:15,availFedTokenId:10,availTech:41},{type:16,availFedTokenId:14,availTech:42},{type:17,availFedTokenId:11,availTech:40}]}}};
}

test('export 16 : placements crédibles, couverture et plafonds manuels',()=>{
 const result=compareSetup(exportReference());
 assert.deepEqual(result.rows.map(r=>Object.values(r.criteria).slice(1).map(v=>v.score)),
  [[6,4,5.5,4.8,6.8],[6,5,6.5,6.8,8],[7,5,9.5,4.8,7]]);
 assert.deepEqual(result.rows.map(r=>r.total),[5.99,6.28,6.63]);
 assert.deepEqual(result.preference,{factionId:14,ecart:0.35,stable:false,concurrent:2});
 assert.equal(result.ranking.available,true);
 assert.equal(result.bid.ready,true);
 assert.deepEqual(result.bid.factionIds,[17,2,14]);
 assert.equal(Object.hasOwn(result.bid,'maxPV'),false);
 assert.ok(result.rows.every(r=>r.coverage===100));
 for(const r of result.rows){
  assert.equal(r.departs.statut,'complet');
  assert.ok(r.departs.scenarios[0].departs[0].sites.length>=r.departs.minimumSites);
 }
});

test('normalisation des identifiants BGA et du nom de phase, sans mutation',()=>{
 const setup=exportReference();
 const texte=JSON.stringify(setup,(_,v)=>typeof v==='number'?String(v):v);
 const transmis=JSON.parse(texte);
 transmis.gamestate={id:'5'};
 transmis.gamestates={5:{name:'stateSetupDraft'}};
 const before=JSON.stringify(transmis);
 assert.equal(estPhaseChoixFaction(normaliserSetup(transmis).gamestate.name),true);
 assert.equal(estPhaseChoixFaction('statePlayerTurn'),false);
 assert.deepEqual(compareSetup(transmis),compareSetup(setup));
 assert.equal(JSON.stringify(transmis),before);
 assert.throws(()=>normaliserSetup({...transmis,gamestate:{id:'5',name:'stateSetupChooseRace'}}),/diffère de son identifiant/);
 const base=normaliserSetup({...transmis,board:{...transmis.board,config:{lostFleet:'0'}}});
 assert.equal(base.board.config.lostFleet,false);
});

test('disponibilité BGA : couleur réservée, couleur attribuée et ID banni',()=>{
 for(const phase of ['stateSetupChooseRace','stateSetupAddDraft','stateSetupBanRace']){
  const setup=exportReference();
  setup.gamestate.name=phase;
  setup.board.draftRaces=[17];
  setup.board.bannedRaces=[3];
  setup.players.a.raceId=14;
  const r=compareSetup(setup), ids=r.rows.map(x=>x.id);
  assert.ok(!ids.some(id=>[3,13,14,17,18].includes(id)));
  assert.ok(ids.includes(4));
  assert.equal(r.bid,null);
 }
});

test('aucun plafond prêt pour un draft contradictoire ou incomplet',()=>{
 for(const selection of [[17,2],[17,17,14],[1,2,14],[17,2,14,18]]){
  const setup=exportReference();
  setup.board.draftRaces=selection;
  const r=compareSetup(setup);
  assert.equal(r.bid.ready,false);
  assert.deepEqual(r.bid.factionIds,[]);
  assert.equal(r.preference,null);
  assert.match(r.warnings.join(' '),/une faction disponible de couleur distincte par joueur/);
 }
 const seul=exportReference();
 seul.players={a:{raceId:0}};
 seul.board.draftRaces=[17];
 assert.equal(compareSetup(seul).bid.ready,false);
 seul.gamestate.name='stateSetupChooseRace';
 assert.equal(compareSetup(seul).warnings.some(w=>w.startsWith('Liste des joueurs')),false);
});

test('données manquantes : chaque critère concerné reste inconnu',()=>{
 for(const [cle,critere] of [['config','flotte'],['roundBonus','objectifs'],['endGameBonus','objectifs'],['techs','recherche'],
  ['advTechs','recherche'],['availFedTokens','flotte'],['lostFleet','flotte']]){
  const setup=exportReference();
  delete setup.board[cle];
  const r=compareSetup(setup);
  assert.equal(r.ranking.available,false);
  assert.equal(r.bid.ready,false);
  assert.equal(r.preference,null);
  assert.ok(r.warnings.length);
  assert.ok(r.rows.every(x=>x.total===null&&x.coverage<100&&x.criteria[critere].score===null));
 }
});

test('technologies avancées BGA à action : 10, 11 et 12 sont reconnues sans modifier les notes',()=>{
 for(const id of [10,11,12]){
  const setup=exportReference();
  setup.board.advTechs[1]=id;
  const r=compareSetup(setup);
  assert.deepEqual(r.rows.map(x=>x.coverage),[100,100,100],`tuile ${id}`);
  assert.deepEqual(r.rows.map(x=>x.total),[5.99,6.28,6.63]);
  assert.equal(r.ranking.available,true);
 }
 const incomplet=exportReference();
 incomplet.board.advTechs[1]=25;
 const r=compareSetup(incomplet);
 assert.ok(r.rows.every(x=>x.coverage===85&&x.total===null));
 assert.equal(r.ranking.available,false);
});

test('technologies absentes : la note partielle exclut le poids inconnu sans autoriser le classement',()=>{
 const setup=exportReference();
 delete setup.board.advTechs;
 const r=compareSetup(setup);
 assert.deepEqual(r.rows.map(x=>x.coverage),[85,85,85]);
 assert.deepEqual(r.rows.map(x=>x.noteDisponible),[6.07,6.24,6.12]);
 assert.ok(r.rows.every(x=>x.total===null));
 assert.equal(r.ranking.available,false);
 assert.equal(r.preference,null);
 assert.equal(r.bid.ready,false);
});

test('carte : doublon, occupation illisible et absence de planète bloquent les plafonds',()=>{
 const degrade=[
  map=>{map.duplicate={0:map[0][2]};},
  map=>{map[0][2].buildings=[{buildingId:'?'}];},
  map=>{map[0][2].buildings=null;},
  map=>{for(const col of Object.values(map))for(const c of Object.values(col))c.planetType=0;},
 ];
 for(const modifier of degrade){
  const setup=exportReference();modifier(setup.map);
  const r=compareSetup(setup);
  assert.equal(r.bid.ready,false);
  assert.ok(r.warnings.some(w=>w.startsWith('Carte incomplète ou incohérente.')));
  assert.ok(r.rows.every(x=>x.criteria.geographie.score===null));
 }
});

test('plafonds : zéro, valeurs explicites entières, lacunes et limites numériques',()=>{
 const {bid}=compareSetup(exportReference());
 assert.deepEqual(verifierPlafondsEnchere(bid,{'17':'0','2':'5','14':30,'99':80}),
  {complete:true,ceilings:{17:0,2:5,14:30},invalidIds:[]});
 assert.deepEqual(verifierPlafondsEnchere(bid,{'17':'','2':-1,'14':'5,5'}),
  {complete:false,ceilings:{},invalidIds:[17,2,14]});
 assert.deepEqual(verifierPlafondsEnchere(bid,{'17':'9007199254740992','2':false}),
  {complete:false,ceilings:{},invalidIds:[17,2,14]});
 assert.equal(verifierPlafondsEnchere(null,{'17':'0'}).complete,false);
});

test('préférence : stabilité et bascule avec les mêmes poids totaux',()=>{
 function ligne(id,scores){
  const criteria=Object.fromEntries(Object.keys(WEIGHTS).map((k,i)=>[k,{score:scores[i]}]));
  const total=Math.round(Object.entries(criteria).reduce((s,[k,v])=>s+WEIGHTS[k]*v.score,0))/100;
  return {id,total,criteria};
 }
 const reference=ligne(2,[5,5,5,5,5,5]);
 assert.deepEqual(preferenceOrdinale([reference,ligne(1,[6,6,6,6,6,6])]),
  {factionId:1,ecart:1,stable:true,concurrent:2});
 assert.deepEqual(preferenceOrdinale([reference,ligne(1,[6,4,5,5,5,5])]),
  {factionId:1,ecart:0.05,stable:false,concurrent:2});
 assert.deepEqual(preferenceOrdinale([reference,ligne(1,[5,5,5,5,5,5])]),
  {factionId:null,ecart:0,stable:false,concurrent:1});
 assert.equal(preferenceOrdinale([reference,ligne(1,[5,5,5,5,5,5]),{id:3,total:null}]),null);
});
