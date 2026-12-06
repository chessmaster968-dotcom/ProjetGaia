import test from 'node:test';
import assert from 'node:assert/strict';
import {analyzeSetup,distance,WEIGHTS} from './evaluation-factions.mjs';
const d={gamestate:{name:'stateSetupDraft'},board:{roundNum:0,config:{lostFleet:1},draftRaces:[17,2,14]},players:{a:{raceId:0}},map:{0:{0:{q:0,r:0,planetType:12,tileNum:1,buildings:[]},1:{q:0,r:1,planetType:1,tileNum:1,buildings:[]}},2:{0:{q:2,r:0,planetType:7,tileNum:2,buildings:[]}}}};
test('draft, extension, géométrie, immutabilité',()=>{const before=JSON.stringify(d),r=analyzeSetup(d);assert.deepEqual(r.rows.map(x=>x.id),[17,2,14]);assert.deepEqual(r.rows.map(x=>x.homeCount),[1,1,1]);assert.equal(r.rows[0].nearbyMax,2);assert.equal(JSON.stringify(d),before);assert.equal(distance({q:0,r:0},{q:1,r:1}),2);assert.equal(Object.values(WEIGHTS).reduce((a,b)=>a+b),100)});
test('refus hors setup',()=>assert.throws(()=>analyzeSetup({...d,gamestate:{name:'statePlayerTurn'}})));
test('choix normal hors extension et exclusion des couleurs',()=>{const r=analyzeSetup({...d,gamestate:{name:'stateSetupChooseRace'},players:{a:{raceId:2}},board:{...d.board,config:{lostFleet:0},bannedRaces:[3]}});assert.equal(r.rows.length,11);assert.ok(!r.rows.some(x=>[1,2,3].includes(x.id)||x.id>14))});

import {compareSetup} from './evaluation-factions.mjs';
test('tableau : six critères, notes bornées, aucun classement inventé',()=>{
 const r=compareSetup({...d,board:{...d.board,roundBonus:[0,10,2,12,11,8,1],endGameBonus:[9,8]}});
 assert.equal(r.rows.length,3);
 for(const row of r.rows){assert.deepEqual(Object.keys(row.criteria),Object.keys(WEIGHTS));for(const c of Object.values(row.criteria)){assert.ok(c.score===null||(c.score>=0&&c.score<=10));assert.ok(c.reason.length>0)}assert.equal(row.total,null)}
});

test('draft complet : tableau pondéré, artefacts et alliances de la configuration',()=>{
 const setup={...d,players:{a:{raceId:0},b:{raceId:0},c:{raceId:0}},board:{...d.board,roundBonus:[0,10,2,12,11,8,1],endGameBonus:[9,8],techs:[7],advTechs:[22],availFedTokens:[0,3,2],lostFleet:{MTTerraBoard:[5,7,2,4,1,3,6],ships:[{type:18,availFedTokenId:17,availArtifacts:[10,11,1,0]}]}},map:{...d.map,1:{0:{q:1,r:0,planetType:18,tileNum:134,buildings:[]}}}};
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
 const r=compareSetup({...d,gamestate:{name:'stateSetupChooseRace'},board:{...d.board,config:{lostFleet:0}}});
 const row=r.rows.find(x=>x.id===2);
 assert.equal(row.criteria.concurrence.score,5);
 assert.match(row.criteria.flotte.reason,/alliances seules/);
});
