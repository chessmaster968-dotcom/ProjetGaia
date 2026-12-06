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

// Export 16 : projection minimale anonymisée, sans identifiants ni noms de joueurs.
test('export 16 : classement et six notes sur une configuration réelle',()=>{
 const map={};for(const [q,r,planetType,tileNum] of [[0,2,4,3],[0,4,7,2],[0,6,9,2],[0,-2,9,3],[1,0,7,3],[1,2,17,133],[1,4,4,2],[1,-4,8,16],[2,2,4,1],[2,4,12,215],[2,-1,6,3],[2,-4,9,16],[2,-6,1,16],[2,-7,9,16],[2,-3,15,131],[2,-8,11,214],[3,1,5,1],[3,-5,4,16],[3,-2,1,10],[3,-1,11,136],[4,3,2,1],[4,-2,2,10],[4,-4,4,10],[4,-7,5,9],[4,-6,11,135],[5,0,1,1],[5,2,3,1],[5,-8,6,9],[5,-10,3,9],[6,0,9,1],[6,-4,8,10],[6,-6,9,10],[6,-2,18,134],[7,0,11,213],[7,-6,9,10],[7,-9,8,9],[7,-11,9,9],[7,-7,9,212],[8,-11,7,9],[8,-1,3,15],[8,-3,8,15],[8,-8,12,212],[9,-5,7,15],[9,-6,11,211],[11,-4,2,15],[11,-5,9,15],[-2,3,12,137],[-2,4,3,2],[-2,6,5,2],[-2,7,2,2],[-2,-4,12,218],[-1,0,8,3],[-1,2,1,3],[-1,3,6,2],[-6,2,12,216],[-6,4,2,4],[-6,6,7,4],[-6,-1,9,17],[-5,0,8,17],[-5,5,3,4],[-4,1,6,17],[-4,3,5,4],[-4,7,11,217],[-4,-2,8,17],[-3,1,16,132],[-3,2,1,4],[-3,-1,5,17],[-7,4,6,4]]){(map[q]??={})[r]={q,r,planetType,tileNum,buildings:[]}}
 const setup={gamestate:{name:'stateSetupDraft'},players:{a:{raceId:0},b:{raceId:0},c:{raceId:0}},map,board:{roundNum:0,config:{lostFleet:1},draftRaces:[17,2,14],roundBonus:[0,10,2,12,11,8,1],endGameBonus:[9,8],techs:[5,2,3,7,9,1,6,8,4],advTechs:[13,14,31,20,19,35,22],availFedTokens:[0,3,3,3,2,3,3,0],lostFleet:{MTTerraBoard:[5,7,2,4,1,3,6],ships:[{type:18,availFedTokenId:17,availArtifacts:[10,11,1,0]},{type:15,availFedTokenId:10,availTech:41},{type:16,availFedTokenId:14,availTech:42},{type:17,availFedTokenId:11,availTech:40}]}}};
 const result=compareSetup(setup);assert.deepEqual(result.rows.map(r=>Object.values(r.criteria).map(v=>v.score)),[[9.5,6,4,5.5,4.8,6.8],[8,6,5,6.5,6.8,8],[9.5,7,5,9.5,4.8,7]]);
 assert.deepEqual([...result.rows].sort((a,b)=>b.total-a.total).map(r=>r.id),[14,2,17]);
 assert.equal(result.bid.factionId,14);
 assert.equal(result.bid.maxPV,10);
 assert.ok(result.rows.every(r=>r.coverage===100));
});

import {recommendBid} from './evaluation-factions.mjs';
test('enchère : écart au deuxième, arrondi inférieur, plafond et égalité',()=>{
 const make=(a,b)=>({phase:'stateSetupDraft',rows:[{id:2,name:'Lantides',total:b,coverage:100},{id:14,name:'Itars',total:a,coverage:100}]});
 assert.equal(recommendBid(make(7.38,6.66)).maxPV,10);
 assert.equal(recommendBid(make(7.38,6.66)).factionId,14);
 assert.equal(recommendBid(make(7.38,6.66)).gap,.72);
 assert.equal(recommendBid(make(7.2,7)).maxPV,3);
 assert.equal(recommendBid(make(7.19,7)).maxPV,2);
 assert.equal(recommendBid(make(10,4)).maxPV,25);
 assert.equal(recommendBid(make(7,7)).factionId,null);
 assert.equal(recommendBid(make(7,7)).maxPV,0);
 assert.equal(recommendBid(make(7,null)),null);
 assert.equal(recommendBid({...make(7,6),phase:'stateSetupChooseRace'}),null);
 assert.equal(recommendBid({...make(7,6),rows:[{id:14,total:7,coverage:100}]}),null);
});
